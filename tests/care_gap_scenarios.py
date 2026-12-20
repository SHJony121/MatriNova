"""Fictional test families for the care-gap features (priority score, escalation, family audio,
audio guide, programme insights). Names start with "Test" and phone numbers are not real.

Dates are relative to `now`, so the 30-day windows and drift checks behave the same any day.
Run as a script to print one sync batch as JSON: `python tests/care_gap_scenarios.py`.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _day(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d")


DONORS = [{"name": "Test Donor A", "phone": "01700000901"}, {"name": "Test Donor B", "phone": "01700000902"}]


def build(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    ago = lambda days: now - timedelta(days=days)  # noqa: E731

    def patient(pid, mother, weeks, **extra):
        return {
            "id": pid, "mother": mother, "age": 26, "weeks": weeks, "baby": "", "babyMonths": 0,
            "createdAt": _iso(ago(90)), "maternalStatus": "pregnant" if weeks else "postpartum",
            "contact": "01700000999", "programType": "brac_chw", "facilityName": "Test CC · Savar", **extra,
        }

    def scan(sid, pid, module, severity, days, metrics, value, labs=(), **extra):
        return {
            "id": sid, "patientId": pid, "module": module, "severity": severity, "value": value,
            "summary": f"test {module} {severity}", "action": "test action", "labs": list(labs),
            "createdAt": _iso(ago(days)), "demo": False, "metrics": metrics, **extra,
        }

    def lab(lid, pid, days, **values):
        return {
            "id": lid, "patientId": pid, "testName": "test", "testedAt": _day(ago(days)), "source": "manual",
            "verified": True, "researchConsent": True, "createdAt": _iso(ago(days)), **values,
        }

    patients = [
        # A: 37 weeks, red anemia with HbE flag, red diabetes, no donors, no OGTT, overdue visit → 100.
        patient("t-shirin", "Test Shirin", 37, bloodGroup="O+",
                emergencyContacts={"donors": [], "hospitalPhone": "01700000801"}),
        # B: 30 weeks, yellow anemia; two donors; OGTT done; HPLC HbE trait → 25, no badges.
        patient("t-mitu", "Test Mitu", 30, bloodGroup="A+", emergencyContacts={"donors": DONORS}),
        # C: postpartum, 2-month-old with red breathing → 50; guide shows newborn chapters.
        patient("t-laboni", "Test Laboni", 0, baby="Test Baby Laboni", babyMonths=2,
                children=[{"id": "t-laboni-c1", "name": "Test Baby Laboni", "months": 2, "createdAt": _iso(ago(60))}],
                activeChildId="t-laboni-c1"),
        # D: 29 weeks, all green, no donors → 15 with only "no donors".
        patient("t-rehana", "Test Rehana", 29),
        # E: 12 weeks, all green → not listed.
        patient("t-josna", "Test Josna", 12, emergencyContacts={"donors": DONORS}),
    ]
    screenings = [
        scan("t-s-shirin-a", "t-shirin", "anemia", "red", 2, {"hb": 6.9, "ida_thal_flag": True, "pregnancy_weeks": 37},
             "6.9 g/dL", ["CBC", "Hb-HPLC"]),
        scan("t-s-shirin-d", "t-shirin", "diabetes", "red", 2, {"hr": 92}, "High risk", ["75g OGTT"]),
        scan("t-s-mitu-a", "t-mitu", "anemia", "yellow", 5, {"hb": 9.9, "pregnancy_weeks": 30}, "9.9 g/dL", ["CBC"]),
        scan("t-s-laboni-b", "t-laboni", "breathing", "red", 1, {"rr": 68, "indrawing": "true", "threshold": 60},
             "68 BPM", [], childId="t-laboni-c1"),
        # Old screens: outside the 30-day window, small AI-lab error (sets the drift baseline).
        scan("t-s-laboni-old", "t-laboni", "anemia", "green", 60, {"hb": 11.5}, "11.5 g/dL"),
        scan("t-s-rehana-old", "t-rehana", "anemia", "green", 45, {"hb": 12.0}, "12.0 g/dL"),
        scan("t-s-rehana-a", "t-rehana", "anemia", "green", 3, {"hb": 11.8}, "11.8 g/dL"),
        scan("t-s-josna-a", "t-josna", "anemia", "green", 4, {"hb": 12.4}, "12.4 g/dL"),
    ]
    labs = [
        lab("t-l-shirin", "t-shirin", 1, category="anemia", hb=7.4, linkedScreeningId="t-s-shirin-a"),  # |Δ| 0.5
        lab("t-l-mitu", "t-mitu", 4, category="anemia", hb=8.2, linkedScreeningId="t-s-mitu-a"),  # |Δ| 1.7
        lab("t-l-mitu-ogtt", "t-mitu", 4, category="diabetes", ogtt2h=7.2, researchConsent=False),
        lab("t-l-mitu-hplc", "t-mitu", 4, category="general", hplcResult="hbe_trait", researchConsent=False),
        lab("t-l-laboni-rr", "t-laboni", 1, category="breathing", respiratoryRate=64,
            linkedScreeningId="t-s-laboni-b", researchConsent=False),  # |Δ| 4 BPM, no consent
        lab("t-l-laboni-old", "t-laboni", 59, category="anemia", hb=11.3, linkedScreeningId="t-s-laboni-old"),  # 0.2
        lab("t-l-rehana-old", "t-rehana", 44, category="anemia", hb=11.9, linkedScreeningId="t-s-rehana-old"),  # 0.1
    ]
    vouchers = [
        {"id": "t-v-shirin", "code": "MN-OGTT-T001", "patientId": "t-shirin", "test": "75g OGTT", "discountPct": 10,
         "status": "upcoming", "screeningId": "t-s-shirin-d"},
        {"id": "t-v-mitu", "code": "MN-CBC-T002", "patientId": "t-mitu", "test": "CBC", "discountPct": 10,
         "status": "upcoming", "screeningId": "t-s-mitu-a"},
    ]
    follow_ups = [
        {"id": "t-f-shirin", "patientId": "t-shirin", "title": "Test ANC visit", "kind": "anc", "status": "upcoming",
         "scheduledAt": f"{_day(ago(6))}T10:00", "createdAt": _iso(ago(20))},
    ]
    return {"patients": patients, "screenings": screenings, "labRecords": labs, "vouchers": vouchers,
            "pregnancies": [], "followUps": follow_ups}


if __name__ == "__main__":
    print(json.dumps(build()))
