"""Accounts, sessions and roles.

The server decides what each person may do. The browser only holds an unreadable (HttpOnly)
cookie with a random token; the database stores just that token's SHA-256.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from engines.db import connect

ROLES = ("mother", "health_worker", "lab", "admin")
COOKIE = "mn_session"
ONLINE_MINUTES = 5
# (idle limit, absolute limit). Admin is short; health workers spend long hours offline.
LIFETIMES: dict[str, tuple[timedelta, timedelta]] = {
    "admin": (timedelta(minutes=30), timedelta(hours=12)),
    "lab": (timedelta(hours=8), timedelta(hours=24)),
    "health_worker": (timedelta(hours=24), timedelta(days=7)),
    "mother": (timedelta(days=7), timedelta(days=30)),
}
MAX_FAILURES = 5  # for one account from one address
MAX_ACCOUNT_FAILURES = 30  # for one account from anywhere

router = APIRouter()


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def fail(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message}, headers=headers)


# ------------------------------------------------------------------ passwords

_hashing = threading.BoundedSemaphore(2)  # scrypt uses 32 MB per call; logins must not exhaust memory


def _scrypt(password: str, salt: bytes) -> bytes:
    with _hashing:
        return hashlib.scrypt(
            password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024**2, dklen=32
        )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return "scrypt$" + "$".join(base64.b64encode(x).decode() for x in (salt, _scrypt(password, salt)))


def check_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        return hmac.compare_digest(_scrypt(password, base64.b64decode(salt)), base64.b64decode(digest))
    except ValueError:
        return False


# Checked for unknown usernames so they take as long as known ones.
_DUMMY = hash_password(secrets.token_hex(8))


def temporary_password() -> str:
    """Easy to read out over the phone: no 0/O or 1/l."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3))


BD_PHONE_RE = re.compile(r"^(?:\+?880|0)(1[3-9]\d{8})$")
INTL_PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")


def normalize_phone(raw: str | None) -> str | None:
    """Normalize Bangladeshi (01XXXXXXXXX) or international phone numbers; raise 422 if invalid."""
    if raw is None:
        return None
    cleaned = re.sub(r"[\s().-]+", "", raw.strip())
    if not cleaned:
        return None
    match = BD_PHONE_RE.match(cleaned)
    if match:
        return "0" + match.group(1)
    if INTL_PHONE_RE.match(cleaned):
        return cleaned
    raise fail(422, "phone", "সঠিক মোবাইল নম্বর দিন (যেমন: 017XXXXXXXX)। Enter a valid mobile number.")


def mask_phone(phone: str | None) -> str:
    if not phone or len(phone) < 7:
        return "নিবন্ধিত নম্বর"
    return f"{phone[:3]}{'*' * max(3, len(phone) - 7)}{phone[-4:]}"


# ---------------------------------------------------------------------- users


@dataclass(frozen=True)
class User:
    id: str
    username: str
    name: str
    role: str
    patient_id: str | None
    program: str | None
    facility: str | None
    must_change: bool
    session_id: str
    phone: str | None = None

    @classmethod
    def from_row(cls, row: Any, session_id: str) -> User:
        try:
            phone = row["phone"]
        except (KeyError, IndexError):
            phone = None
        return cls(
            row["id"], row["username"], row["name"], row["role"], row["patient_id"],
            row["program"], row["facility"], bool(row["must_change"]), session_id, phone,
        )

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "name": self.name,
            "role": self.role,
            "phone": self.phone,
            "patientId": self.patient_id,
            "program": self.program,
            "facility": self.facility,
            "mustChangePassword": self.must_change,
        }


def audit(
    con: Any,
    action: str,
    outcome: str = "ok",
    user: User | None = None,
    target: str | None = None,
    detail: str | None = None,
    username: str | None = None,
) -> None:
    """Append one activity entry. Never pass patient names, phones or results here."""
    con.execute(
        "INSERT INTO audit_log (id, at, user_id, username, role, action, outcome, target, detail)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (
            secrets.token_hex(12),
            iso(now()),
            user.id if user else None,
            user.username if user else username,
            user.role if user else None,
            action,
            outcome,
            target,
            detail[:200] if detail else None,
        ),
    )


def create_user(
    con: Any,
    username: str,
    password: str,
    name: str,
    role: str,
    *,
    phone: str | None = None,
    patient_id: str | None = None,
    program: str | None = None,
    facility: str | None = None,
    must_change: bool = False,
    created_by: str | None = None,
) -> str:
    uid = "u-" + secrets.token_hex(8)
    con.execute(
        "INSERT INTO users (id, username, name, role, phone, patient_id, program, facility, password_hash,"
        " active, must_change, created_at, created_by) VALUES (?,?,?,?,?,?,?,?,?,1,?,?,?)",
        (
            uid, username.strip().lower(), name, role, phone, patient_id, program, facility,
            hash_password(password), int(must_change), iso(now()), created_by,
        ),
    )
    return uid


def end_sessions(con: Any, user_id: str, reason: str, keep: str = "") -> int:
    return con.execute(
        "UPDATE sessions SET ended_at = ?, end_reason = ? WHERE user_id = ? AND ended_at IS NULL AND id <> ?",
        (iso(now()), reason, user_id, keep),
    ).rowcount


# ------------------------------------------------------------------- sessions


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_live(role: str, last_seen_at: str, expires_at: str) -> bool:
    at = now()
    return expires_at > iso(at) and last_seen_at > iso(at - LIFETIMES[role][0])


def resolve_session(token: str | None) -> User | None:
    """Return the signed-in user, or None. Expired sessions are closed here."""
    if not token or len(token) > 200:
        return None
    with connect() as con:
        row = con.execute(
            "SELECT s.id AS sid, s.last_seen_at, s.expires_at, u.* FROM sessions s JOIN users u"
            " ON u.id = s.user_id WHERE s.token_hash = ? AND s.ended_at IS NULL AND u.active = 1",
            (token_hash(token),),
        ).fetchone()
        if row is None:
            return None
        at = now()
        if not session_live(row["role"], row["last_seen_at"], row["expires_at"]):
            con.execute(
                "UPDATE sessions SET ended_at = ?, end_reason = 'expired' WHERE id = ?", (iso(at), row["sid"])
            )
            return None
        if row["last_seen_at"] < iso(at - timedelta(seconds=45)):
            con.execute("UPDATE sessions SET last_seen_at = ? WHERE id = ?", (iso(at), row["sid"]))
        return User.from_row(row, row["sid"])


def current_user(request: Request) -> User:
    """Set by `engines.guard.Guard`; a missing user is always an error, never a guest."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise fail(401, "login", "অনুগ্রহ করে লগইন করুন। Please sign in.")
    return user


def require(*roles: str) -> Callable[[Request], User]:
    def check(request: Request) -> User:
        user = current_user(request)
        if user.role not in roles:
            with connect() as con:
                audit(con, "access.denied", "denied", user, target=request.url.path)
            raise fail(403, "forbidden", "এই কাজের অনুমতি আপনার নেই। Not allowed for your role.")
        return user

    return check


def cookie_secure() -> bool:
    # TLS ends at the host's edge, so the container cannot detect it. Set explicitly when hosted.
    return os.getenv("MATRINOVA_COOKIE_SECURE", "0") == "1"


def _device(request: Request) -> str:
    ua = request.headers.get("user-agent", "")

    def first(pairs: tuple[tuple[str, str], ...], default: str) -> str:
        return next((name for key, name in pairs if key in ua), default)

    system = first(
        (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
         ("Mac OS", "Mac"), ("Linux", "Linux")), "Unknown")
    browser = first(
        (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
         ("Safari/", "Safari")), "Browser")
    return f"{browser} · {system}"


# -------------------------------------------------------------------- lockout


def locked_seconds(con: Any, keys: list[str]) -> int:
    at = now()
    wait = 0
    for key in keys:
        row = con.execute("SELECT locked_until FROM login_attempts WHERE key = ?", (key,)).fetchone()
        if row and row["locked_until"] and row["locked_until"] > iso(at):
            until = datetime.fromisoformat(row["locked_until"].replace("Z", "+00:00"))
            wait = max(wait, int((until - at).total_seconds()) + 1)
    return wait


def locked_accounts(con: Any) -> dict[str, int]:
    """username -> seconds left, whether locked everywhere or only for one address."""
    at = now()
    found: dict[str, int] = {}
    for row in con.execute("SELECT key, locked_until FROM login_attempts WHERE locked_until > ?", (iso(at),)):
        name = row["key"].split(":", 1)[1].split("|", 1)[0]
        until = datetime.fromisoformat(row["locked_until"].replace("Z", "+00:00"))
        found[name] = max(found.get(name, 0), int((until - at).total_seconds()) + 1)
    return found


def _record_failure(con: Any, key: str, limit: int) -> None:
    at = now()
    row = con.execute("SELECT failures, last_at FROM login_attempts WHERE key = ?", (key,)).fetchone()
    recent = row is not None and row["last_at"] > iso(at - timedelta(hours=1))
    failures = (row["failures"] if recent else 0) + 1
    locked = None
    if failures >= limit:  # 30 s, 60 s, 2 min ... up to 15 min
        locked = iso(at + timedelta(seconds=min(30 * 2 ** min(failures - limit, 10), 900)))
    con.execute(
        "INSERT INTO login_attempts (key, failures, last_at, locked_until) VALUES (?,?,?,?)"
        " ON CONFLICT(key) DO UPDATE SET failures = excluded.failures, last_at = excluded.last_at,"
        " locked_until = excluded.locked_until",
        (key, failures, iso(at), locked),
    )


def clear_lock(con: Any, username: str) -> None:
    con.execute(
        "DELETE FROM login_attempts WHERE key = ? OR substr(key, 1, ?) = ?",
        (f"user:{username}", len(username) + 6, f"pair:{username}|"),
    )


# --------------------------------------------------------------------- routes


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    username: str = Field(min_length=3, max_length=64)
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["mother", "health_worker"] = "mother"
    age: int = Field(default=25, ge=12, le=60)
    weeks: int = Field(default=0, ge=0, le=42)
    baby: str | None = Field(default=None, max_length=80)
    babyMonths: int = Field(default=0, ge=0, le=59)
    program: Literal["brac_chw", "rmg_factory", "dghs_clinic"] | None = None
    facility: str | None = Field(default=None, max_length=120)


USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=128)
    new: str = Field(min_length=8, max_length=128)


@router.post("/api/auth/register", status_code=201)
def register(body: Register, request: Request, response: Response):
    """Self-registration for mothers and health workers. Admin & lab accounts require an admin."""
    username = body.username.strip().lower()
    name = body.name.strip()
    if not USERNAME_RE.match(username):
        raise fail(
            422,
            "username",
            "ইউজারনেমে শুধু ইংরেজি ছোট অক্ষর, সংখ্যা, ডট বা হাইফেন দিন (কমপক্ষে ৩ অক্ষর)। Use 3+ letters, numbers, . or -.",
        )
    if not name:
        raise fail(422, "name", "পূর্ণ নাম লিখুন। Enter your name.")
    phone = normalize_phone(body.phone)
    if not phone:
        raise fail(422, "phone", "সঠিক মোবাইল নম্বর দিন (যেমন: 017XXXXXXXX)। Enter a valid mobile number.")
    if body.password.lower() == username:
        raise fail(422, "weak", "ইউজারনেম আর পাসওয়ার্ড এক রাখা যাবে না। Choose a stronger password.")

    # Hash outside the database transaction.
    hashed = hash_password(body.password)
    at = now()
    at_iso = iso(at)
    uid = "u-" + secrets.token_hex(8)
    patient_id = ("p-" + secrets.token_hex(6)) if body.role == "mother" else None
    program = body.program if body.role == "health_worker" else None
    facility = (body.facility or "").strip() or None if body.role == "health_worker" else None
    token = secrets.token_urlsafe(32)
    session_id = secrets.token_hex(8)
    _, absolute = LIFETIMES[body.role]
    device = _device(request)

    with connect() as con:
        exists = con.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
        if exists is not None:
            raise fail(409, "taken", "এই ইউজারনেম আগেই নেওয়া হয়েছে। Username already taken.")
        con.execute(
            "INSERT INTO users (id, username, name, role, phone, patient_id, program, facility, password_hash,"
            " active, must_change, created_at, created_by, last_login_at) VALUES (?,?,?,?,?,?,?,?,?,1,0,?,?,?)",
            (uid, username, name, body.role, phone, patient_id, program, facility, hashed, at_iso, "self", at_iso),
        )
        if patient_id is not None:
            maternal_status = "pregnant" if body.weeks > 0 else "non_pregnant"
            baby_name = (body.baby or "").strip()
            children = (
                [
                    {
                        "id": "c-" + secrets.token_hex(5),
                        "name": baby_name,
                        "months": body.babyMonths,
                        "createdAt": at_iso,
                        "motherId": patient_id,
                    }
                ]
                if baby_name
                else []
            )
            patient_payload = {
                "id": patient_id,
                "mother": name,
                "phone": phone,
                "age": body.age,
                "weeks": body.weeks,
                "baby": baby_name,
                "babyMonths": body.babyMonths if baby_name else 0,
                "children": children,
                "activeChildId": children[0]["id"] if children else None,
                "maternalStatus": maternal_status,
                "createdAt": at_iso,
                "updatedAt": at_iso,
            }
            con.execute(
                "INSERT INTO records (entity, id, patient_id, updated_at, payload, received_at, version, updated_by)"
                " VALUES ('patient', ?, ?, ?, ?, ?, 1, ?)",
                (patient_id, patient_id, at_iso, json.dumps(patient_payload, ensure_ascii=False), at_iso, uid),
            )
        con.execute(
            "INSERT INTO sessions (token_hash, id, user_id, created_at, last_seen_at, expires_at, device)"
            " VALUES (?,?,?,?,?,?,?)",
            (token_hash(token), session_id, uid, at_iso, at_iso, iso(at + absolute), device),
        )
        user = User(uid, username, name, body.role, patient_id, program, facility, False, session_id, phone)
        audit(con, "register", user=user, detail=device)

    response.set_cookie(
        COOKIE, token, max_age=int(absolute.total_seconds()), httponly=True, secure=cookie_secure(),
        samesite="lax", path="/",
    )
    return user.public()


@router.post("/api/auth/login")
def login(body: Login, request: Request, response: Response):
    username = body.username.strip().lower()
    pair, account = f"pair:{username}|{request.state.client_ip}", f"user:{username}"
    with connect() as con:
        wait = locked_seconds(con, [pair, account])
        row = None if wait else con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if wait:
        raise fail(
            429, "locked", f"অনেকবার ভুল হয়েছে। {wait} সেকেন্ড পরে চেষ্টা করুন। Too many attempts.",
            {"Retry-After": str(wait)},
        )
    # Hashing is slow on purpose, so it runs outside any database transaction.
    good = check_password(body.password, row["password_hash"] if row else _DUMMY)
    if not (row and good and row["active"]):
        with connect() as con:
            con.execute("DELETE FROM login_attempts WHERE last_at < ?", (iso(now() - timedelta(days=1)),))
            _record_failure(con, pair, MAX_FAILURES)
            _record_failure(con, account, MAX_ACCOUNT_FAILURES)
            # What was typed as a username may be a password, so unknown names are not stored.
            audit(con, "login", "failed", username=username if row else "(unknown)")
        raise fail(401, "credentials", "ইউজারনেম বা পাসওয়ার্ড সঠিক নয়। Wrong username or password.")
    token = secrets.token_urlsafe(32)
    at = now()
    _, absolute = LIFETIMES[row["role"]]
    user = User.from_row(row, secrets.token_hex(8))
    device = _device(request)
    with connect() as con:
        clear_lock(con, username)
        con.execute(
            "INSERT INTO sessions (token_hash, id, user_id, created_at, last_seen_at, expires_at, device)"
            " VALUES (?,?,?,?,?,?,?)",
            (token_hash(token), user.session_id, user.id, iso(at), iso(at), iso(at + absolute), device),
        )
        con.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (iso(at), user.id))
        audit(con, "login", user=user, detail=device)
    response.set_cookie(
        COOKIE, token, max_age=int(absolute.total_seconds()), httponly=True, secure=cookie_secure(),
        samesite="lax", path="/",
    )
    return user.public()


def _sign_out(user: User, response: Response, everywhere: bool) -> dict[str, Any]:
    with connect() as con:
        if everywhere:
            ended = end_sessions(con, user.id, "signed out everywhere")
        else:
            ended = con.execute(
                "UPDATE sessions SET ended_at = ?, end_reason = 'signed out' WHERE id = ? AND ended_at IS NULL",
                (iso(now()), user.session_id),
            ).rowcount
        audit(con, "logout", user=user, detail="all devices" if everywhere else None)
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=cookie_secure(), samesite="lax")
    return {"ended": ended}


@router.post("/api/auth/logout")
def logout(response: Response, user: User = Depends(current_user)):
    return _sign_out(user, response, False)


@router.post("/api/auth/logout-all")
def logout_all(response: Response, user: User = Depends(current_user)):
    return _sign_out(user, response, True)


@router.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return user.public()


@router.get("/api/scan/verify")
def verify_scan(user: User = Depends(require("health_worker", "mother"))):
    """Asked by the anemia service before it reads a photo."""
    return {"ok": True}


@router.post("/api/auth/password")
def change_password(body: PasswordChange, user: User = Depends(current_user)):
    with connect() as con:
        stored = con.execute("SELECT password_hash FROM users WHERE id = ?", (user.id,)).fetchone()["password_hash"]
    if not check_password(body.current, stored):
        with connect() as con:
            audit(con, "password.change", "failed", user)
        raise fail(400, "credentials", "বর্তমান পাসওয়ার্ড সঠিক নয়। Current password is wrong.")
    if body.new == body.current or body.new.lower() == user.username:
        raise fail(400, "weak", "অন্য একটি পাসওয়ার্ড দিন। Choose a different password.")
    hashed = hash_password(body.new)
    with connect() as con:
        con.execute("UPDATE users SET password_hash = ?, must_change = 0 WHERE id = ?", (hashed, user.id))
        end_sessions(con, user.id, "password changed", keep=user.session_id)
        audit(con, "password.change", user=user)
    return {**user.public(), "mustChangePassword": False}


# ------------------------------------------------------------------- settings


def get_setting(con: Any, key: str) -> Any:
    row = con.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else None


def put_setting(con: Any, key: str, value: Any) -> None:
    con.execute(
        "INSERT INTO app_settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, json.dumps(value, ensure_ascii=False)),
    )


def hash_secret(con: Any) -> bytes:
    """Key for pseudonyms: from the environment, else generated once and kept in the database."""
    configured = os.getenv("MATRINOVA_HASH_SECRET")
    if configured:
        return configured.encode()
    if get_setting(con, "hash_secret") is None:
        con.execute(
            "INSERT INTO app_settings (key, value) VALUES ('hash_secret', ?) ON CONFLICT(key) DO NOTHING",
            (json.dumps(secrets.token_hex(32)),),
        )
    return str(get_setting(con, "hash_secret")).encode()


def pseudonym(secret: bytes, value: str | None, prefix: str = "P-") -> str:
    return prefix + hmac.new(secret, value.encode(), hashlib.sha256).hexdigest()[:10] if value else ""
