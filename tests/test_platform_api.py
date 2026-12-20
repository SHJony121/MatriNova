"""Contract tests for care records (`engines/platform_api.py`)."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

from engines import db, platform_api


def family(pid: str, mother: str) -> dict:
    """One complete family as a health worker's device would upload it."""
    return {
        "patients": [{"id": pid, "mother": mother, "contact": "01700000001"}],
        "screenings": [
            {"id": f"s1-{pid}", "patientId": pid, "module": "anemia", "severity": "yellow", "value": "9.8 g/dL",
             "summary": "রক্তস্বল্পতা", "createdAt": "2026-12-10T08:00:00Z", "waveform": "data:image/png;base64,xx"},
            {"id": f"s2-{pid}", "patientId": pid, "module": "diabetes", "severity": "red", "createdAt": "2026-12-11T08:00:00Z"},
            {"id": f"s3-{pid}", "patientId": pid, "module": "breathing", "childId": "c1", "severity": "green",
             "createdAt": "2026-12-11T09:00:00Z"},
        ],
        "labRecords": [{"id": f"lab-{pid}", "patientId": pid, "hb": 9.6, "testedAt": "2026-12-12"}],
        "vouchers": [
            {"id": f"v-{pid}", "code": f"MN-OGTT-{pid}", "patientId": pid, "test": "75g OGTT", "discountPct": 10,
             "status": "upcoming", "screeningId": f"s2-{pid}"}
        ],
        "pregnancies": [{"id": f"g-{pid}", "motherId": pid, "status": "active"}],
        "followUps": [
            {"id": f"f-{pid}", "patientId": pid, "title": "ANC", "kind": "anc", "status": "upcoming",
             "scheduledAt": "2026-12-25T10:00"}
        ],
    }


CODE = "MN-OGTT-P1"


def test_sync_can_be_repeated_after_a_lost_reply(sign_in):
    worker = sign_in("worker1")
    first = worker.post("/api/sync", json=family("p1", "Fatema")).json()
    assert sorted(first["syncedIds"]) == sorted(
        ["patient:p1", "screening:s1-p1", "screening:s2-p1", "screening:s3-p1", "labReport:lab-p1",
         "voucher:v-p1", "pregnancy:g-p1", "followUp:f-p1"]
    )
    assert first["failedIds"] == [] and first["conflictIds"] == []
    second = worker.post("/api/sync", json=family("p1", "Fatema")).json()
    assert sorted(second["syncedIds"]) == sorted(first["syncedIds"]) and second["conflictIds"] == []
    with db.connect() as con:
        assert con.execute("SELECT COUNT(*) AS n FROM records").fetchone()["n"] == 8
        assert con.execute("SELECT COUNT(*) AS n FROM vouchers").fetchone()["n"] == 1
        assert "waveform" not in con.execute("SELECT payload FROM records WHERE id = 's1-p1'").fetchone()["payload"]
    record = worker.get("/api/records").json()
    assert record["patients"][0]["programType"] == "brac_chw"  # taken from the worker's own programme
    assert record["vouchers"][0]["screeningId"] == "s2-p1"


def test_results_are_never_rewritten(sign_in):
    worker = sign_in("worker1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    changed = {"screenings": [{**family("p1", "")["screenings"][1], "severity": "green"}]}
    assert worker.post("/api/sync", json=changed).json()["conflictIds"] == ["screening:s2-p1"]
    saved = {s["id"]: s for s in worker.get("/api/records").json()["screenings"]}
    assert saved["s2-p1"]["severity"] == "red"


def test_a_wrong_phone_clock_cannot_win(sign_in):
    worker = sign_in("worker1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    for stamp, name in (("2099-01-01T00:00:00Z", "From the future"), ("2001-01-01T00:00:00Z", "From the past")):
        worker.post("/api/sync", json={"patients": [{"id": "p1", "mother": name, "updatedAt": stamp}]})
        saved = worker.get("/api/records").json()["patients"][0]
        assert saved["mother"] == name and saved["updatedAt"][:4] not in ("2099", "2001")
    future = {"screenings": [{**family("p1", "")["screenings"][0], "id": "s9", "createdAt": "2099-01-01T00:00:00Z"}]}
    assert worker.post("/api/sync", json=future).json()["failedIds"] == ["screening:s9"]


def test_an_old_copy_from_a_second_device_does_not_overwrite(sign_in):
    phone, tablet = sign_in("worker1"), sign_in("worker1")
    phone.post("/api/sync", json=family("p1", "Fatema"))
    seen = tablet.get("/api/records").json()["patients"][0]
    phone.post("/api/sync", json={"patients": [{**seen, "mother": "Edited on phone"}]})
    late = tablet.post("/api/sync", json={"patients": [{**seen, "mother": "Old tablet edit"}]}).json()
    assert late["conflictIds"] == ["patient:p1"]
    assert tablet.get("/api/records").json()["patients"][0]["mother"] == "Edited on phone"


def test_bad_records_are_refused_without_losing_the_rest(sign_in):
    batch = family("p1", "Fatema")
    batch["patients"].append({"mother": "no id"})
    batch["screenings"].append({"id": "bad", "patientId": "p1", "module": "anemia", "severity": "purple", "createdAt": "x"})
    batch["followUps"].append({"id": "huge", "patientId": "p1", "title": "x" * 200_000, "status": "upcoming", "scheduledAt": "2026-12-25"})
    result = sign_in("worker1").post("/api/sync", json=batch).json()
    assert sorted(result["failedIds"]) == ["followUp:huge", "patient:", "screening:bad"]
    assert len(result["syncedIds"]) == 8


def test_deleted_follow_ups_stay_deleted(sign_in):
    worker = sign_in("worker1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    assert worker.post("/api/sync", json={"deleted": ["followUp:f-p1"]}).json()["syncedIds"] == ["followUp:f-p1"]
    assert worker.get("/api/records").json()["followUps"] == []
    again = worker.post("/api/sync", json={"followUps": family("p1", "")["followUps"]}).json()
    assert again["reasons"] == {"followUp:f-p1": "deleted"}
    assert worker.post("/api/sync", json={"deleted": ["patient:p1"]}).json()["syncedIds"] == []


def test_voucher_lookup_has_no_pii_and_redeems_once(sign_in):
    worker, lab, other = sign_in("worker1"), sign_in("lab1"), sign_in("lab2")
    worker.post("/api/sync", json=family("p1", "ফাতেমা"))
    info = lab.get(f"/api/vouchers/{CODE.lower()}")
    assert info.status_code == 200
    for secret in ("ফাতেমা", "01700000001", '"p1"', "9.8", "patientId"):
        assert secret not in info.text
    assert info.json()["discountPct"] == 10 and info.json()["status"] == "upcoming"

    done = lab.post(f"/api/vouchers/{CODE}/redeem")
    assert done.status_code == 200 and done.json()["status"] == "completed"
    repeat = other.post(f"/api/vouchers/{CODE}/redeem")
    assert repeat.status_code == 409 and repeat.json()["detail"]["code"] == "already_redeemed"
    # A device re-sending its old "upcoming" copy must not undo the redemption.
    worker.post("/api/sync", json={"vouchers": [{**family("p1", "")["vouchers"][0], "status": "missed"}]})
    assert lab.get(f"/api/vouchers/{CODE}").json()["status"] == "completed"
    assert worker.patch(f"/api/vouchers/{CODE}/status", json={"status": "missed"}).status_code == 409
    assert worker.get("/api/records").json()["vouchers"][0]["status"] == "completed"
    assert lab.get("/api/lab/redemptions").json()["total"] == 1
    assert other.get("/api/lab/redemptions").json()["total"] == 0
    assert lab.get("/api/vouchers/MN-NOPE-0000").status_code == 404


def test_devices_cannot_complete_or_enrich_vouchers(sign_in):
    worker = sign_in("worker1")
    batch = family("p1", "Fatema")
    batch["vouchers"][0].update(status="completed", redeemedAt="2026-12-01", discountPct=100, expiresAt="2099-01-01")
    worker.post("/api/sync", json=batch)
    saved = worker.get("/api/records").json()["vouchers"][0]
    assert saved["status"] == "upcoming" and saved["redeemedAt"] is None
    assert saved["discountPct"] == 10 and saved["expiresAt"] < "2099"
    assert worker.patch(f"/api/vouchers/{CODE}/status", json={"status": "completed"}).status_code == 422


def test_voucher_create_and_status_history(sign_in):
    worker = sign_in("worker1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    made = worker.post("/api/vouchers", json={"patientId": "p1", "test": "CBC + Hb-HPLC", "slug": "CBC"})
    assert made.status_code == 201 and made.json()["code"].startswith("MN-CBC-")
    code = made.json()["code"]
    moved = worker.patch(f"/api/vouchers/{code}/status", json={"status": "rescheduled", "note": "lab closed"})
    assert [h["status"] for h in moved.json()["history"]] == ["upcoming", "rescheduled"]


def test_programme_totals(sign_in):
    sign_in("worker1").post("/api/sync", json=family("p1", "Fatema"))
    sign_in("worker2").post("/api/sync", json=family("p2", "Sumaiya"))
    sign_in("lab1").post(f"/api/vouchers/{CODE}/redeem")
    admin = sign_in("admin")
    a = admin.get("/api/supervisor/analytics").json()
    assert a["mothersScreened"] == 2 and a["alerts"] == {"red": 2, "yellow": 2, "green": 2}
    assert a["referrals"]["completed"] == 1 and a["referrals"]["completionRate"] == 50.0
    assert [d["date"] for d in a["screeningsOverTime"]] == ["2026-12-10", "2026-12-11"]
    only = admin.get("/api/supervisor/analytics?program=rmg_factory").json()
    assert only["screeningsTotal"] == 3 and only["referrals"]["completed"] == 0


def test_csv_and_dhis2_exports_strip_pii(sign_in):
    sign_in("worker1").post("/api/sync", json=family("p1", "ফাতেমা"))
    admin = sign_in("admin")
    res = admin.get("/api/supervisor/export?format=csv")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(res.text)))
    assert list(rows[0].keys()) == platform_api.CSV_COLUMNS and len(rows) == 3
    for secret in ("ফাতেমা", "01700000001", "9.8 g/dL", "p1"):
        assert secret not in res.text
    assert rows[0]["patient_ref"].startswith("P-")
    drows = list(csv.DictReader(io.StringIO(admin.get("/api/supervisor/export?format=dhis2").text)))
    assert list(drows[0].keys()) == platform_api.DHIS2_COLUMNS
    values = {(r["dataelement"], r["orgunit"]): r["value"] for r in drows}
    assert values[("MN_MOTHERS_SCREENED", "BRAC_CHW")] == "1" and values[("MN_ALERT_RED", "BRAC_CHW")] == "1"
    assert any(a["action"] == "export" for a in admin.get("/api/admin/activity").json())


def test_health_and_pg_helpers(app, sign_in):
    h = sign_in("admin").get("/api/platform/health").json()
    assert h["status"] == "ok" and h["connected"] is True
    remote = db.normalize_pg_url("postgres://u:p@aws-0-ap-southeast-1.pooler.supabase.com:6543/postgres")
    assert remote.startswith("postgresql://") and "sslmode=require" in remote
    assert "sslmode=" not in db.normalize_pg_url("postgresql://u:p@127.0.0.1:5432/matrinova")
    assert db._sql_to_pg("SELECT * FROM t WHERE a = ? AND b = '?' AND c = ?") == (
        "SELECT * FROM t WHERE a = %s AND b = '?' AND c = %s"
    )
    with db.connect() as con:
        if con.dialect == "postgresql":
            open_tables = con.execute(
                "SELECT relname FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace"
                " AND NOT relrowsecurity"
            ).fetchall()
            assert open_tables == []  # Supabase's public API must not reach any table


def test_programme_insights_for_buyers(sign_in):
    batch = family("p1", "Fatema")
    batch["patients"][0].update(weeks=30)
    batch["screenings"][0].update(metrics={"hb": 9.8, "ida_thal_flag": True}, createdAt=platform_api.now_iso())
    # Devices send milliseconds: 2026-12-19T06:00:00.000Z
    batch["screenings"][1].update(createdAt=platform_api.now_iso().replace("Z", ".000Z"))
    batch["labRecords"][0].update(researchConsent=True, verified=True, linkedScreeningId="s1-p1")
    sign_in("worker1").post("/api/sync", json=batch)
    sign_in("lab1").post(f"/api/vouchers/{CODE}/redeem")
    a = sign_in("admin").get("/api/supervisor/analytics").json()
    hb = a["calibration"]["hb"]
    assert hb["n"] == 1 and hb["mae"] == 0.2 and hb["bias"] == 0.2 and hb["withinTolerancePct"] == 100.0
    assert hb["samplePairs"] == 0 and a["supply"]["sampleRecords"] == 0
    assert a["calibration"]["rr"]["n"] == 0 and a["calibration"]["rr"]["mae"] is None
    assert a["research"] == {"consentedLabRecords": 1, "pairedWithAi": 1}
    assert a["labLedger"]["feeBdt"] == 60 and a["labLedger"]["redeemed"] == 1 and a["labLedger"]["dueBdt"] == 60
    supply = {i["id"]: i for i in a["supply"]["items"]}
    assert supply["cbc"] == {"id": "cbc", "need": 1, "plan": 2}
    assert supply["hplc"]["need"] == 1 and supply["ogtt"]["need"] == 1 and supply["ifa"]["need"] == 1
    assert platform_api._when("2026-12-19T06:00:00.000Z") == platform_api._when("2026-12-19T06:00:00Z")


def test_breathing_lab_is_compared_with_the_same_child_only():
    def scan(sid, child, rr, day):
        return {"id": sid, "patientId": "m", "module": "breathing", "childId": child, "metrics": {"rr": rr},
                "createdAt": f"2026-12-{day}T06:00:00Z"}

    lab = {"patientId": "m", "childId": "a", "respiratoryRate": 50, "testedAt": "2026-12-19"}
    scans = [scan("s1", "a", 52, "10"), scan("s2", "b", 70, "19")]  # the other child's scan is closer in time
    rr = platform_api.calibration(scans, [lab])["rr"]
    assert rr["n"] == 1 and rr["mae"] == 2.0
    assert platform_api.calibration(scans[1:], [lab])["rr"]["n"] == 0


def test_mother_records_a_birth_once(sign_in):
    mother = sign_in("mother1")
    sign_in("worker1").post("/api/sync", json={"patients": [{"id": "p1", "mother": "Fatema", "weeks": 38}]})
    born = {"babyName": "Rafi", "dob": "2026-12-20", "birthWeightKg": 2.9}
    late = (platform_api.now() + timedelta(days=2)).date().isoformat()
    assert mother.post("/api/mother/delivery", json={**born, "dob": late}).status_code == 422
    first = mother.post("/api/mother/delivery", json=born).json()
    assert first["patient"]["maternalStatus"] == "postpartum" and first["patient"]["activeChildId"] == first["child"]["id"]
    again = mother.post("/api/mother/delivery", json=born)  # the reply was lost, so the phone sends it again
    assert again.status_code == 200 and again.json()["child"]["id"] == first["child"]["id"]
    assert mother.post("/api/mother/delivery", json={**born, "babyName": "Other"}).status_code == 409
    assert len(mother.get("/api/records").json()["patients"][0]["children"]) == 1
    assert sign_in("worker1").post("/api/mother/delivery", json=born).status_code == 403
