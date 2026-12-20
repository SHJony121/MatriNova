"""End-to-end checks of the programme insights against the fictional families in care_gap_scenarios."""

from __future__ import annotations

import csv
import io

import pytest

from tests.care_gap_scenarios import build


@pytest.fixture
def seeded(sign_in):
    worker = sign_in("worker1")
    reply = worker.post("/api/sync", json=build()).json()
    assert reply["failedIds"] == [] and reply["conflictIds"] == []
    assert sign_in("lab1").post("/api/vouchers/MN-OGTT-T001/redeem").status_code == 200
    second_lab = sign_in("lab2")
    assert second_lab.post("/api/vouchers/MN-CBC-T002/redeem").status_code == 200
    assert second_lab.post("/api/vouchers/MN-CBC-T002/redeem").status_code == 409
    return sign_in("admin")


def test_calibration_pairs_same_quantity_and_shows_drift(seeded):
    cal = seeded.get("/api/supervisor/analytics").json()["calibration"]
    hb, rr = cal["hb"], cal["rr"]
    # |6.9−7.4| 0.5, |9.9−8.2| 1.7, |11.5−11.3| 0.2, |12.0−11.9| 0.1
    assert hb["n"] == 4 and hb["samplePairs"] == 0
    assert hb["mae"] == pytest.approx(0.625, abs=0.006)
    assert hb["bias"] == pytest.approx(0.375, abs=0.006)
    assert hb["withinTolerancePct"] == 75.0
    # Only the two screens from the last 30 days: (0.5 + 1.7) / 2 = 1.1, above 1.25 × overall → drift.
    assert hb["recentN"] == 2 and hb["recentMae"] == pytest.approx(1.1, abs=0.006)
    assert hb["recentMae"] > hb["mae"] * 1.25
    # The OGTT and HPLC results are not Hb and never enter the Hb pairs.
    assert rr["n"] == 1 and rr["mae"] == pytest.approx(4.0) and rr["withinTolerancePct"] == 100.0


def test_research_counts_only_consented_verified_labs(seeded):
    research = seeded.get("/api/supervisor/analytics").json()["research"]
    assert research == {"consentedLabRecords": 4, "pairedWithAi": 4}


def test_ledger_charges_flat_fee_once_per_redemption(seeded):
    ledger = seeded.get("/api/supervisor/analytics").json()["labLedger"]
    assert ledger["feeBdt"] == 60 and ledger["redeemed"] == 2 and ledger["dueBdt"] == 120
    assert sum(m["redeemed"] for m in ledger["byMonth"]) == 2


def test_supply_plan_uses_last_30_days_with_buffer(seeded):
    a = seeded.get("/api/supervisor/analytics").json()
    supply = {i["id"]: (i["need"], i["plan"]) for i in a["supply"]["items"]}
    assert supply == {"cbc": (2, 3), "hplc": (1, 2), "ogtt": (1, 2), "ifa": (4, 5), "child_review": (1, 2)}
    assert a["supply"]["sampleRecords"] == 0
    assert a["mothersScreened"] == 5 and a["childrenScreened"] == 1
    assert a["referrals"]["completed"] == 2


def test_insights_follow_the_programme_filter(seeded):
    other = seeded.get("/api/supervisor/analytics?program=rmg_factory").json()
    assert other["calibration"]["hb"]["n"] == 0 and other["labLedger"]["redeemed"] == 0
    assert all(i["need"] == 0 for i in other["supply"]["items"])


def test_exports_still_carry_no_names_or_values(seeded):
    text = seeded.get("/api/supervisor/export?format=csv").text
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 8
    for secret in ("Test Shirin", "01700000801", "6.9 g/dL", "t-shirin"):
        assert secret not in text


def test_insights_are_admin_only(seeded, sign_in):
    assert sign_in("worker1").get("/api/supervisor/analytics").status_code == 403
    assert sign_in("lab1").get("/api/supervisor/analytics").status_code == 403
