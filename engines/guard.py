"""Outer gate for every request to the platform service.

Default deny: any /api path needs a signed-in user unless it is listed in PUBLIC. The check runs
before the body is read, so strangers cannot make the server store large uploads.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections import Counter, deque
from contextlib import contextmanager
from typing import Any, Iterator
from urllib.parse import urlsplit

from anyio.to_thread import run_sync
from fastapi import HTTPException
from starlette.datastructures import Headers, MutableHeaders

from engines.auth import COOKIE, User, audit, get_setting, resolve_session
from engines.db import connect

PUBLIC = {"/api/auth/login", "/api/auth/register", "/api/platform/health", "/api/ready"}
UPLOAD_PATHS = ("/api/ppg/", "/api/breathing/", "/api/ocr/")
SCAN_PATHS = (*UPLOAD_PATHS, "/api/scan/")
SCAN_ROLES = ("health_worker", "mother")
MB = 1024**2
MAX_JSON, MAX_VIDEO, MAX_REPORT = 8 * MB, 100 * MB, 15 * MB
OVERHEAD = 65536  # multipart wrapping around the file


def _error(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message}, headers=headers)


def slow_down() -> HTTPException:
    return _error(
        429, "rate", "খুব বেশি অনুরোধ। এক মিনিট পরে চেষ্টা করুন। Too many requests.", {"Retry-After": "60"}
    )


class RateLimiter:
    """One-minute windows in memory. Enough for one server; several servers would need Redis."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._window = 0
        self._hits: Counter[str] = Counter()

    def allow(self, key: str, limit: int) -> bool:
        window = int(time.time() // 60)
        with self._lock:
            if window != self._window:
                self._window, self._hits = window, Counter()
            self._hits[key] += 1
            return self._hits[key] <= limit


class ScanQueue:
    """Run a safe number of scans at once; a few wait briefly, the rest are told to retry."""

    def __init__(self) -> None:
        self.limit = max(1, int(os.getenv("MATRINOVA_MAX_SCANS", "2")))
        self.max_waiting = max(0, int(os.getenv("MATRINOVA_MAX_WAITING", "6")))
        self.wait_seconds = float(os.getenv("MATRINOVA_SCAN_WAIT", "20"))
        self._free = threading.BoundedSemaphore(self.limit)
        self._lock = threading.Lock()
        self.running = self.waiting = self.rejected = 0

    def _count(self, name: str, change: int) -> None:
        with self._lock:
            setattr(self, name, getattr(self, name) + change)

    def _busy(self) -> HTTPException:
        self._count("rejected", 1)
        return _error(
            503, "busy", "সার্ভার এখন ব্যস্ত। ২০ সেকেন্ড পরে আবার চেষ্টা করুন। Server busy, retry in 20 s.",
            {"Retry-After": "20"},
        )

    @contextmanager
    def slot(self) -> Iterator[None]:
        if not self._free.acquire(blocking=False):
            with self._lock:
                full = self.waiting >= self.max_waiting
                if not full:
                    self.waiting += 1
            if full:
                raise self._busy()
            try:
                ready = self._free.acquire(timeout=self.wait_seconds)
            finally:
                self._count("waiting", -1)
            if not ready:
                raise self._busy()
        self._count("running", 1)
        try:
            yield
        finally:
            self._count("running", -1)
            self._free.release()


class Metrics:
    """Recent request history for the admin status page. Holds no personal data."""

    def __init__(self) -> None:
        self.started = time.time()
        self._lock = threading.Lock()
        self._recent: deque[tuple[float, int, float]] = deque(maxlen=20000)

    def add(self, status: int, seconds: float) -> None:
        with self._lock:
            self._recent.append((time.time(), status, seconds))

    def summary(self, minutes: int = 60) -> dict[str, Any]:
        since = time.time() - minutes * 60
        with self._lock:
            rows = [r for r in self._recent if r[0] >= since]
        times = sorted(r[2] for r in rows)

        def at(share: float) -> int:
            return round(times[min(len(times) - 1, int(len(times) * share))] * 1000) if times else 0

        return {
            "minutes": minutes,
            "requests": len(rows),
            # A 503 is a deliberate "busy" or "maintenance" reply, not a fault.
            "serverErrors": sum(r[1] >= 500 and r[1] != 503 for r in rows),
            "busyReplies": sum(r[1] in (429, 503) for r in rows),
            "medianMs": at(0.5),
            "p95Ms": at(0.95),
        }


limiter = RateLimiter()
scans = ScanQueue()
metrics = Metrics()
_maintenance: dict[str, Any] = {"until": 0.0, "value": None}


def maintenance() -> dict[str, Any]:
    if time.monotonic() >= _maintenance["until"]:
        with connect() as con:
            _maintenance["value"] = get_setting(con, "maintenance") or {"on": False, "message": ""}
        _maintenance["until"] = time.monotonic() + 5
    return _maintenance["value"]


def refresh_maintenance() -> None:
    _maintenance["until"] = 0.0


def client_ip(headers: Headers, scope: dict[str, Any]) -> str:
    """The host's edge sets X-Real-IP and Nginx passes it on; trust it only from this machine."""
    peer = (scope.get("client") or ("unknown",))[0]
    if peer in ("127.0.0.1", "::1"):
        return headers.get("x-real-ip", peer)[:64]
    return peer


def same_origin(headers: Headers) -> bool:
    """Reject state-changing requests that another website triggered in the user's browser."""
    if headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return False
    origin = headers.get("origin")
    if origin is None:
        return True  # Not a browser form or fetch; SameSite=Lax still withholds the cookie.
    allowed = {o.strip() for o in os.getenv("ENGINE_ORIGINS", "").split(",") if o.strip()}
    return origin in allowed or urlsplit(origin).netloc == headers.get("host")


def _token(header: str) -> str | None:
    for part in header.split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE:
            return value
    return None


def _log_denied(user: User, path: str) -> None:
    with connect() as con:
        audit(con, "access.denied", "denied", user, target=path)


async def _admit(scope: dict[str, Any], headers: Headers, limit: int, too_large: HTTPException) -> None:
    """Raise an HTTPException, or set scope["state"]["user"] and return."""
    path, method = scope["path"], scope["method"]
    ip = scope["state"]["client_ip"]
    size = headers.get("content-length", "0")
    if not size.isdecimal() or len(size) > 12 or int(size) > limit + OVERHEAD:
        raise too_large
    # Generous per address, because a whole clinic or event may share one.
    if not limiter.allow(f"ip:{ip}", 1500):
        raise slow_down()
    if method not in ("GET", "HEAD", "OPTIONS") and not same_origin(headers):
        raise _error(403, "origin", "অনুরোধটি অন্য ওয়েবসাইট থেকে এসেছে। Cross-site request refused.")
    if path == "/api/auth/login" and not limiter.allow(f"login:{ip}", 60):
        raise slow_down()
    if path == "/api/auth/register" and not limiter.allow(f"register:{ip}", 20):
        raise slow_down()
    if path in PUBLIC or not path.startswith("/api/"):
        return

    user = await run_sync(resolve_session, _token(headers.get("cookie", "")))
    if user is None:
        raise _error(401, "login", "অনুগ্রহ করে লগইন করুন। Please sign in.")
    scan = path.startswith(SCAN_PATHS)
    if not limiter.allow(f"user:{user.id}", 300) or (scan and not limiter.allow(f"scan:{user.id}", 20)):
        raise slow_down()
    if not path.startswith("/api/auth/"):
        if user.role != "admin":
            notice = await run_sync(maintenance)
            if notice["on"]:
                raise _error(
                    503, "maintenance",
                    notice["message"] or "রক্ষণাবেক্ষণ চলছে। একটু পরে আসুন। Maintenance in progress.",
                )
        if user.must_change:
            raise _error(403, "password", "আগে নতুন পাসওয়ার্ড দিন। Set a new password first.")
    # A mother may check herself and her baby; lab reports are read and verified by her health worker.
    worker_only = path.startswith("/api/ocr/")
    if scan and user.role not in (("health_worker",) if worker_only else SCAN_ROLES):
        await run_sync(_log_denied, user, path)
        raise _error(403, "forbidden", "আপনার অ্যাকাউন্ট থেকে এটি করা যায় না। Your account cannot do this.")
    scope["state"]["user"] = user


class Guard:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started, status = time.perf_counter(), 500
        headers, path = Headers(scope=scope), scope["path"]
        scope.setdefault("state", {})["client_ip"] = client_ip(headers, scope)
        limit = MAX_JSON
        if path.startswith(UPLOAD_PATHS):
            limit = MAX_REPORT if path.startswith("/api/ocr/") else MAX_VIDEO
        too_large = _error(413, "too_large", f"{limit // MB} MB-এর মধ্যে ফাইল দিন। File is too large.")
        received = 0

        async def guarded_send(message: dict[str, Any]) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message).update(
                    {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
                )
            await send(message)

        async def counted_receive() -> dict[str, Any]:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit + OVERHEAD:
                    raise too_large  # an upload that hid its real size
            return message

        try:
            try:
                await _admit(scope, headers, limit, too_large)
            except HTTPException as exc:
                await _reply(guarded_send, exc)
                return
            await self.app(scope, counted_receive, guarded_send)
        finally:
            if path not in ("/api/ready", "/api/platform/health"):
                metrics.add(status, time.perf_counter() - started)


async def _reply(send: Any, exc: HTTPException) -> None:
    body = json.dumps({"detail": exc.detail}, ensure_ascii=False).encode()
    headers = {"content-type": "application/json", "content-length": str(len(body)), **(exc.headers or {})}
    await send(
        {
            "type": "http.response.start",
            "status": exc.status_code,
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        }
    )
    await send({"type": "http.response.body", "body": body})
