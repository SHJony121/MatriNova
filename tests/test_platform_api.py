"""Contract tests for the care-continuity platform router (`engines/platform_api.py`)."""

from __future__ import annotations

import csv
import io
import pathlib
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines import platform_api  # noqa: E402

PIN = {"X-Supervisor-Pin": "1234"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MATRINOVA_PLATFORM_DB", str(tmp_path / "platform.db"))
    monkeypatch.delenv("MATRINOVA_SUPERVISOR_PIN", raising=False)
    app = FastAPI()
    app.include_router(platform_api.router)
    with TestClient(app) as c:
        yield c


def batch():
    return {
        "patients": [
            {"id": "p1", "mother": "মোছাঃ ফাতেমা বেগম", "contact": "01700000001", "programType": "brac_chw",
             "facilityName": "Savar", "updatedAt": "2026-12-01T00:00:00Z"},
            {"id": "p2", "mother": "সুমাইয়া", "contact": "01700000003", "programType": "rmg_factory",
             "updatedAt": "2026-12-01T00:00:00Z"},
        ],
        "screenings": [
            {"id": "s1", "patientId": "p1", "module": "anemia", "severity": "yellow", "value": "9.8 g/dL",
             "summary": "রক্তস্বল্পতা", "createdAt": "2026-12-10T08:00:00Z", "waveform": "data:image/png;base64,xx"},
            {"id": "s2", "patientId": "p1", "module": "diabetes", "severity": "red", "createdAt": "2026-12-11T08:00:00Z"},
            {"id": "s3", "patientId": "p2", "module": "breathing", "childId": "c1", "severity": "green",
             "createdAt": "2026-12-11T09:00:00Z"},
        ],
        "labRecords": [{"id": "l1", "patientId": "p1", "hb": 9.6, "testedAt": "2026-12-12"}],
        "vouchers": [
            {"id": "v1", "code": "MN-OGTT-4821", "patientId": "p1", "test": "75g OGTT", "discountPct": 10,
             "status": "upcoming", "issuedAt": "2026-12-11T08:00:00Z", "expiresAt": "2099-01-01T00:00:00Z",
             "updatedAt": "2026-12-11T08:00:00Z"}
        ],
        "pregnancies": [{"id": "g1", "motherId": "p1", "status": "active", "updatedAt": "2026-12-01T00:00:00Z"}],
    }


def test_sync_is_idempotent_and_acknowledges_each_record(client):
    first = client.post("/api/sync", json=batch()).json()
    assert sorted(first["syncedIds"]) == sorted(
        ["patient:p1", "patient:p2", "screening:s1", "screening:s2", "screening:s3",
         "labReport:l1", "voucher:v1", "pregnancy:g1"]
    )
    assert first["failedIds"] == [] and first["serverTime"]
    second = client.post("/api/sync", json=batch()).json()
    assert sorted(second["syncedIds"]) == sorted(first["syncedIds"])
    with platform_api.connect() as con:
        assert con.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 8
        assert con.execute("SELECT COUNT(*) FROM vouchers").fetchone()[0] == 1
        payload = con.execute("SELECT payload FROM records WHERE id = 's1'").fetchone()[0]
        assert "waveform" not in payload


def test_sync_reports_invalid_records_and_keeps_newer_server_copy(client):
    client.post("/api/sync", json=batch())
    stale = {"patients": [{"id": "p1", "mother": "old", "updatedAt": "2020-01-01T00:00:00Z"}, {"mother": "no id"}]}
    res = client.post("/api/sync", json=stale).json()
    assert "patient:p1" in res["syncedIds"] and "patient:p1" in res["conflictIds"]
    assert res["failedIds"] == ["patient:"]
    with platform_api.connect() as con:
        assert "ফাতেমা" in con.execute("SELECT payload FROM records WHERE id = 'p1'").fetchone()[0]


def test_voucher_lookup_has_no_pii_and_redeem_blocks_duplicates(client):
    client.post("/api/sync", json=batch())
    info = client.get("/api/vouchers/MN-OGTT-4821")
    assert info.status_code == 200
    text = info.text
    for secret in ("ফাতেমা", "01700000001", "p1", "9.8", "patientId"):
        assert secret not in text
    assert info.json()["discountPct"] == 10 and info.json()["status"] == "upcoming"

    ok = client.post("/api/vouchers/MN-OGTT-4821/redeem", json={"labName": "Popular Diagnostic"})
    assert ok.status_code == 200 and ok.json()["status"] == "completed"
    dup = client.post("/api/vouchers/MN-OGTT-4821/redeem", json={})
    assert dup.status_code == 409
    assert dup.json()["detail"]["code"] == "already_redeemed"
    # A device re-syncing its stale "upcoming" copy must not undo the redemption.
    client.post("/api/sync", json=batch())
    assert client.get("/api/vouchers/MN-OGTT-4821").json()["status"] == "completed"
    assert client.get("/api/vouchers/MN-NOPE-0000").status_code == 404


def test_voucher_create_and_status_history(client):
    created = client.post("/api/vouchers", json={"test": "CBC + Hb-HPLC", "slug": "CBC", "patientId": "p9"})
    assert created.status_code == 201
    code = created.json()["code"]
    assert code.startswith("MN-CBC-")
    upd = client.patch(f"/api/vouchers/{code}/status", json={"status": "rescheduled", "note": "lab closed"})
    assert upd.status_code == 200
    assert [h["status"] for h in upd.json()["history"]] == ["upcoming", "rescheduled"]
    assert client.patch(f"/api/vouchers/{code}/status", json={"status": "bogus"}).status_code == 422


def test_supervisor_analytics_requires_pin_and_aggregates(client):
    client.post("/api/sync", json=batch())
    client.post("/api/vouchers/MN-OGTT-4821/redeem", json={})
    assert client.get("/api/supervisor/analytics").status_code == 401
    assert client.get("/api/supervisor/analytics", headers={"X-Supervisor-Pin": "0000"}).status_code == 401
    a = client.get("/api/supervisor/analytics", headers=PIN).json()
    assert a["mothersScreened"] == 1 and a["childrenScreened"] == 1
    assert a["alerts"] == {"red": 1, "yellow": 1, "green": 1}
    assert a["referrals"]["completed"] == 1 and a["referrals"]["completionRate"] == 100.0
    assert [d["date"] for d in a["screeningsOverTime"]] == ["2026-12-10", "2026-12-11"]
    progs = {p["program"]: p for p in a["programs"]}
    assert progs["brac_chw"]["alerts"] == 2 and progs["rmg_factory"]["screenings"] == 1
    only = client.get("/api/supervisor/analytics?program=rmg_factory", headers=PIN).json()
    assert only["screeningsTotal"] == 1 and only["referrals"]["issued"] == 0


def test_csv_and_dhis2_exports_strip_pii(client):
    client.post("/api/sync", json=batch())
    assert client.get("/api/supervisor/export?format=csv").status_code == 401
    res = client.get("/api/supervisor/export?format=csv", headers=PIN)
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(res.text)))
    assert list(rows[0].keys()) == platform_api.CSV_COLUMNS
    assert len(rows) == 3
    for secret in ("ফাতেমা", "সুমাইয়া", "01700000001", "9.8 g/dL", "p1", "p2"):
        assert secret not in res.text
    assert rows[0]["patient_ref"].startswith("P-")

    d = client.get("/api/supervisor/export?format=dhis2", headers=PIN)
    drows = list(csv.DictReader(io.StringIO(d.text)))
    assert list(drows[0].keys()) == platform_api.DHIS2_COLUMNS
    values = {(r["dataelement"], r["orgunit"]): r["value"] for r in drows}
    assert values[("MN_MOTHERS_SCREENED", "BRAC_CHW")] == "1"
    assert values[("MN_ALERT_RED", "BRAC_CHW")] == "1"
    assert values[("MN_CHILDREN_SCREENED", "RMG_FACTORY")] == "1"
    assert all(r["period"] == "202612" for r in drows)
    assert "ফাতেমা" not in d.text


def test_labs_endpoint_and_router_mounted_on_engine_app(client):
    res = client.post("/api/labs", json={"id": "l9", "patientId": "p1", "hb": 10.2}).json()
    assert res["syncedIds"] == ["labReport:l9"]
    from engines import api

    # Newer FastAPI keeps included routers as `_IncludedRouter` entries in `app.routes`,
    # so check the generated OpenAPI paths, which list every mounted endpoint.
    paths = set(api.app.openapi()["paths"])
    for p in ("/api/sync", "/api/vouchers/{code}/redeem", "/api/supervisor/analytics", "/api/labs", "/api/platform/health"):
        assert p in paths


def test_platform_health_and_pg_helpers(client):
    h = client.get("/api/platform/health")
    assert h.status_code == 200, h.text
    assert h.json() == {"status": "ok", "database": "sqlite", "connected": True}

    remote = platform_api.normalize_pg_url("postgres://u:p@aws-0-ap-southeast-1.pooler.supabase.com:6543/postgres")
    assert remote.startswith("postgresql://")
    assert "sslmode=require" in remote

    local = platform_api.normalize_pg_url("postgresql://postgres:root@127.0.0.1:5432/matrinova")
    assert "sslmode=" not in local

    assert platform_api._sql_to_pg("SELECT * FROM t WHERE a = ? AND b = '?' AND c = ?") == (
        "SELECT * FROM t WHERE a = %s AND b = '?' AND c = %s"
    )
