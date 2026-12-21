"""Administrator tools: people, sign-ins, assignments, activity, system status and maintenance.

An administrator manages accounts and the service. Clinical results are not returned here; the
programme totals in `platform_api` carry no names.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import shutil
import time
from datetime import timedelta
from typing import Any, Literal

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from engines.auth import (
    ONLINE_MINUTES,
    User,
    audit,
    clear_lock,
    create_user,
    end_sessions,
    fail,
    hash_password,
    iso,
    locked_accounts,
    mask_phone,
    normalize_phone,
    now,
    put_setting,
    require,
    session_live,
    temporary_password,
    token_hash,
)
from engines.db import ROOT, TABLES, _DB, connect, database_url
from engines.guard import limiter, maintenance, metrics, refresh_maintenance, scans, slow_down
from engines.platform_api import assign, assigned_patients

router = APIRouter()
admin = require("admin")
ANEMIA_HEALTH_URL = os.getenv("ANEMIA_HEALTH_URL", "http://127.0.0.1:8000/api/anemia/health")
Program = Literal["brac_chw", "rmg_factory", "dghs_clinic"]


def _user_row(con: _DB, user_id: str) -> Any:
    row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise fail(404, "not_found", "ব্যবহারকারী পাওয়া যায়নি। User not found.")
    return row


def _session_state(row: Any) -> str:
    """online: used in the last minutes. signed_in: session still valid. signed_out: ended."""
    if row["ended_at"]:
        return "signed_out"
    if not session_live(row["role"], row["last_seen_at"], row["expires_at"]):
        return "signed_out"
    return "online" if row["last_seen_at"] > iso(now() - timedelta(minutes=ONLINE_MINUTES)) else "signed_in"


# ---------------------------------------------------------------------- people


class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=2, max_length=80)
    role: Literal["mother", "health_worker", "lab", "admin"]
    program: Program | None = None
    facility: str | None = Field(default=None, max_length=120)
    patientId: str | None = Field(default=None, max_length=128)


class UserChange(BaseModel):
    active: bool | None = None
    name: str | None = Field(default=None, min_length=2, max_length=80)
    program: Program | None = None
    facility: str | None = Field(default=None, max_length=120)


@router.get("/api/admin/users")
def list_users(_: User = Depends(admin)):
    with connect() as con:
        users = con.execute("SELECT * FROM users ORDER BY role, username").fetchall()
        latest: dict[str, dict[str, Any]] = {}
        counts: dict[str, int] = {}
        for s in con.execute(
            "SELECT s.*, u.role FROM sessions s JOIN users u ON u.id = s.user_id"
            " WHERE s.ended_at IS NULL OR s.ended_at > ? ORDER BY s.last_seen_at",
            (iso(now() - timedelta(days=30)),),
        ):
            state = _session_state(s)
            known = latest.get(s["user_id"])
            rank = {"signed_out": 0, "signed_in": 1, "online": 2}
            if known is None or rank[state] >= rank[known["state"]]:
                latest[s["user_id"]] = {"state": state, "lastSeenAt": s["last_seen_at"]}
            if state != "signed_out":
                counts[s["user_id"]] = counts.get(s["user_id"], 0) + 1
        locked = locked_accounts(con)
        families: dict[str, int] = {
            r["worker_id"]: r["n"]
            for r in con.execute("SELECT worker_id, COUNT(*) AS n FROM assignments GROUP BY worker_id")
        }
        return [
            {
                "id": u["id"],
                "username": u["username"],
                "name": u["name"],
                "role": u["role"],
                "program": u["program"],
                "facility": u["facility"],
                "active": bool(u["active"]),
                "mustChangePassword": bool(u["must_change"]),
                "createdAt": u["created_at"],
                "lastLoginAt": u["last_login_at"],
                "lastSeenAt": latest.get(u["id"], {}).get("lastSeenAt"),
                "state": latest.get(u["id"], {}).get("state", "signed_out"),
                "openSessions": counts.get(u["id"], 0),
                "families": families.get(u["id"], 0),
                "lockedSeconds": locked.get(u["username"], 0),
            }
            for u in users
        ]


@router.post("/api/admin/users", status_code=201)
def add_user(body: NewUser, user: User = Depends(admin)):
    password = temporary_password()
    with connect() as con:
        username = body.username.lower()
        if con.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise fail(409, "exists", "এই ইউজারনেম আগে থেকেই আছে। Username already taken.")
        patient_id = None
        if body.role == "mother":
            patient_id = body.patientId
            _require_family(con, patient_id)
            if con.execute("SELECT 1 FROM users WHERE patient_id = ?", (patient_id,)).fetchone():
                raise fail(409, "exists", "এই মায়ের অ্যাকাউন্ট আছে। This mother already has an account.")
        uid = create_user(
            con, username, password, body.name.strip(), body.role, patient_id=patient_id,
            program=body.program, facility=body.facility, must_change=True, created_by=user.id,
        )
        audit(con, "user.create", user=user, target=username, detail=body.role)
    return {"id": uid, "username": username, "temporaryPassword": password}


@router.patch("/api/admin/users/{user_id}")
def change_user(user_id: str, body: UserChange, user: User = Depends(admin)):
    changes = body.model_dump(exclude_unset=True)
    with connect() as con:
        row = _user_row(con, user_id)
        if changes.get("active") is False and user_id == user.id:
            raise fail(409, "self", "নিজের অ্যাকাউন্ট বন্ধ করা যাবে না। You cannot disable your own account.")
        for column in ("name", "program", "facility"):
            if column in changes and not (column == "name" and changes[column] is None):
                con.execute(f"UPDATE users SET {column} = ? WHERE id = ?", (changes[column], user_id))
        if changes.get("active") is not None:
            con.execute("UPDATE users SET active = ? WHERE id = ?", (int(changes["active"]), user_id))
            if not changes["active"]:
                end_sessions(con, user_id, "account disabled")
        audit(con, "user.change", user=user, target=row["username"], detail=", ".join(
            f"{k}={v}" if k == "active" else k for k, v in changes.items()))
    return {"ok": True}


@router.post("/api/admin/users/{user_id}/reset-password")
def reset_password(user_id: str, user: User = Depends(admin)):
    password = temporary_password()
    hashed = hash_password(password)
    with connect() as con:
        row = _user_row(con, user_id)
        if user_id == user.id:
            raise fail(409, "self", "নিজের পাসওয়ার্ড 'পাসওয়ার্ড বদলান' থেকে বদলান। Use Change password.")
        _set_temporary(con, row, hashed)
        audit(con, "password.reset", user=user, target=row["username"])
    return {"username": row["username"], "temporaryPassword": password}


def _set_temporary(con: _DB, row: Any, hashed: str) -> None:
    con.execute("UPDATE users SET password_hash = ?, must_change = 1 WHERE id = ?", (hashed, row["id"]))
    end_sessions(con, row["id"], "password reset")
    clear_lock(con, row["username"])


@router.post("/api/admin/users/{user_id}/sign-out")
def sign_out_user(user_id: str, user: User = Depends(admin)):
    """For a lost or shared phone: ends every open session of one person."""
    with connect() as con:
        row = _user_row(con, user_id)
        ended = end_sessions(con, user_id, "signed out by admin", keep=user.session_id)
        audit(con, "session.end", user=user, target=row["username"], detail=f"{ended} session(s)")
    return {"ended": ended}


@router.get("/api/admin/sessions")
def list_sessions(limit: int = Query(default=200, ge=1, le=500), _: User = Depends(admin)):
    """Who signed in and out, when, and on what kind of device."""
    with connect() as con:
        rows = con.execute(
            "SELECT s.*, u.username, u.name, u.role FROM sessions s JOIN users u ON u.id = s.user_id"
            " ORDER BY s.created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    result = []
    for r in rows:
        state = _session_state(r)
        lapsed = state == "signed_out" and not r["ended_at"]
        result.append(
            {
                "id": r["id"],
                "userId": r["user_id"],
                "username": r["username"],
                "name": r["name"],
                "role": r["role"],
                "state": state,
                "device": r["device"],
                "signedInAt": r["created_at"],
                "lastSeenAt": r["last_seen_at"],
                "signedOutAt": r["last_seen_at"] if lapsed else r["ended_at"],
                "reason": "expired" if lapsed else r["end_reason"],
            }
        )
    return result


# -------------------------------------------------------------------- families


class Assignment(BaseModel):
    workerId: str | None = Field(default=None, max_length=64)


def _require_family(con: _DB, patient_id: str | None) -> Any:
    row = con.execute(
        "SELECT payload FROM records WHERE entity = 'patient' AND id = ? AND deleted_at IS NULL", (patient_id or "",)
    ).fetchone()
    if row is None:
        raise fail(404, "not_found", "এই পরিবার পাওয়া যায়নি। Family not found.")
    return row


@router.get("/api/admin/families")
def list_families(_: User = Depends(admin)):
    """Names and assignments only; no results, phone numbers or history."""
    with connect() as con:
        workers = {
            r["patient_id"]: r
            for r in con.execute(
                "SELECT a.patient_id, a.worker_id, u.name FROM assignments a JOIN users u ON u.id = a.worker_id"
            )
        }
        accounts = {r["patient_id"]: r["username"] for r in con.execute("SELECT patient_id, username FROM users WHERE role = 'mother'")}
        activity = {
            r["patient_id"]: r
            for r in con.execute(
                "SELECT patient_id, COUNT(*) AS n, MAX(received_at) AS last FROM records"
                " WHERE entity = 'screening' AND deleted_at IS NULL GROUP BY patient_id"
            )
        }
        families = []
        for r in con.execute("SELECT id, payload FROM records WHERE entity = 'patient' AND deleted_at IS NULL"):
            p, w, a = json.loads(r["payload"]), workers.get(r["id"]), activity.get(r["id"])
            families.append(
                {
                    "id": r["id"],
                    "mother": p.get("mother"),
                    "program": p.get("programType"),
                    "facility": p.get("facilityName"),
                    "workerId": w["worker_id"] if w else None,
                    "workerName": w["name"] if w else None,
                    "account": accounts.get(r["id"]),
                    "screenings": a["n"] if a else 0,
                    "lastActivityAt": a["last"] if a else None,
                }
            )
    return sorted(families, key=lambda f: (f["workerId"] is not None, f["mother"] or ""))


@router.put("/api/admin/families/{patient_id}/worker")
def assign_family(patient_id: str, body: Assignment, user: User = Depends(admin)):
    with connect() as con:
        _require_family(con, patient_id)
        if body.workerId is None:
            con.execute("DELETE FROM assignments WHERE patient_id = ?", (patient_id,))
            audit(con, "family.unassign", user=user, target=patient_id)
        else:
            worker = _user_row(con, body.workerId)
            if worker["role"] != "health_worker" or not worker["active"]:
                raise fail(422, "role", "একজন সক্রিয় স্বাস্থ্যকর্মী বেছে নিন। Choose an active health worker.")
            assign(con, patient_id, worker["id"])
            audit(con, "family.assign", user=user, target=patient_id, detail=f"to {worker['username']}")
    return {"ok": True}


@router.delete("/api/admin/families/{patient_id}")
def erase_family(patient_id: str, user: User = Depends(admin)):
    """Erase a family's data on request. Only empty markers remain, so old phones cannot restore it."""
    with connect() as con:
        _require_family(con, patient_id)
        erased = con.execute(
            "UPDATE records SET payload = '{}', deleted_at = ?, version = version + 1 WHERE patient_id = ?",
            (iso(now()), patient_id),
        ).rowcount
        con.execute("DELETE FROM vouchers WHERE patient_id = ?", (patient_id,))
        con.execute("DELETE FROM assignments WHERE patient_id = ?", (patient_id,))
        con.execute("DELETE FROM password_reset_otps WHERE patient_id = ?", (patient_id,))
        for row in con.execute("SELECT id FROM users WHERE patient_id = ?", (patient_id,)).fetchall():
            end_sessions(con, row["id"], "account erased")
            con.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
            con.execute("DELETE FROM users WHERE id = ?", (row["id"],))
        audit(con, "family.erase", user=user, target=patient_id, detail=f"{erased} record(s)")
    return {"erased": erased}


class MotherAccountRequest(BaseModel):
    otp: str | None = Field(default=None, max_length=12)
    phone: str | None = Field(default=None, max_length=20)


OTP_TTL_SECONDS = 300
OTP_MAX_ATTEMPTS = 5


def _send_sms_webhook(phone: str, code: str) -> bool:
    webhook = os.getenv("MATRINOVA_SMS_WEBHOOK_URL", "").strip()
    if not webhook:
        return False
    try:
        resp = httpx.post(
            webhook,
            json={"phone": phone, "message": f"MatriNova password reset OTP: {code} (valid 5 min)"},
            timeout=4.0,
        )
        return 200 <= resp.status_code < 300
    except httpx.HTTPError:
        return False


@router.post("/api/patients/{patient_id}/account/otp")
def send_mother_reset_otp(patient_id: str, user: User = Depends(require("health_worker"))):
    """Send a 6-digit password-reset OTP to the mother before an existing account can be reset."""
    if not limiter.allow(f"otp:{patient_id}", 5):
        raise slow_down()
    at = now()
    at_iso = iso(at)
    expires_iso = iso(at + timedelta(seconds=OTP_TTL_SECONDS))
    code = f"{secrets.randbelow(900000) + 100000}"
    code_hash = token_hash(f"otp:{patient_id}:{code}")
    with connect() as con:
        if patient_id not in assigned_patients(con, user.id):
            raise fail(403, "forbidden", "এই পরিবার আপনার তালিকায় নেই। Not one of your families.")
        family = json.loads(_require_family(con, patient_id)["payload"])
        row = con.execute("SELECT * FROM users WHERE patient_id = ?", (patient_id,)).fetchone()
        if row is None:
            raise fail(404, "not_found", "মায়ের অ্যাকাউন্ট এখনও খোলা হয়নি। Mother account does not exist yet.")
        if not row["active"]:
            raise fail(403, "disabled", "অ্যাকাউন্টটি বন্ধ। অ্যাডমিনকে জানান। Account disabled; ask the admin.")
        raw_phone = row["phone"] or family.get("phone") or family.get("contact")
        phone = normalize_phone(raw_phone) if raw_phone else None
        if not phone:
            raise fail(
                422,
                "no_phone",
                "মায়ের প্রোফাইলে ফোন নম্বর নেই। আগে ফোন নম্বর যোগ করুন। No phone number on file for this mother.",
            )
        masked = mask_phone(phone)
        con.execute(
            "INSERT INTO password_reset_otps (patient_id, user_id, requested_by, phone_masked, code_hash,"
            " code_preview, attempts, expires_at, created_at) VALUES (?,?,?,?,?,?,0,?,?)"
            " ON CONFLICT(patient_id) DO UPDATE SET user_id = excluded.user_id,"
            " requested_by = excluded.requested_by, phone_masked = excluded.phone_masked,"
            " code_hash = excluded.code_hash, code_preview = excluded.code_preview,"
            " attempts = 0, expires_at = excluded.expires_at, created_at = excluded.created_at",
            (patient_id, row["id"], user.id, masked, code_hash, code, expires_iso, at_iso),
        )
        audit(con, "password.reset.otp_sent", user=user, target=row["username"])
    sms_sent = _send_sms_webhook(phone, code)
    # Never return the OTP code to the health worker!
    return {
        "sent": True,
        "phoneMasked": masked,
        "expiresInSeconds": OTP_TTL_SECONDS,
        "delivery": "sms" if sms_sent else "in_app",
    }


@router.post("/api/patients/{patient_id}/account")
def mother_account(
    patient_id: str,
    body: MotherAccountRequest | None = None,
    user: User = Depends(require("health_worker")),
):
    """Open a new mother's account, or reset an existing one ONLY with mother-approved OTP."""
    password = temporary_password()
    hashed = hash_password(password)
    otp = (body.otp or "").strip() if body else ""
    provided_phone = body.phone if body else None
    with connect() as con:
        if patient_id not in assigned_patients(con, user.id):
            raise fail(403, "forbidden", "এই পরিবার আপনার তালিকায় নেই। Not one of your families.")
        family = json.loads(_require_family(con, patient_id)["payload"])
        row = con.execute("SELECT * FROM users WHERE patient_id = ?", (patient_id,)).fetchone()
        if row is not None:
            if not row["active"]:
                raise fail(403, "disabled", "অ্যাকাউন্টটি বন্ধ। অ্যাডমিনকে জানান। Account disabled; ask the admin.")
            username = row["username"]
            if not otp:
                audit(con, "password.reset.blocked", "denied", user=user, target=username, detail="otp_required")
                raise fail(
                    403,
                    "otp_required",
                    "মায়ের অনুমতি ছাড়া পাসওয়ার্ড বদলানো যাবে না। আগে মায়ের ফোনে OTP পাঠান। Mother's OTP approval is required.",
                )
            otp_row = con.execute(
                "SELECT * FROM password_reset_otps WHERE patient_id = ?", (patient_id,)
            ).fetchone()
            if (
                otp_row is None
                or otp_row["requested_by"] != user.id
                or otp_row["expires_at"] <= iso(now())
                or otp_row["attempts"] >= OTP_MAX_ATTEMPTS
            ):
                con.execute("DELETE FROM password_reset_otps WHERE patient_id = ?", (patient_id,))
                audit(con, "password.reset.otp_failed", "denied", user=user, target=username, detail="expired")
                raise fail(
                    403,
                    "otp_expired",
                    "OTP মেয়াদোত্তীর্ণ বা বাতিল হয়েছে। নতুন OTP পাঠান। OTP expired or missing; request a new one.",
                )
            expected = token_hash(f"otp:{patient_id}:{otp}")
            if not hmac.compare_digest(otp_row["code_hash"], expected):
                next_attempts = int(otp_row["attempts"]) + 1
                if next_attempts >= OTP_MAX_ATTEMPTS:
                    con.execute("DELETE FROM password_reset_otps WHERE patient_id = ?", (patient_id,))
                else:
                    con.execute(
                        "UPDATE password_reset_otps SET attempts = ? WHERE patient_id = ?",
                        (next_attempts, patient_id),
                    )
                audit(con, "password.reset.otp_failed", "denied", user=user, target=username, detail="invalid")
                raise fail(403, "otp_invalid", "OTP কোডটি সঠিক নয়। Invalid OTP code.")
            con.execute("DELETE FROM password_reset_otps WHERE patient_id = ?", (patient_id,))
            _set_temporary(con, row, hashed)
            audit(con, "password.reset", user=user, target=username, detail="otp_verified")
            return {"username": username, "temporaryPassword": password}

        phone: str | None = None
        if provided_phone and provided_phone.strip():
            phone = normalize_phone(provided_phone)
        elif family.get("phone") or family.get("contact"):
            try:
                phone = normalize_phone(str(family.get("phone") or family.get("contact")))
            except Exception:
                phone = None
        username = f"ma{secrets.randbelow(900000) + 100000}"
        while con.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            username = f"ma{secrets.randbelow(900000) + 100000}"
        create_user(
            con, username, password, str(family.get("mother"))[:80], "mother",
            phone=phone, patient_id=patient_id, program=family.get("programType"),
            must_change=True, created_by=user.id,
        )
        audit(con, "user.create", user=user, target=username, detail="mother")
        return {
            "username": username,
            "temporaryPassword": password,
            "phoneMasked": mask_phone(phone) if phone else None,
        }


# -------------------------------------------------------- activity and upkeep


@router.get("/api/admin/activity")
def activity(
    before: str | None = Query(default=None, max_length=40),
    only: Literal["signin", "problems"] | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    _: User = Depends(admin),
):
    where, args = ["1 = 1"], []
    if before:
        where.append("at < ?")
        args.append(before)
    if only == "signin":
        where.append("action IN ('login', 'logout')")
    elif only == "problems":
        where.append("outcome <> 'ok'")
    with connect() as con:
        rows = con.execute(
            f"SELECT * FROM audit_log WHERE {' AND '.join(where)} ORDER BY at DESC LIMIT ?", (*args, limit)
        ).fetchall()
    return [
        {k: r[k] for k in ("id", "at", "username", "role", "action", "outcome", "target", "detail")} for r in rows
    ]


def anemia_health() -> dict[str, Any]:
    started = time.perf_counter()
    try:
        ok = httpx.get(ANEMIA_HEALTH_URL, timeout=3, trust_env=False).status_code == 200
    except httpx.HTTPError:
        ok = False
    return {"ok": ok, "ms": round((time.perf_counter() - started) * 1000)}


def _memory_mb() -> int | None:
    """Memory used by the whole container (Linux); None elsewhere."""
    for path in ("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory/memory.usage_in_bytes"):
        try:
            with open(path, encoding="ascii") as f:
                return int(re.sub(r"\D", "", f.read()) or 0) // 1024**2
        except OSError:
            continue
    return None


@router.get("/api/admin/status")
def system_status(_: User = Depends(admin)):
    started = time.perf_counter()
    with connect() as con:
        con.execute("SELECT 1").fetchone()
        database_ms = round((time.perf_counter() - started) * 1000)
        tables = {t: con.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"] for t in TABLES if t != "app_settings"}
        open_rows = con.execute(
            "SELECT s.*, u.role FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.ended_at IS NULL"
        ).fetchall()
        since = iso(now() - timedelta(hours=24))
        failed = con.execute(
            "SELECT COUNT(*) AS n FROM audit_log WHERE action = 'login' AND outcome = 'failed' AND at > ?", (since,)
        ).fetchone()["n"]
        denied = con.execute(
            "SELECT COUNT(*) AS n FROM audit_log WHERE outcome = 'denied' AND at > ?", (since,)
        ).fetchone()["n"]
        last_sync = con.execute("SELECT MAX(at) AS at FROM audit_log WHERE action = 'sync' AND outcome = 'ok'").fetchone()["at"]
    # Count people, not sessions: one person may be signed in on several devices.
    online = {r["user_id"]: r["role"] for r in open_rows if _session_state(r) == "online"}
    signed_in = {r["user_id"] for r in open_rows if _session_state(r) != "signed_out"}
    disk = shutil.disk_usage(ROOT)
    return {
        "checkedAt": iso(now()),
        "uptimeSeconds": round(time.time() - metrics.started),
        "version": (os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("MATRINOVA_VERSION") or "local")[:7],
        "database": {"ok": True, "kind": "postgresql" if database_url() else "sqlite", "ms": database_ms},
        "anemia": anemia_health(),
        "engines": {"ok": True, "running": scans.running, "waiting": scans.waiting, "limit": scans.limit, "rejected": scans.rejected},
        "traffic": metrics.summary(),
        "memoryMb": _memory_mb(),
        "diskFreeGb": round(disk.free / 1024**3, 1),
        "people": {
            "online": len(online),
            "signedIn": len(signed_in),
            "workersOnline": sum(role == "health_worker" for role in online.values()),
        },
        "security": {"failedLogins24h": failed, "denied24h": denied},
        "lastSyncAt": last_sync,
        "rows": tables,
        "maintenance": maintenance(),
    }


class Maintenance(BaseModel):
    on: bool
    message: str = Field(default="", max_length=200)


@router.put("/api/admin/maintenance")
def set_maintenance(body: Maintenance, user: User = Depends(admin)):
    """Pause the app for everyone except administrators, with a message they will see."""
    with connect() as con:
        put_setting(con, "maintenance", body.model_dump())
        audit(con, "maintenance", user=user, detail="on" if body.on else "off")
    refresh_maintenance()
    return body
