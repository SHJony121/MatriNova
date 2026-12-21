"""MatriNova care records: offline sync, partner-lab vouchers and programme totals.

Every route needs a signed-in user (see `engines.guard`). Ownership is checked here, record by
record: a health worker reaches only assigned families, a mother only her own.

Privacy rules:
* A partner lab sees a voucher's code, test and status, never a name, phone or diagnosis.
* Programme exports are aggregate or pseudonymous (no names, phones or free text).
"""

from __future__ import annotations

import csv
import io
import json
import secrets
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from engines.auth import User, audit, fail, hash_secret, iso, now, pseudonym, require
from engines.db import DB_ERRORS, _DB, connect, database_url, now_iso
from engines.guard import limiter, slow_down

VoucherStatus = Literal["upcoming", "completed", "missed", "rescheduled"]
OPEN_STATUSES = ("upcoming", "missed", "rescheduled")  # only a lab can complete a voucher
PROGRAMS = ("brac_chw", "rmg_factory", "dghs_clinic")
ENTITIES = {
    "patients": "patient",
    "screenings": "screening",
    "labRecords": "labReport",
    "vouchers": "voucher",
    "pregnancies": "pregnancy",
    "followUps": "followUp",
}
DELETABLE = ("labReport", "followUp")
VOUCHER_DISCOUNT = 10.0
MAX_RECORD = 100_000  # characters of JSON in one record

router = APIRouter()
worker_only = require("health_worker")


@router.get("/api/platform/health")
def platform_health():
    """Report active database backend & connectivity without exposing credentials."""
    backend = "postgresql" if database_url() is not None else "sqlite"
    with connect() as con:
        con.execute("SELECT 1").fetchone()
    return {"status": "ok", "database": backend, "connected": True}


# ------------------------------------------------------------- ownership


def assigned_patients(con: _DB, worker_id: str) -> set[str]:
    rows = con.execute("SELECT patient_id FROM assignments WHERE worker_id = ?", (worker_id,))
    return {r["patient_id"] for r in rows}


def assign(con: _DB, patient_id: str, worker_id: str) -> None:
    con.execute(
        "INSERT INTO assignments (patient_id, worker_id, since) VALUES (?,?,?)"
        " ON CONFLICT(patient_id) DO UPDATE SET worker_id = excluded.worker_id, since = excluded.since",
        (patient_id, worker_id, now_iso()),
    )


# ------------------------------------------------------------------ sync


class Refused(ValueError):
    """The server will never accept this record from this user; retrying is pointless."""


class SyncBatch(BaseModel):
    patients: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    screenings: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)
    labRecords: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)
    vouchers: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    pregnancies: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    followUps: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)
    deleted: list[str] = Field(default_factory=list, max_length=2000)


def _patient_ref(entity: str, rec: dict[str, Any]) -> str:
    key = {"patient": "id", "pregnancy": "motherId"}.get(entity, "patientId")
    return str(rec.get(key) or "")


def _text(rec: dict[str, Any], key: str, allowed: tuple[str, ...] | None = None) -> None:
    value = rec.get(key)
    if not isinstance(value, str) or not value.strip() or (allowed and value not in allowed):
        raise ValueError(f"invalid {key}")


def _validate(entity: str, rec: dict[str, Any]) -> None:
    """Check the fields other people's screens and the programme totals depend on."""
    if entity == "patient":
        _text(rec, "mother")
        if rec.get("programType") not in (None, *PROGRAMS):
            raise ValueError("invalid programType")
        if not isinstance(rec.get("children", []), list):
            raise ValueError("invalid children")
    elif entity == "screening":
        _text(rec, "module", ("anemia", "diabetes", "breathing"))
        _text(rec, "severity", ("green", "yellow", "red"))
        _text(rec, "createdAt")
        created = datetime.fromisoformat(rec["createdAt"].replace("Z", "+00:00"))
        if created.tzinfo is None or created > now() + timedelta(days=1):
            raise ValueError("screening date is in the future")
    elif entity == "followUp":
        _text(rec, "title")
        _text(rec, "scheduledAt")
        _text(rec, "status", ("upcoming", "completed", "missed", "rescheduled"))
    elif entity == "pregnancy":
        _text(rec, "status", ("active", "delivered", "ended"))


def _content(rec: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in rec.items() if k not in ("updatedAt", "rev")}


def _save_voucher(con: _DB, rec: dict[str, Any], patient_id: str) -> None:
    """Insert, or update the follow-up status. A lab's redemption is never undone by a device."""
    code = str(rec.get("code") or "").strip().upper()
    if not code.startswith("MN-") or len(code) > 24:
        raise ValueError("invalid voucher code")
    status = rec.get("status") if rec.get("status") in OPEN_STATUSES else "upcoming"
    row = con.execute("SELECT * FROM vouchers WHERE code = ? OR id = ?", (code, rec["id"])).fetchone()
    if row is None:
        issued = now()
        con.execute(
            "INSERT INTO vouchers (code, id, patient_id, test, discount_pct, status, issued_at,"
            " expires_at, history, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                code, rec["id"], patient_id, str(rec.get("test") or "Lab test")[:120], VOUCHER_DISCOUNT,
                status, iso(issued), iso(issued + timedelta(days=30)),
                json.dumps([{"status": "upcoming", "at": iso(issued), "note": "issued"}]), now_iso(),
            ),
        )
        return
    if row["id"] != rec["id"] or row["patient_id"] != patient_id:
        raise ValueError("voucher code already used")  # the device issues a new code
    if row["redeemed_at"] or status == row["status"]:
        return
    _set_voucher_status(con, row, status)


def _set_voucher_status(con: _DB, row: Any, status: str, note: str | None = None) -> None:
    at = now_iso()
    history = json.loads(row["history"]) + [{"status": status, "at": at, "note": note}]
    con.execute(
        "UPDATE vouchers SET status = ?, history = ?, updated_at = ? WHERE code = ? AND redeemed_at IS NULL",
        (status, json.dumps(history), at, row["code"]),
    )


def _save_record(con: _DB, user: User, entity: str, rec: dict[str, Any], mine: set[str]) -> tuple[int, bool]:
    """Store one record. Returns (version, conflict). Raises Refused or ValueError."""
    rid, pid = str(rec["id"]), _patient_ref(entity, rec)
    if not pid or len(pid) > 128:
        raise ValueError("missing patient")
    row = con.execute("SELECT * FROM records WHERE entity = ? AND id = ?", (entity, rid)).fetchone()
    is_new_family = entity == "patient" and row is None
    if pid not in mine and not is_new_family:
        raise Refused("forbidden")
    if row is not None and row["deleted_at"]:
        raise Refused("deleted")
    if row is not None and row["patient_id"] != pid:
        raise Refused("forbidden")  # a record never moves to another family
    _validate(entity, rec)
    if entity == "screening":
        # Who did the test comes from the login, never from the device.
        rec.pop("doneBy", None)
        done_by = json.loads(row["payload"]).get("doneBy") if row else user.role
        if done_by:
            rec["doneBy"] = done_by
    if is_new_family:
        assign(con, rid, user.id)
        mine.add(rid)
    if entity == "patient":
        # A device that left these blank must not erase them when it sends the family again.
        known = json.loads(row["payload"]) if row else {"programType": user.program, "facilityName": user.facility}
        for key in ("programType", "facilityName"):
            if not rec.get(key) and known.get(key):
                rec[key] = known[key]
    stamp = iso(now())  # the server's clock, so a wrong phone clock cannot win
    payload = json.dumps({**rec, "updatedAt": stamp}, ensure_ascii=False)
    if len(payload) > MAX_RECORD:
        raise ValueError("record too large")
    if row is None:
        con.execute(
            "INSERT INTO records (entity, id, patient_id, updated_at, payload, received_at, version, updated_by)"
            " VALUES (?,?,?,?,?,?,1,?)",
            (entity, rid, pid, stamp, payload, stamp, user.session_id),
        )
        return 1, False
    if _content(json.loads(row["payload"])) == _content(rec):
        return row["version"], False  # a repeat after a lost reply
    if entity == "screening":
        return row["version"], True  # results are never rewritten
    base = rec.get("rev")
    if base is not None and base != row["version"] and row["updated_by"] != user.session_id:
        return row["version"], True  # changed on another device since this one last looked
    con.execute(
        "UPDATE records SET updated_at = ?, payload = ?, received_at = ?, version = version + 1, updated_by = ?"
        " WHERE entity = ? AND id = ?",
        (stamp, payload, stamp, user.session_id, entity, rid),
    )
    return row["version"] + 1, False


def _delete_record(con: _DB, qid: str, mine: set[str]) -> None:
    entity, _, rid = qid.partition(":")
    if entity not in DELETABLE:
        raise Refused("forbidden")
    row = con.execute("SELECT patient_id FROM records WHERE entity = ? AND id = ?", (entity, rid)).fetchone()
    if row is None:
        return
    if row["patient_id"] not in mine:
        raise Refused("forbidden")
    con.execute(
        "UPDATE records SET deleted_at = ?, payload = '{}', version = version + 1 WHERE entity = ? AND id = ?",
        (iso(now()), entity, rid),
    )


@router.post("/api/sync")
def sync(batch: SyncBatch, user: User = Depends(require("health_worker", "mother"))):
    """Save a device's queued changes. Each record is accepted or refused on its own.

    A mother may add results of home checks on herself and her baby, and change nothing else.
    """
    synced: list[str] = []
    failed: list[str] = []
    conflicts: list[str] = []
    reasons: dict[str, str] = {}
    versions: dict[str, int] = {}
    with connect() as con:
        home = user.role == "mother"
        mine = {user.patient_id} - {None, ""} if home else assigned_patients(con, user.id)
        jobs: list[tuple[str, str, dict[str, Any] | None]] = [
            (f"{entity}:{rec.get('id') or ''}", entity, rec)
            for key, entity in ENTITIES.items()
            for rec in getattr(batch, key)
        ]
        jobs += [(qid, "", None) for qid in batch.deleted]
        for number, (qid, entity, rec) in enumerate(jobs):
            try:
                with con.savepoint(f"sp_sync_{number}"):
                    if home and entity != "screening":
                        raise Refused("forbidden")
                    if rec is None:
                        _delete_record(con, qid, mine)
                    else:
                        if not rec.get("id") or len(str(rec["id"])) > 128:
                            raise ValueError("invalid id")
                        # Never keep in-memory-only fields even if a device sends them.
                        clean = {k: v for k, v in rec.items() if k not in ("debug_overlay", "waveform")}
                        clean["id"] = str(rec["id"])
                        versions[qid], conflict = _save_record(con, user, entity, clean, mine)
                        if entity == "voucher":
                            _save_voucher(con, clean, _patient_ref(entity, clean))
                        if conflict:
                            conflicts.append(qid)
                synced.append(qid)
            except (ValueError, KeyError, TypeError, AttributeError, *DB_ERRORS) as exc:
                failed.append(qid)
                reasons[qid] = str(exc) if isinstance(exc, Refused) else "invalid"
        refused = sum(r == "forbidden" for r in reasons.values())
        if refused:
            audit(con, "sync", "denied", user, detail=f"{refused} record(s) this account may not change")
        if synced:
            audit(con, "sync", "ok", user, detail=f"{len(synced)} saved, {len(failed)} refused, {len(conflicts)} conflicts")
    return {
        "syncedIds": synced,
        "failedIds": failed,
        "conflictIds": conflicts,
        "reasons": reasons,
        "versions": versions,
        "serverTime": now_iso(),
    }


@router.get("/api/records")
def my_records(user: User = Depends(require("health_worker", "mother"))):
    """Everything this person may see, and nothing else. The device mirrors this answer."""
    if user.role == "mother":
        scope, arg = "SELECT CAST(? AS TEXT)", user.patient_id or ""
    else:
        scope, arg = "SELECT patient_id FROM assignments WHERE worker_id = ?", user.id
    found: dict[str, list[dict[str, Any]]] = {entity: [] for entity in ENTITIES.values()}
    with connect() as con:
        for row in con.execute(
            f"SELECT entity, payload, version FROM records WHERE deleted_at IS NULL AND patient_id IN ({scope})", (arg,)
        ):
            found[row["entity"]].append({**json.loads(row["payload"]), "rev": row["version"]})
        sent = {v.get("id"): v for v in found["voucher"]}
        vouchers = [
            {**sent.get(row["id"], {}), **_voucher_private(row)}
            for row in con.execute(f"SELECT * FROM vouchers WHERE patient_id IN ({scope})", (arg,))
        ]
        care = None
        if user.role == "mother":
            care = con.execute(
                "SELECT u.name, u.facility FROM assignments a JOIN users u ON u.id = a.worker_id"
                " WHERE a.patient_id = ?",
                (arg,),
            ).fetchone()
        accounts = [
            r["patient_id"]
            for r in con.execute(f"SELECT patient_id FROM users WHERE role = 'mother' AND patient_id IN ({scope})", (arg,))
        ]
    return {
        "patients": found["patient"],
        "screenings": found["screening"],
        "labReports": found["labReport"],
        "pregnancies": found["pregnancy"],
        "followUps": found["followUp"],
        "vouchers": vouchers,
        "careWorker": {"name": care["name"], "facility": care["facility"]} if care else None,
        "withAccount": accounts,
        "serverTime": now_iso(),
    }


@router.post("/api/labs")
def upsert_lab(record: dict[str, Any], user: User = Depends(worker_only)):
    """Save one verified manual lab record (same path as /api/sync)."""
    return sync(SyncBatch(labRecords=[record]), user)


BANGLADESH = timedelta(hours=6)  # A birth this morning in Dhaka may still be "tomorrow" in UTC.


class MotherDelivery(BaseModel):
    babyName: str = Field(min_length=1, max_length=80)
    dob: str = Field(min_length=10, max_length=10)
    sex: Literal["male", "female"] | None = None
    birthWeightKg: float | None = Field(default=None, ge=0.5, le=7.0)


@router.post("/api/mother/delivery")
def record_mother_delivery(body: MotherDelivery, user: User = Depends(require("mother"))):
    """Allow a signed-in mother to record her own delivery and add her newborn."""
    pid = user.patient_id
    if not pid:
        raise fail(404, "missing", "রোগীর প্রোফাইল পাওয়া যায়নি। Mother profile not found.")
    baby_name = body.babyName.strip()
    if not baby_name:
        raise fail(422, "baby", "নবজাতকের নাম লিখুন। Enter the newborn's name.")
    stamp = iso(now())
    try:
        born = datetime.strptime(body.dob, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        months = max(0, min(59, int((now() - born).days // 30.4375)))
    except ValueError as exc:
        raise fail(422, "dob", "সঠিক জন্মতারিখ দিন। Use YYYY-MM-DD.") from exc
    if born.date() > (now() + BANGLADESH).date():
        raise fail(422, "dob", "জন্মতারিখ ভবিষ্যতের হতে পারে না। The birth date cannot be in the future.")

    with connect() as con:
        row = con.execute(
            "SELECT payload, version FROM records WHERE entity = 'patient' AND id = ? AND deleted_at IS NULL",
            (pid,),
        ).fetchone()
        if row is None:
            raise fail(404, "missing", "রোগীর প্রোফাইল পাওয়া যায়নি। Mother profile not found.")
        patient = json.loads(row["payload"])
        # A repeat after a lost reply must not add the same baby twice.
        for child in patient.get("children") or []:
            if child.get("name") == baby_name and child.get("dob") == body.dob:
                return {"ok": True, "patient": patient, "child": child}
        status = patient.get("maternalStatus") or ("pregnant" if patient.get("weeks") else "")
        if status != "pregnant":
            raise fail(409, "delivered", "প্রসবের তথ্য আগেই দেওয়া হয়েছে। This birth is already recorded.")
        child_id = "c-" + secrets.token_hex(5)
        new_child: dict[str, Any] = {
            "id": child_id,
            "name": baby_name,
            "dob": body.dob,
            "months": months,
            "createdAt": stamp,
            "motherId": pid,
        }
        if body.sex:
            new_child["sex"] = body.sex
        if body.birthWeightKg is not None:
            new_child["birthWeightKg"] = round(body.birthWeightKg, 2)

        children = list(patient.get("children") or [])
        children.append(new_child)
        deliveries = list(patient.get("deliveryHistory") or [])
        deliveries.append(
            {
                "id": "d-" + secrets.token_hex(5),
                "deliveredAt": body.dob,
                "previousLmp": patient.get("lmp"),
                "previousEdd": patient.get("edd"),
                "babyName": baby_name,
            }
        )
        updated = {
            **patient,
            "maternalStatus": "postpartum",
            "weeks": 0,
            "baby": baby_name,
            "babyMonths": months,
            "children": children,
            "activeChildId": child_id,
            "deliveryHistory": deliveries,
            "updatedAt": stamp,
        }
        saved = con.execute(
            "UPDATE records SET updated_at = ?, payload = ?, received_at = ?, version = version + 1, updated_by = ?"
            " WHERE entity = 'patient' AND id = ? AND version = ? RETURNING id",
            (stamp, json.dumps(updated, ensure_ascii=False), stamp, user.session_id, pid, row["version"]),
        ).fetchone()
        if saved is None:
            raise fail(409, "changed", "তথ্য এইমাত্র বদলেছে। আবার চেষ্টা করুন। The record just changed. Please try again.")
        audit(con, "mother.delivery", user=user, target=pid)
    return {"ok": True, "patient": updated, "child": new_child}


@router.get("/api/mother/reset-otp")
def mother_reset_otp(user: User = Depends(require("mother"))):
    """Show the signed-in mother any pending password-reset OTP requested by her health worker."""
    pid = user.patient_id
    if not pid:
        return {"pending": False}
    with connect() as con:
        row = con.execute(
            "SELECT o.*, u.name AS worker_name FROM password_reset_otps o"
            " LEFT JOIN users u ON u.id = o.requested_by"
            " WHERE o.patient_id = ?",
            (pid,),
        ).fetchone()
        if row is None or row["expires_at"] <= iso(now()) or int(row["attempts"]) >= 5:
            return {"pending": False}
        return {
            "pending": True,
            "otp": row["code_preview"],
            "requestedBy": row["worker_name"] or "স্বাস্থ্যকর্মী",
            "phoneMasked": row["phone_masked"],
            "expiresAt": row["expires_at"],
        }


@router.post("/api/mother/reset-otp/deny")
def deny_mother_reset_otp(user: User = Depends(require("mother"))):
    """Let a mother immediately reject an unauthorized password-reset OTP request."""
    pid = user.patient_id
    if not pid:
        return {"cancelled": False}
    with connect() as con:
        deleted = con.execute("DELETE FROM password_reset_otps WHERE patient_id = ?", (pid,)).rowcount
        if deleted:
            audit(con, "password.reset.denied", user=user, target=user.username)
    return {"cancelled": bool(deleted)}


# -------------------------------------------------------------- vouchers


class VoucherCreate(BaseModel):
    patientId: str = Field(min_length=1, max_length=128)
    test: str = Field(min_length=2, max_length=120)
    slug: str = Field(default="LAB", pattern=r"^[A-Z]{2,6}$")


class VoucherStatusUpdate(BaseModel):
    status: Literal["upcoming", "missed", "rescheduled"]
    note: str | None = Field(default=None, max_length=200)


def _voucher_public(row: Any) -> dict[str, Any]:
    """Zero-PII view for partner labs: no name, phone, patient id or diagnosis."""
    return {
        "code": row["code"],
        "test": row["test"],
        "discountPct": row["discount_pct"],
        "status": row["status"],
        "issuedAt": row["issued_at"],
        "expiresAt": row["expires_at"],
        "redeemedAt": row["redeemed_at"],
        "expired": row["expires_at"] < now_iso() and row["status"] != "completed",
        "history": json.loads(row["history"]),
    }


def _voucher_private(row: Any) -> dict[str, Any]:
    return {**_voucher_public(row), "id": row["id"], "patientId": row["patient_id"]}


def _get_voucher(con: _DB, code: str, user: User) -> Any:
    row = con.execute("SELECT * FROM vouchers WHERE code = ?", (code.strip().upper(),)).fetchone()
    # Another worker's voucher looks exactly like one that does not exist.
    if row is None or (user.role == "health_worker" and row["patient_id"] not in assigned_patients(con, user.id)):
        raise fail(404, "not_found", "এই ভাউচার পাওয়া যায়নি। Voucher not found.")
    return row


def _limit_lookups(user: User) -> None:
    # Codes are short enough to read aloud, so guessing through them must be slow.
    if not limiter.allow(f"voucher:{user.id}", 40):
        raise slow_down()


@router.post("/api/vouchers", status_code=201)
def create_voucher(body: VoucherCreate, user: User = Depends(worker_only)):
    with connect() as con:
        if body.patientId not in assigned_patients(con, user.id):
            raise fail(403, "forbidden", "এই পরিবার আপনার তালিকায় নেই। Not one of your families.")
        rid = secrets.token_hex(8)
        for _ in range(20):
            code = f"MN-{body.slug}-{secrets.randbelow(900000) + 100000}"
            if con.execute("SELECT 1 FROM vouchers WHERE code = ?", (code,)).fetchone() is None:
                break
        _save_voucher(con, {"id": rid, "code": code, "test": body.test}, body.patientId)
        audit(con, "voucher.issue", user=user, target=code)
        return _voucher_private(_get_voucher(con, code, user))


@router.get("/api/vouchers/{code}")
def get_voucher(code: str, user: User = Depends(require("lab", "health_worker", "admin"))):
    _limit_lookups(user)
    with connect() as con:
        return _voucher_public(_get_voucher(con, code, user))


@router.post("/api/vouchers/{code}/redeem")
def redeem_voucher(code: str, user: User = Depends(require("lab"))):
    _limit_lookups(user)
    used = "এই ভাউচার আগেই ব্যবহার করা হয়েছে। Already redeemed."
    with connect() as con:
        row = _get_voucher(con, code, user)
        if row["redeemed_at"] or row["status"] == "completed":
            raise fail(409, "already_redeemed", used)
        if row["expires_at"] < now_iso():
            raise fail(410, "expired", "ভাউচারের মেয়াদ শেষ। Voucher expired.")
        at = now_iso()
        note = f"redeemed at {user.facility or user.name}"
        history = json.loads(row["history"]) + [{"status": "completed", "at": at, "note": note}]
        changed = con.execute(
            "UPDATE vouchers SET status = 'completed', redeemed_at = ?, redeemed_by = ?, history = ?, updated_at = ?"
            " WHERE code = ? AND redeemed_at IS NULL",
            (at, user.id, json.dumps(history), at, row["code"]),
        ).rowcount
        if changed != 1:  # another counter redeemed it a moment earlier
            raise fail(409, "already_redeemed", used)
        audit(con, "voucher.redeem", user=user, target=row["code"])
        return _voucher_public(_get_voucher(con, code, user))


@router.patch("/api/vouchers/{code}/status")
def update_voucher_status(code: str, body: VoucherStatusUpdate, user: User = Depends(worker_only)):
    with connect() as con:
        row = _get_voucher(con, code, user)
        if row["redeemed_at"]:
            raise fail(409, "already_redeemed", "ব্যবহৃত ভাউচারের অবস্থা বদলানো যাবে না।")
        _set_voucher_status(con, row, body.status, body.note)
        return _voucher_public(_get_voucher(con, code, user))


@router.get("/api/lab/redemptions")
def lab_redemptions(user: User = Depends(require("lab"))):
    """This lab's own redeemed vouchers, newest first."""
    with connect() as con:
        rows = con.execute(
            "SELECT * FROM vouchers WHERE redeemed_by = ? ORDER BY redeemed_at DESC LIMIT 100", (user.id,)
        ).fetchall()
        total = con.execute("SELECT COUNT(*) AS n FROM vouchers WHERE redeemed_by = ?", (user.id,)).fetchone()["n"]
    return {"total": total, "vouchers": [_voucher_public(r) for r in rows]}


# ------------------------------------------------------------ supervisor


def _load(con: _DB, entity: str) -> list[dict[str, Any]]:
    return [json.loads(r["payload"]) for r in con.execute(
        "SELECT payload FROM records WHERE entity = ? AND deleted_at IS NULL", (entity,))]


def compute_analytics(con: _DB, program: str | None = None) -> dict[str, Any]:
    all_patients = {p["id"]: p for p in _load(con, "patient")}
    all_screenings = _load(con, "screening")
    patients = {k: v for k, v in all_patients.items() if not program or v.get("programType") == program}
    screenings = [s for s in all_screenings if s.get("patientId") in patients]
    vouchers = [
        dict(r)
        for r in con.execute("SELECT * FROM vouchers")
        if not program or r["patient_id"] in patients
    ]

    mothers = {s["patientId"] for s in screenings if s.get("module") in ("anemia", "diabetes")}
    children = {s.get("childId") or f"{s['patientId']}:child" for s in screenings if s.get("module") == "breathing"}
    sev = Counter(s.get("severity") for s in screenings)
    completed = sum(1 for v in vouchers if v["status"] == "completed")
    pending = sum(1 for v in vouchers if v["status"] in ("upcoming", "rescheduled"))
    missed = sum(1 for v in vouchers if v["status"] == "missed")

    by_day: dict[str, Counter] = defaultdict(Counter)
    for s in screenings:
        by_day[str(s.get("createdAt", ""))[:10]][s.get("severity", "green")] += 1
    over_time = [
        {"date": d, "green": c["green"], "yellow": c["yellow"], "red": c["red"], "total": sum(c.values())}
        for d, c in sorted(by_day.items())
        if d
    ]

    programs = []
    for prog in PROGRAMS:
        ids = {k for k, v in all_patients.items() if v.get("programType") == prog}
        ps = [s for s in all_screenings if s.get("patientId") in ids]
        programs.append(
            {
                "program": prog,
                "mothers": len(ids),
                "screenings": len(ps),
                "alerts": sum(1 for s in ps if s.get("severity") in ("red", "yellow")),
                "facilities": sorted({all_patients[i].get("facilityName") or "—" for i in ids}),
            }
        )

    labs = [lab for lab in _load(con, "labReport") if lab.get("patientId") in patients]
    return {
        "generatedAt": now_iso(),
        "program": program,
        "mothersRegistered": len(patients),
        "mothersScreened": len(mothers),
        "childrenScreened": len(children),
        "screeningsTotal": len(screenings),
        "alerts": {"red": sev["red"], "yellow": sev["yellow"], "green": sev["green"]},
        "referrals": {
            "issued": len(vouchers),
            "completed": completed,
            "pending": pending,
            "missed": missed,
            "completionRate": round(completed / len(vouchers) * 100, 1) if vouchers else 0.0,
        },
        "screeningsOverTime": over_time,
        "programs": programs,
        "demoRecords": sum(1 for s in screenings if s.get("demo")),
        "calibration": calibration(screenings, labs),
        "research": {
            "consentedLabRecords": sum(1 for lab in labs if lab.get("researchConsent") and lab.get("verified")),
            "pairedWithAi": sum(m["n"] for m in calibration(
                screenings, [lab for lab in labs if lab.get("researchConsent")]
            ).values()),
        },
        "labLedger": lab_ledger(vouchers),
        "supply": supply_forecast(screenings, patients),
    }


LAB_FEE_BDT = 60  # flat SaaS fee per redeemed voucher; never a percentage, never paid to a health worker


def _when(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def calibration(screenings: list[dict[str, Any]], labs: list[dict[str, Any]]) -> dict[str, Any]:
    """|AI − Lab| for the same quantity only: Hb g/dL vs lab Hb, breathing BPM vs counted RR.

    Each lab value is paired with its linked screening, else the same patient's screening of
    that module closest in time. Sample (demo) pairs are counted in `samplePairs` so the page
    can label them. `recent` covers the last 30 days.
    """
    by_id = {s["id"]: s for s in screenings}
    pairs: dict[str, list[tuple[float, float, float | None]]] = {"hb": [], "rr": []}
    samples: Counter = Counter()
    for lab in labs:
        for key, module, ai_key, lab_key in (("hb", "anemia", "hb", "hb"), ("rr", "breathing", "rr", "respiratoryRate")):
            lab_value = _number(lab.get(lab_key))
            if lab_value is None:
                continue
            linked = by_id.get(lab.get("linkedScreeningId") or "")
            if not linked or linked.get("module") != module:
                target = _when(lab.get("testedAt") or lab.get("createdAt"))
                same = [s for s in by_id.values() if s.get("patientId") == lab.get("patientId") and s.get("module") == module]
                # Never compare one child's lab result with a brother's or sister's scan.
                child = lab.get("childId")
                same = [s for s in same if not (child and s.get("childId") and s["childId"] != child)]
                same = [s for s in same if _number((s.get("metrics") or {}).get(ai_key)) is not None]
                if not same:
                    continue
                linked = min(same, key=lambda s: abs((_when(s.get("createdAt")) or 0) - (target or 0)))
            ai_value = _number((linked.get("metrics") or {}).get(ai_key))
            if ai_value is not None:
                pairs[key].append((ai_value, lab_value, _when(linked.get("createdAt"))))
                samples[key] += bool(linked.get("demo"))
    cutoff = (now() - timedelta(days=30)).timestamp()
    tolerance = {"hb": 1.0, "rr": 5.0}

    def summary(key: str, rows: list[tuple[float, float, float | None]]) -> dict[str, Any]:
        def mae(items):
            return round(sum(abs(a - b) for a, b, _ in items) / len(items), 2) if items else None

        recent = [r for r in rows if r[2] is not None and r[2] >= cutoff]
        return {
            "n": len(rows),
            "mae": mae(rows),
            "bias": round(sum(a - b for a, b, _ in rows) / len(rows), 2) if rows else None,
            "withinTolerancePct": round(sum(abs(a - b) <= tolerance[key] for a, b, _ in rows) / len(rows) * 100, 1)
            if rows else None,
            "tolerance": tolerance[key],
            "recentN": len(recent),
            "recentMae": mae(recent),
            "samplePairs": samples[key],
        }

    return {key: summary(key, rows) for key, rows in pairs.items()}


def lab_ledger(vouchers: list[dict[str, Any]]) -> dict[str, Any]:
    redeemed = [v for v in vouchers if v.get("redeemed_at")]
    by_month: Counter = Counter(str(v["redeemed_at"])[:7] for v in redeemed)
    return {
        "feeBdt": LAB_FEE_BDT,
        "redeemed": len(redeemed),
        "dueBdt": len(redeemed) * LAB_FEE_BDT,
        "byMonth": [{"month": m, "redeemed": n, "dueBdt": n * LAB_FEE_BDT} for m, n in sorted(by_month.items())],
    }


def supply_forecast(screenings: list[dict[str, Any]], patients: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Demand planning for clinician-confirmed care over the last 30 days, with a 20% buffer.

    Counts referrals the screens produced; it never orders or prescribes anything.
    Sample (demo) screenings are included and counted in `sampleRecords`.
    """
    cutoff = (now() - timedelta(days=30)).timestamp()
    recent = [s for s in screenings if (_when(s.get("createdAt")) or 0) >= cutoff]
    flagged = {s["patientId"] for s in recent if s.get("module") == "anemia" and s.get("severity") != "green"}
    hbe = {s["patientId"] for s in recent if (s.get("metrics") or {}).get("ida_thal_flag") is True}
    gdm = {s["patientId"] for s in recent if s.get("module") == "diabetes" and s.get("severity") != "green"}
    breathing = sum(1 for s in recent if s.get("module") == "breathing" and s.get("severity") != "green")
    pregnant = sum(1 for p in patients.values() if (p.get("weeks") or 0) > 0 and p.get("maternalStatus") != "postpartum")

    def buffered(n: int) -> int:
        return -(-n * 12 // 10)  # ceil(n × 1.2)

    return {
        "windowDays": 30,
        "sampleRecords": sum(1 for s in recent if s.get("demo")),
        "items": [
            {"id": "cbc", "need": len(flagged), "plan": buffered(len(flagged))},
            {"id": "hplc", "need": len(hbe), "plan": buffered(len(hbe))},
            {"id": "ogtt", "need": len(gdm | hbe), "plan": buffered(len(gdm | hbe))},
            {"id": "ifa", "need": pregnant, "plan": buffered(pregnant)},
            {"id": "child_review", "need": breathing, "plan": buffered(breathing)},
        ],
    }


@router.get("/api/supervisor/analytics")
def supervisor_analytics(
    program: Literal["brac_chw", "rmg_factory", "dghs_clinic"] | None = None,
    _: User = Depends(require("admin")),
):
    with connect() as con:
        return compute_analytics(con, program)


CSV_COLUMNS = [
    "record_ref",
    "patient_ref",
    "program_type",
    "facility",
    "module",
    "severity",
    "screened_date",
    "demo",
    "referral_status",
]
DHIS2_COLUMNS = [
    "dataelement",
    "period",
    "orgunit",
    "categoryoptioncombo",
    "attributeoptioncombo",
    "value",
    "storedby",
    "lastupdated",
    "comment",
    "followup",
]


def export_rows(con: _DB) -> list[dict[str, Any]]:
    """Pseudonymous line list: no name, phone, contact, value or free-text summary."""
    patients = {p["id"]: p for p in _load(con, "patient")}
    referral = {}
    for r in con.execute("SELECT patient_id, status FROM vouchers ORDER BY updated_at"):
        referral[r["patient_id"]] = r["status"]
    secret = hash_secret(con)
    rows = []
    for s in sorted(_load(con, "screening"), key=lambda s: s.get("createdAt", "")):
        p = patients.get(s.get("patientId"), {})
        rows.append(
            {
                "record_ref": pseudonym(secret, f"s:{s['id']}", "S-"),
                "patient_ref": pseudonym(secret, s.get("patientId")),
                "program_type": p.get("programType", ""),
                "facility": p.get("facilityName", ""),
                "module": s.get("module", ""),
                "severity": s.get("severity", ""),
                "screened_date": str(s.get("createdAt", ""))[:10],
                "demo": "true" if s.get("demo") else "false",
                "referral_status": referral.get(s.get("patientId"), ""),
            }
        )
    return rows


def dhis2_rows(con: _DB) -> list[dict[str, Any]]:
    """Aggregate DHIS2 dataValueSet rows per month × program org unit."""
    patients = {p["id"]: p for p in _load(con, "patient")}
    agg: dict[tuple[str, str, str], set | int] = defaultdict(int)
    mothers: dict[tuple[str, str], set] = defaultdict(set)
    kids: dict[tuple[str, str], set] = defaultdict(set)
    for s in _load(con, "screening"):
        p = patients.get(s.get("patientId"), {})
        period = str(s.get("createdAt", ""))[:7].replace("-", "")
        org = (p.get("programType") or "UNASSIGNED").upper()
        if not period:
            continue
        if s.get("module") == "breathing":
            kids[(period, org)].add(s.get("childId") or s["patientId"])
        else:
            mothers[(period, org)].add(s["patientId"])
        if s.get("severity") in ("red", "yellow"):
            agg[(f"MN_ALERT_{s['severity'].upper()}", period, org)] += 1
    for r in con.execute("SELECT patient_id, status, issued_at FROM vouchers"):
        p = patients.get(r["patient_id"], {})
        period = r["issued_at"][:7].replace("-", "")
        org = (p.get("programType") or "UNASSIGNED").upper()
        agg[("MN_REFERRAL_ISSUED", period, org)] += 1
        if r["status"] == "completed":
            agg[("MN_REFERRAL_COMPLETED", period, org)] += 1
    for (period, org), ids in mothers.items():
        agg[("MN_MOTHERS_SCREENED", period, org)] = len(ids)
    for (period, org), ids in kids.items():
        agg[("MN_CHILDREN_SCREENED", period, org)] = len(ids)
    stamp = now_iso()
    return [
        {
            "dataelement": de,
            "period": period,
            "orgunit": org,
            "categoryoptioncombo": "HllvX50cXC0",  # DHIS2 default category option combo
            "attributeoptioncombo": "HllvX50cXC0",
            "value": value,
            "storedby": "matrinova",
            "lastupdated": stamp,
            "comment": "",
            "followup": "false",
        }
        for (de, period, org), value in sorted(agg.items())
    ]


@router.get("/api/supervisor/export")
def supervisor_export(
    format: Literal["csv", "dhis2"] = Query(default="csv"),
    user: User = Depends(require("admin")),
):
    with connect() as con:
        audit(con, "export", user=user, detail=format)
        rows, cols = (export_rows(con), CSV_COLUMNS) if format == "csv" else (dhis2_rows(con), DHIS2_COLUMNS)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    name = "matrinova-screenings.csv" if format == "csv" else "matrinova-dhis2-datavalues.csv"
    return Response(
        buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
