"""First-run setup: the first administrator, optional sample families, and housekeeping.

No account has a built-in password. Without MATRINOVA_ADMIN_PASSWORD nobody can sign in to an
empty database, which is the safe failure.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from engines.auth import audit, create_user, iso, now
from engines.db import _DB, _load_dotenv_once, connect
from engines.platform_api import ENTITIES, assign

log = logging.getLogger("matrinova.startup")
DEMO_FILE = Path(__file__).with_name("demo_data.json")
_lock = threading.Lock()
_done = False

# (username, name, role, program, facility, families). These are fictional people.
DEMO_STAFF = (
    ("nasima", "নাসিমা খাতুন", "health_worker", "brac_chw", "BRAC CHW · Savar", ("fatema-ayesha", "nasrin-demo")),
    ("kamal", "কামাল হোসেন", "health_worker", "dghs_clinic", "কমিউনিটি ক্লিনিক · ধামরাই", ("rabeya-tanvir",)),
    ("rokeya", "রোকেয়া সুলতানা", "health_worker", "rmg_factory", "RMG Factory Health Corner · Gazipur",
     ("sumaiya-rmg", "moriom-demo")),
    ("savarlab", "সাভার ডায়াগনস্টিক (নমুনা)", "lab", None, "Savar Diagnostic Centre", ()),
)
DEMO_MOTHERS = (("fatema", "fatema-ayesha"), ("rabeya", "rabeya-tanvir"), ("sumaiya", "sumaiya-rmg"))
DEMO_PHONES = {
    "nasima": "01711000101",
    "kamal": "01711000102",
    "rokeya": "01711000103",
    "savarlab": "01711000104",
    "fatema": "01711000201",
    "rabeya": "01711000202",
    "sumaiya": "01711000203",
}


def _shift(value: Any, reference: datetime, at: datetime) -> Any:
    """Move every date in the sample file so the families look current today."""
    if isinstance(value, dict):
        return {k: _shift(v, reference, at) for k, v in value.items()}
    if isinstance(value, list):
        return [_shift(v, reference, at) for v in value]
    if isinstance(value, str):
        days = at.date() - reference.date()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return (date.fromisoformat(value) + days).isoformat()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T[\d:.]+Z", value):
            return iso(datetime.fromisoformat(value.replace("Z", "+00:00")) + (at - reference))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
            return (date.fromisoformat(value[:10]) + days).isoformat() + value[10:]
    return value


def _add_demo(con: _DB, password: str) -> None:
    data = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
    at = now()
    reference = datetime.fromisoformat(data.pop("reference").replace("Z", "+00:00"))
    data = _shift(data, reference, at)
    names = {p["id"]: p["mother"] for p in data["patients"]}
    for key, entity in ENTITIES.items():
        for rec in data.get(key, []):
            pid = rec["id"] if entity == "patient" else rec.get("patientId") or rec.get("motherId")
            con.execute(
                "INSERT INTO records (entity, id, patient_id, updated_at, payload, received_at, updated_by)"
                " VALUES (?,?,?,?,?,?,'sample') ON CONFLICT(entity, id) DO NOTHING",
                (entity, rec["id"], pid, iso(at), json.dumps(rec, ensure_ascii=False), iso(at)),
            )
            if entity == "voucher":
                con.execute(
                    "INSERT INTO vouchers (code, id, patient_id, test, discount_pct, status, issued_at,"
                    " expires_at, history, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                    (rec["code"], rec["id"], pid, rec["test"], rec["discountPct"], rec["status"],
                     rec["issuedAt"], rec["expiresAt"], json.dumps(rec["history"]), iso(at)),
                )
    for username, name, role, program, facility, families in DEMO_STAFF:
        uid = create_user(
            con, username, password, name, role,
            phone=DEMO_PHONES.get(username), program=program, facility=facility, created_by="sample",
        )
        for patient_id in families:
            assign(con, patient_id, uid)
    for username, patient_id in DEMO_MOTHERS:
        create_user(
            con, username, password, names[patient_id], "mother",
            phone=DEMO_PHONES.get(username), patient_id=patient_id, created_by="sample",
        )
    audit(con, "sample.load", detail=f"{len(data['patients'])} sample families")


def prepare() -> None:
    """Create tables, then the first accounts if there are none. Safe to call repeatedly."""
    global _done
    with _lock:
        if _done:
            return
        _load_dotenv_once()
        admin_password = os.getenv("MATRINOVA_ADMIN_PASSWORD", "")
        demo_password = os.getenv("MATRINOVA_DEMO_PASSWORD", "")
        with connect() as con:
            if con.dialect == "postgresql":
                con.execute("SELECT pg_advisory_xact_lock(724002)")
            users = con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
            if not users and len(admin_password) >= 10:
                username = os.getenv("MATRINOVA_ADMIN_USER", "admin")
                create_user(con, username, admin_password, "MatriNova Admin", "admin")
                audit(con, "user.create", target=username.lower(), detail="first administrator")
                if len(demo_password) >= 8:
                    _add_demo(con, demo_password)
            elif not users:
                log.warning("No accounts exist. Set MATRINOVA_ADMIN_PASSWORD (10+ characters) and restart.")
            for sample_user, sample_phone in DEMO_PHONES.items():
                con.execute(
                    "UPDATE users SET phone = ? WHERE username = ? AND created_by = 'sample'"
                    " AND (phone IS NULL OR phone = '')",
                    (sample_phone, sample_user),
                )
            old = iso(now() - timedelta(days=180))
            con.execute("DELETE FROM sessions WHERE created_at < ?", (old,))
            con.execute("DELETE FROM audit_log WHERE at < ?", (old,))
        _done = True


def is_ready() -> bool:
    return _done
