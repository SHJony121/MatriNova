"""MatriNova care-continuity platform: offline sync, partner-lab vouchers, supervisor analytics.

Mounted on the engines service (port 8001) by `engines/api.py`. Persistence is a
single SQLite file (`backend/data/matrinova_platform.db`, gitignored), override
with ``MATRINOVA_PLATFORM_DB``. No AI engine is touched here.

Privacy rules:
* Public voucher lookup and redemption never return patient name, phone or diagnosis.
* Supervisor exports are aggregate / pseudonymous only (no names, phones, free text).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import secrets
import sqlite3
import threading
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Literal

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "backend" / "data" / "matrinova_platform.db"
VoucherStatus = Literal["upcoming", "completed", "missed", "rescheduled"]
PROGRAMS = ("brac_chw", "rmg_factory", "dghs_clinic")
ENTITIES = {
    "patients": "patient",
    "screenings": "screening",
    "labRecords": "labReport",
    "vouchers": "voucher",
    "pregnancies": "pregnancy",
}

router = APIRouter()
_lock = threading.Lock()


def db_path() -> Path:
    return Path(os.getenv("MATRINOVA_PLATFORM_DB") or DEFAULT_DB)


def supervisor_pin() -> str:
    # Prototype gate only; set MATRINOVA_SUPERVISOR_PIN in any real deployment.
    return os.getenv("MATRINOVA_SUPERVISOR_PIN", "1234")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
  entity TEXT NOT NULL,
  id TEXT NOT NULL,
  patient_id TEXT,
  updated_at TEXT NOT NULL,
  payload TEXT NOT NULL,
  received_at TEXT NOT NULL,
  PRIMARY KEY (entity, id)
);
CREATE TABLE IF NOT EXISTS vouchers (
  code TEXT PRIMARY KEY,
  id TEXT UNIQUE NOT NULL,
  patient_id TEXT,
  test TEXT NOT NULL,
  discount_pct REAL NOT NULL DEFAULT 10,
  status TEXT NOT NULL DEFAULT 'upcoming',
  issued_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  redeemed_at TEXT,
  redeemed_by TEXT,
  history TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT NOT NULL
);
"""


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        con = sqlite3.connect(path)
        con.row_factory = sqlite3.Row
        try:
            con.executescript(SCHEMA)
            yield con
            con.commit()
        finally:
            con.close()


def require_pin(pin: str | None) -> None:
    if not pin or not secrets.compare_digest(pin, supervisor_pin()):
        raise HTTPException(401, {"code": "pin", "message": "সুপারভাইজার PIN সঠিক নয়।"})


# ------------------------------------------------------------------ sync


class SyncBatch(BaseModel):
    patients: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    screenings: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)
    labRecords: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)
    vouchers: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    pregnancies: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)


def _patient_ref(entity: str, rec: dict[str, Any]) -> str | None:
    if entity == "patient":
        return str(rec["id"])
    if entity == "pregnancy":
        return rec.get("motherId")
    return rec.get("patientId")


def _upsert_voucher_from_sync(con: sqlite3.Connection, rec: dict[str, Any]) -> None:
    """Insert, or update descriptive fields. Lab-side redemption is never reverted by a device."""
    code = str(rec.get("code") or "").strip()
    if not code:
        raise ValueError("voucher code missing")
    row = con.execute("SELECT * FROM vouchers WHERE code = ?", (code,)).fetchone()
    history = rec.get("history") or [{"status": rec.get("status", "upcoming"), "at": now_iso()}]
    if row is None:
        con.execute(
            "INSERT INTO vouchers (code, id, patient_id, test, discount_pct, status, issued_at,"
            " expires_at, redeemed_at, history, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                code,
                str(rec["id"]),
                rec.get("patientId"),
                str(rec.get("test") or "Lab test"),
                float(rec.get("discountPct", 10)),
                rec.get("status", "upcoming"),
                rec.get("issuedAt") or now_iso(),
                rec.get("expiresAt") or (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
                rec.get("redeemedAt"),
                json.dumps(history),
                rec.get("updatedAt") or now_iso(),
            ),
        )
        return
    if row["status"] == "completed" or row["redeemed_at"]:
        return  # server-side redemption wins
    if (rec.get("updatedAt") or "") >= row["updated_at"]:
        con.execute(
            "UPDATE vouchers SET status = ?, history = ?, updated_at = ?, test = ? WHERE code = ?",
            (rec.get("status", row["status"]), json.dumps(history), rec.get("updatedAt"), rec.get("test") or row["test"], code),
        )


@router.post("/api/sync")
def sync(batch: SyncBatch):
    """Idempotent upsert by (entity, id). Last-writer-wins on `updatedAt`; older copies are acknowledged but ignored."""
    synced: list[str] = []
    failed: list[str] = []
    conflicts: list[str] = []
    received = now_iso()
    voucher_states: list[dict[str, Any]] = []
    with connect() as con:
        for key, entity in ENTITIES.items():
            for rec in getattr(batch, key):
                rid = str(rec.get("id") or "")
                qid = f"{entity}:{rid}"
                try:
                    if not rid or len(rid) > 128:
                        raise ValueError("invalid id")
                    updated = str(rec.get("updatedAt") or rec.get("createdAt") or received)
                    # Never persist in-memory-only fields even if a client sends them.
                    clean = {k: v for k, v in rec.items() if k not in ("debug_overlay", "waveform")}
                    row = con.execute(
                        "SELECT updated_at FROM records WHERE entity = ? AND id = ?", (entity, rid)
                    ).fetchone()
                    if row is not None and row["updated_at"] > updated:
                        conflicts.append(qid)
                    else:
                        con.execute(
                            "INSERT INTO records (entity, id, patient_id, updated_at, payload, received_at)"
                            " VALUES (?,?,?,?,?,?) ON CONFLICT(entity, id) DO UPDATE SET"
                            " patient_id = excluded.patient_id, updated_at = excluded.updated_at,"
                            " payload = excluded.payload, received_at = excluded.received_at",
                            (entity, rid, _patient_ref(entity, rec), updated, json.dumps(clean, ensure_ascii=False), received),
                        )
                    if entity == "voucher":
                        _upsert_voucher_from_sync(con, clean)
                        v = con.execute("SELECT * FROM vouchers WHERE id = ?", (rid,)).fetchone()
                        if v is not None:
                            voucher_states.append(_voucher_private(v))
                    synced.append(qid)
                except (ValueError, KeyError, TypeError, sqlite3.Error):
                    failed.append(qid or f"{entity}:?")
    return {
        "syncedIds": synced,
        "failedIds": failed,
        "conflictIds": conflicts,
        "serverTime": now_iso(),
        "vouchers": voucher_states,
    }


# -------------------------------------------------------------- vouchers


class VoucherCreate(BaseModel):
    code: str | None = Field(default=None, pattern=r"^MN-[A-Z]{2,6}-\d{4,6}$")
    id: str | None = Field(default=None, max_length=128)
    patientId: str | None = Field(default=None, max_length=128)
    test: str = Field(min_length=2, max_length=120)
    slug: str = Field(default="LAB", pattern=r"^[A-Z]{2,6}$")
    discountPct: float = Field(default=10, ge=0, le=100)
    validDays: int = Field(default=30, ge=1, le=365)


class VoucherStatusUpdate(BaseModel):
    status: VoucherStatus
    note: str | None = Field(default=None, max_length=200)


class Redeem(BaseModel):
    labName: str | None = Field(default=None, max_length=120)


def _voucher_public(row: sqlite3.Row) -> dict[str, Any]:
    """Zero-PII view for partner labs: no name, phone, patient id or diagnosis."""
    expired = row["expires_at"] < now_iso() and row["status"] != "completed"
    return {
        "code": row["code"],
        "test": row["test"],
        "discountPct": row["discount_pct"],
        "status": row["status"],
        "issuedAt": row["issued_at"],
        "expiresAt": row["expires_at"],
        "redeemedAt": row["redeemed_at"],
        "expired": expired,
        "history": json.loads(row["history"]),
    }


def _voucher_private(row: sqlite3.Row) -> dict[str, Any]:
    return {**_voucher_public(row), "id": row["id"]}


def _get_voucher(con: sqlite3.Connection, code: str) -> sqlite3.Row:
    row = con.execute("SELECT * FROM vouchers WHERE code = ?", (code.upper(),)).fetchone()
    if row is None:
        raise HTTPException(404, {"code": "not_found", "message": "এই ভাউচার পাওয়া যায়নি।"})
    return row


@router.post("/api/vouchers", status_code=201)
def create_voucher(body: VoucherCreate):
    issued = datetime.now(timezone.utc)
    with connect() as con:
        code = body.code
        for _ in range(20):
            if code and con.execute("SELECT 1 FROM vouchers WHERE code = ?", (code,)).fetchone() is None:
                break
            if body.code:
                raise HTTPException(409, {"code": "exists", "message": "ভাউচার কোড আগে থেকেই আছে।"})
            code = f"MN-{body.slug}-{secrets.randbelow(9000) + 1000}"
        else:
            raise HTTPException(503, {"code": "codes", "message": "Could not allocate a code."})
        history = [{"status": "upcoming", "at": now_iso(), "note": "issued"}]
        con.execute(
            "INSERT INTO vouchers (code, id, patient_id, test, discount_pct, status, issued_at,"
            " expires_at, history, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                code,
                body.id or secrets.token_hex(8),
                body.patientId,
                body.test,
                body.discountPct,
                "upcoming",
                issued.isoformat(),
                (issued + timedelta(days=body.validDays)).isoformat(),
                json.dumps(history),
                now_iso(),
            ),
        )
        return _voucher_private(_get_voucher(con, code))


@router.get("/api/vouchers/{code}")
def get_voucher(code: str):
    with connect() as con:
        return _voucher_public(_get_voucher(con, code))


@router.post("/api/vouchers/{code}/redeem")
def redeem_voucher(code: str, body: Redeem | None = None):
    with connect() as con:
        row = _get_voucher(con, code)
        if row["redeemed_at"] or row["status"] == "completed":
            raise HTTPException(
                409,
                {"code": "already_redeemed", "message": "এই ভাউচার আগেই ব্যবহার করা হয়েছে।", "redeemedAt": row["redeemed_at"]},
            )
        if row["expires_at"] < now_iso():
            raise HTTPException(410, {"code": "expired", "message": "ভাউচারের মেয়াদ শেষ।"})
        at = now_iso()
        history = json.loads(row["history"]) + [{"status": "completed", "at": at, "note": "redeemed at partner lab"}]
        cur = con.execute(
            "UPDATE vouchers SET status = 'completed', redeemed_at = ?, redeemed_by = ?, history = ?, updated_at = ?"
            " WHERE code = ? AND redeemed_at IS NULL",
            (at, (body.labName if body else None), json.dumps(history), at, row["code"]),
        )
        if cur.rowcount != 1:  # lost a race with another redemption
            raise HTTPException(409, {"code": "already_redeemed", "message": "এই ভাউচার আগেই ব্যবহার করা হয়েছে।"})
        return _voucher_public(_get_voucher(con, code))


@router.patch("/api/vouchers/{code}/status")
def update_voucher_status(code: str, body: VoucherStatusUpdate):
    with connect() as con:
        row = _get_voucher(con, code)
        if row["redeemed_at"] and body.status != "completed":
            raise HTTPException(409, {"code": "already_redeemed", "message": "ব্যবহৃত ভাউচারের অবস্থা বদলানো যাবে না।"})
        at = now_iso()
        history = json.loads(row["history"]) + [{"status": body.status, "at": at, "note": body.note}]
        con.execute(
            "UPDATE vouchers SET status = ?, history = ?, updated_at = ? WHERE code = ?",
            (body.status, json.dumps(history), at, row["code"]),
        )
        return _voucher_public(_get_voucher(con, code))


# ------------------------------------------------------------ supervisor


def _load(con: sqlite3.Connection, entity: str) -> list[dict[str, Any]]:
    return [json.loads(r["payload"]) for r in con.execute("SELECT payload FROM records WHERE entity = ?", (entity,))]


def pseudonym(patient_id: str | None) -> str:
    return "P-" + hashlib.sha256(f"matrinova:{patient_id}".encode()).hexdigest()[:10] if patient_id else ""


def compute_analytics(con: sqlite3.Connection, program: str | None = None) -> dict[str, Any]:
    patients = {p["id"]: p for p in _load(con, "patient")}
    if program:
        patients = {k: v for k, v in patients.items() if v.get("programType") == program}
    screenings = [s for s in _load(con, "screening") if s.get("patientId") in patients]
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
    all_patients = {p["id"]: p for p in _load(con, "patient")}
    all_screenings = _load(con, "screening")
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
    }


@router.get("/api/supervisor/analytics")
def supervisor_analytics(
    program: Literal["brac_chw", "rmg_factory", "dghs_clinic"] | None = None,
    x_supervisor_pin: str | None = Header(default=None),
):
    require_pin(x_supervisor_pin)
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


def export_rows(con: sqlite3.Connection) -> list[dict[str, Any]]:
    """Pseudonymous line list: no name, phone, contact, value or free-text summary."""
    patients = {p["id"]: p for p in _load(con, "patient")}
    referral = {}
    for r in con.execute("SELECT patient_id, status FROM vouchers ORDER BY updated_at"):
        referral[r["patient_id"]] = r["status"]
    rows = []
    for s in sorted(_load(con, "screening"), key=lambda s: s.get("createdAt", "")):
        p = patients.get(s.get("patientId"), {})
        rows.append(
            {
                "record_ref": hashlib.sha256(f"s:{s['id']}".encode()).hexdigest()[:12],
                "patient_ref": pseudonym(s.get("patientId")),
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


def dhis2_rows(con: sqlite3.Connection) -> list[dict[str, Any]]:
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
    x_supervisor_pin: str | None = Header(default=None),
):
    require_pin(x_supervisor_pin)
    with connect() as con:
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


# ---------------------------------------------------------------- labs


@router.post("/api/labs")
def upsert_lab(record: dict[str, Any]):
    """Upsert one verified manual lab record (same idempotent path as /api/sync)."""
    return sync(SyncBatch(labRecords=[record]))
