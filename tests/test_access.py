"""Tests that act as someone trying to reach what is not theirs."""

from __future__ import annotations

import pytest
from conftest import PASSWORD
from fastapi.testclient import TestClient
from test_platform_api import family

from engines import auth, db, guard, startup


def roles_and_routes(app):
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            yield method.upper(), path.replace("{", "").replace("}", "")


def test_every_route_refuses_strangers_except_the_public_three(app):
    client = TestClient(app)
    checked = 0
    for method, path in roles_and_routes(app):
        if path in guard.PUBLIC:
            continue
        response = client.request(method, path, json={})
        assert response.status_code == 401, (method, path, response.status_code)
        checked += 1
    assert checked > 20
    for path in ("/api/ppg/analyze", "/api/breathing/analyze", "/api/ocr/lab-report", "/api/not-a-route"):
        assert client.post(path, content=b"x").status_code == 401


def test_only_an_admin_reaches_admin_routes(app, sign_in):
    for username in ("worker1", "lab1", "mother1"):
        client = sign_in(username)
        for method, path in roles_and_routes(app):
            if path.startswith(("/api/admin/", "/api/supervisor/")):
                response = client.request(method, path, json={"on": True, "username": "abc", "name": "ab", "role": "admin"})
                assert response.status_code == 403, (username, method, path, response.text)
    admin = sign_in("admin")
    assert any(a["action"] == "access.denied" for a in admin.get("/api/admin/activity?only=problems").json())


def test_only_health_workers_and_mothers_can_scan(sign_in):
    for username in ("admin", "lab1"):
        client = sign_in(username)
        assert client.get("/api/scan/verify").status_code == 403
        assert client.post("/api/ppg/analyze", content=b"x").status_code == 403
    for username in ("worker1", "mother1"):
        assert sign_in(username).get("/api/scan/verify").status_code == 200
    # Reading lab reports stays with the health worker.
    assert sign_in("mother1").post("/api/ocr/lab-report", content=b"x").status_code == 403


def test_a_mother_adds_home_checks_and_nothing_else(sign_in):
    worker, mother = sign_in("worker1"), sign_in("mother1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    sign_in("worker2").post("/api/sync", json=family("p2", "Sumaiya"))
    before = worker.get("/api/records").json()
    old = before["screenings"][0]
    check = {**family("p1", "x")["screenings"][0], "id": "home-1", "severity": "red"}

    # Claiming that a health worker did it makes no difference.
    sent = mother.post("/api/sync", json={"screenings": [{**check, "doneBy": "health_worker"}]}).json()
    assert sent["syncedIds"] == ["screening:home-1"]
    seen = {s["id"]: s for s in worker.get("/api/records").json()["screenings"]}
    assert seen["home-1"]["doneBy"] == "mother" and seen[old["id"]]["doneBy"] == "health_worker"
    again = mother.post("/api/sync", json={"screenings": [check]}).json()
    assert again["syncedIds"] == ["screening:home-1"] and again["conflictIds"] == []

    other = {"screenings": [{**check, "id": "home-2", "patientId": "p2"}]}
    assert mother.post("/api/sync", json=other).json()["reasons"] == {"screening:home-2": "forbidden"}
    # Her own family's other records, an existing result, and deleting are all out of reach.
    changed = family("p1", "Changed")
    changed["screenings"] = [{**old, "severity": "green", "value": "changed"}]
    result = mother.post("/api/sync", json={**changed, "deleted": ["labReport:lab-p1", "screening:home-1"]}).json()
    assert result["syncedIds"] == result["conflictIds"] == [f"screening:{old['id']}"]
    after = worker.get("/api/records").json()
    assert {s["id"]: s for s in after["screenings"]}[old["id"]] == old
    for key in ("patients", "labReports", "vouchers", "followUps", "pregnancies"):
        assert after[key] == before[key], key


def test_each_person_downloads_only_their_own_families(sign_in):
    sign_in("worker1").post("/api/sync", json=family("p1", "Fatema"))
    sign_in("worker2").post("/api/sync", json=family("p2", "Sumaiya"))
    for username, own, other in (
        ("worker1", "p1", "p2"), ("mother1", "p1", "p2"), ("worker2", "p2", "p1"), ("mother2", "p2", "p1"),
    ):
        response = sign_in(username).get("/api/records")
        body = response.json()
        assert [p["id"] for p in body["patients"]] == [own]
        for key in ("screenings", "labReports", "vouchers", "followUps"):
            assert {r["patientId"] for r in body[key]} == {own}, (username, key)
        assert f'"{other}"' not in response.text
    assert sign_in("mother1").get("/api/records").json()["careWorker"]["name"] == "Worker1"
    assert sign_in("lab1").get("/api/records").status_code == 403
    assert sign_in("admin").get("/api/records").status_code == 403


def test_a_worker_cannot_write_to_or_take_over_another_workers_family(sign_in):
    one, two = sign_in("worker1"), sign_in("worker2")
    one.post("/api/sync", json=family("p1", "Fatema"))
    two.post("/api/sync", json=family("p2", "Sumaiya"))
    attack = family("p1", "Stolen")
    attack["screenings"][0]["id"] = "new-screening"
    result = two.post("/api/sync", json=attack).json()
    assert result["syncedIds"] == []
    assert set(result["reasons"].values()) == {"forbidden"}
    # Claiming someone else's record by relabelling it as one's own family.
    moved = {"labRecords": [{"id": "lab-p1", "patientId": "p2", "hb": 3}]}
    assert two.post("/api/sync", json=moved).json()["reasons"] == {"labReport:lab-p1": "forbidden"}
    assert two.post("/api/sync", json={"deleted": ["labReport:lab-p1"]}).json()["syncedIds"] == []
    body = one.get("/api/records").json()
    assert body["patients"][0]["mother"] == "Fatema" and body["labReports"][0]["hb"] == 9.6
    assert two.get("/api/vouchers/MN-OGTT-p1".upper()).status_code == 404
    assert two.post("/api/patients/p1/account").status_code == 403
    assert two.post("/api/vouchers", json={"patientId": "p1", "test": "CBC"}).status_code == 403


def test_other_roles_cannot_change_records(sign_in):
    sign_in("worker1").post("/api/sync", json=family("p1", "Fatema"))
    for username in ("mother1", "lab1", "admin"):
        client = sign_in(username)
        if username != "mother1":
            assert client.post("/api/sync", json=family("p1", "Changed")).status_code == 403
        assert client.post("/api/labs", json={"id": "x", "patientId": "p1"}).status_code == 403
    assert sign_in("mother1").get("/api/vouchers/MN-OGTT-P1").status_code == 403
    assert sign_in("worker1").post("/api/vouchers/MN-OGTT-P1/redeem").status_code == 403


def test_moving_a_family_moves_access_at_once(sign_in, user_id):
    one, two, admin = sign_in("worker1"), sign_in("worker2"), sign_in("admin")
    one.post("/api/sync", json=family("p1", "Fatema"))
    assert admin.put("/api/admin/families/p1/worker", json={"workerId": user_id("worker2")}).status_code == 200
    assert one.get("/api/records").json()["patients"] == []
    assert one.post("/api/sync", json=family("p1", "Late edit")).json()["syncedIds"] == []
    assert two.get("/api/records").json()["patients"][0]["mother"] == "Fatema"
    assert admin.put("/api/admin/families/p1/worker", json={"workerId": user_id("lab1")}).status_code == 422


# ------------------------------------------------------------------- sign-in


def test_the_cookie_is_locked_down_and_the_token_is_not_stored(app, monkeypatch):
    monkeypatch.setenv("MATRINOVA_COOKIE_SECURE", "1")
    response = TestClient(app).post("/api/auth/login", json={"username": "ADMIN ", "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie and "path=/" in cookie
    token = response.cookies[auth.COOKIE]
    assert token not in response.text and "password" not in response.json()
    with db.connect() as con:
        assert con.execute("SELECT token_hash FROM sessions").fetchone()["token_hash"] == auth.token_hash(token)
        stored = con.execute("SELECT password_hash FROM users").fetchone()["password_hash"]
    assert stored.startswith("scrypt$") and PASSWORD not in stored


def test_repeated_wrong_passwords_lock_the_account_but_not_other_people(app, sign_in):
    attacker = TestClient(app)
    replies = [attacker.post("/api/auth/login", json={"username": "worker1", "password": f"x{n}"}) for n in range(7)]
    assert [r.status_code for r in replies] == [401] * 5 + [429] * 2
    assert int(replies[-1].headers["retry-after"]) >= 25
    # Even the right password waits, and a stranger learns nothing about which names exist.
    assert attacker.post("/api/auth/login", json={"username": "worker1", "password": PASSWORD}).status_code == 429
    unknown = attacker.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    assert unknown.status_code == 401 and unknown.json() == replies[0].json()
    sign_in("worker2")


def test_signing_out_ends_the_session_on_the_server(app, sign_in):
    client = sign_in("mother1")
    token = client.cookies[auth.COOKIE]
    assert client.post("/api/auth/logout").status_code == 200
    copied = TestClient(app, cookies={auth.COOKIE: token})
    assert copied.get("/api/auth/me").status_code == 401


def test_idle_and_old_sessions_expire(sign_in):
    client = sign_in("admin")
    with db.connect() as con:
        con.execute("UPDATE sessions SET last_seen_at = ?", (auth.iso(auth.now() - auth.timedelta(minutes=31)),))
    assert client.get("/api/auth/me").status_code == 401
    client = sign_in("worker1")
    with db.connect() as con:
        con.execute("UPDATE sessions SET expires_at = ? WHERE ended_at IS NULL", (auth.iso(auth.now()),))
    assert client.get("/api/auth/me").status_code == 401


def test_password_change_signs_out_other_devices(sign_in):
    phone, laptop = sign_in("worker1"), sign_in("worker1")
    assert phone.post("/api/auth/password", json={"current": "wrong", "new": "another-password"}).status_code == 400
    assert phone.post("/api/auth/password", json={"current": PASSWORD, "new": "another-password"}).status_code == 200
    assert phone.get("/api/auth/me").status_code == 200
    assert laptop.get("/api/auth/me").status_code == 401
    sign_in("worker1", "another-password")


def test_requests_from_other_websites_are_refused(sign_in):
    client = sign_in("worker1")
    for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}):
        assert client.post("/api/sync", json={}, headers=headers).status_code == 403
    assert client.post("/api/sync", json={}, headers={"Origin": "http://testserver"}).status_code == 200


def test_oversized_uploads_stop_early(sign_in):
    client = sign_in("worker1")
    assert client.post("/api/sync", content=b"x", headers={"Content-Length": str(9 * 1024**2)}).status_code == 413

    def hidden_size():
        for _ in range(9):
            yield b" " * 1024**2

    assert client.post("/api/sync", content=hidden_size(), headers={"Content-Type": "application/json"}).status_code == 413


def test_request_floods_are_slowed(sign_in):
    client = sign_in("worker1")
    codes = [client.get("/api/auth/me").status_code for _ in range(310)]
    assert codes[0] == 200 and codes[-1] == 429
    lab = sign_in("lab1")
    assert [lab.get(f"/api/vouchers/MN-CBC-{n}").status_code for n in range(1000, 1045)][-1] == 429


def test_scan_queue_turns_extra_work_away(monkeypatch):
    monkeypatch.setenv("MATRINOVA_MAX_SCANS", "1")
    monkeypatch.setenv("MATRINOVA_MAX_WAITING", "0")
    queue = guard.ScanQueue()
    with queue.slot():
        with pytest.raises(guard.HTTPException) as refused:
            with queue.slot():
                pass
        assert refused.value.status_code == 503 and refused.value.headers["Retry-After"] == "20"
    with queue.slot():
        assert queue.running == 1
    assert queue.running == queue.waiting == 0


# --------------------------------------------------------------------- admin


def test_admin_sees_who_is_signed_in_and_can_end_it(sign_in, user_id):
    admin, worker = sign_in("admin"), sign_in("worker1")
    people = {u["username"]: u for u in admin.get("/api/admin/users").json()}
    assert people["worker1"]["state"] == "online" and people["worker2"]["state"] == "signed_out"
    assert "password" not in str(people["worker1"]).replace("mustChangePassword", "").lower()
    assert admin.post(f"/api/admin/users/{user_id('worker1')}/sign-out").json()["ended"] == 1
    assert worker.get("/api/auth/me").status_code == 401
    mother = sign_in("mother1")
    mother.post("/api/auth/logout")
    sessions = admin.get("/api/admin/sessions").json()
    found = {s["username"]: (s["state"], s["reason"]) for s in sessions}
    assert found["worker1"] == ("signed_out", "signed out by admin")
    assert found["mother1"] == ("signed_out", "signed out")
    assert found["admin"] == ("online", None)
    log = [(a["username"], a["action"]) for a in admin.get("/api/admin/activity?only=signin").json()]
    assert ("mother1", "login") in log and ("mother1", "logout") in log


def test_a_session_left_to_lapse_shows_as_signed_out(sign_in):
    admin = sign_in("admin")
    sign_in("worker1")
    with db.connect() as con:
        con.execute(
            "UPDATE sessions SET last_seen_at = ? WHERE user_id = (SELECT id FROM users WHERE username = 'worker1')",
            (auth.iso(auth.now() - auth.timedelta(days=2)),),
        )
    row = next(s for s in admin.get("/api/admin/sessions").json() if s["username"] == "worker1")
    assert (row["state"], row["reason"]) == ("signed_out", "expired")


def test_new_accounts_must_set_their_own_password(sign_in):
    admin = sign_in("admin")
    made = admin.post("/api/admin/users", json={"username": "new.worker", "name": "New", "role": "health_worker"})
    assert made.status_code == 201, made.text
    client = sign_in("new.worker", made.json()["temporaryPassword"])
    assert client.get("/api/records").json()["detail"]["code"] == "password"
    body = {"current": made.json()["temporaryPassword"], "new": "my-own-password"}
    assert client.post("/api/auth/password", json=body).status_code == 200
    assert client.get("/api/records").status_code == 200
    assert admin.post("/api/admin/users", json={"username": "NEW.worker", "name": "Dup", "role": "lab"}).status_code == 409


def test_disabling_and_resetting_accounts(sign_in, user_id, app):
    admin, worker = sign_in("admin"), sign_in("worker1")
    assert admin.patch(f"/api/admin/users/{user_id('worker1')}", json={"active": False}).status_code == 200
    assert worker.get("/api/auth/me").status_code == 401
    blocked = TestClient(app).post("/api/auth/login", json={"username": "worker1", "password": PASSWORD})
    assert blocked.status_code == 401
    assert admin.patch(f"/api/admin/users/{user_id('admin')}", json={"active": False}).status_code == 409
    admin.patch(f"/api/admin/users/{user_id('worker1')}", json={"active": True})
    fresh = admin.post(f"/api/admin/users/{user_id('worker1')}/reset-password").json()["temporaryPassword"]
    assert sign_in("worker1", fresh).get("/api/auth/me").json()["mustChangePassword"] is True


def test_a_worker_opens_an_account_for_a_new_mother(sign_in):
    worker = sign_in("worker1")
    worker.post("/api/sync", json=family("p3", "Nasrin"))
    made = worker.post("/api/patients/p3/account").json()
    mother = sign_in(made["username"], made["temporaryPassword"])
    mother.post("/api/auth/password", json={"current": made["temporaryPassword"], "new": "nasrins-password"})
    assert [p["mother"] for p in mother.get("/api/records").json()["patients"]] == ["Nasrin"]
    assert worker.get("/api/records").json()["withAccount"] == ["p3"]


def test_erasing_a_family_removes_everything_and_cannot_be_undone_by_an_old_phone(sign_in, app):
    worker, admin, mother = sign_in("worker1"), sign_in("admin"), sign_in("mother1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    assert admin.delete("/api/admin/families/p1").status_code == 200
    assert mother.get("/api/records").status_code == 401
    assert worker.post("/api/sync", json=family("p1", "Fatema")).json()["syncedIds"] == []
    with db.connect() as con:
        assert {r["payload"] for r in con.execute("SELECT payload FROM records")} == {"{}"}
        assert con.execute("SELECT COUNT(*) AS n FROM vouchers").fetchone()["n"] == 0


def test_admin_lists_hold_no_clinical_results(sign_in):
    sign_in("worker1").post("/api/sync", json=family("p1", "Fatema"))
    admin = sign_in("admin")
    text = "".join(admin.get(f"/api/admin/{p}").text for p in ("families", "users", "activity", "sessions", "status"))
    for secret in ("01700000001", "9.8 g/dL", "severity", "scrypt", "token"):
        assert secret not in text


def test_status_and_maintenance_mode(sign_in):
    admin, worker = sign_in("admin"), sign_in("worker1")
    status = admin.get("/api/admin/status").json()
    assert status["database"]["ok"] and status["people"]["workersOnline"] == 1 and status["rows"]["users"] == 7
    sign_in("worker1")  # a second device is still one person
    assert admin.get("/api/admin/status").json()["people"] == {"online": 2, "signedIn": 2, "workersOnline": 1}
    assert admin.put("/api/admin/maintenance", json={"on": True, "message": "Back at 6 pm"}).status_code == 200
    paused = worker.get("/api/records")
    assert paused.status_code == 503 and paused.json()["detail"]["message"] == "Back at 6 pm"
    assert worker.get("/api/scan/verify").status_code == 503
    assert admin.get("/api/admin/status").json()["maintenance"]["on"] is True
    admin.put("/api/admin/maintenance", json={"on": False})
    assert worker.get("/api/records").status_code == 200


# ----------------------------------------------------------------- first run


def test_first_run_has_no_default_password(monkeypatch):
    monkeypatch.delenv("MATRINOVA_ADMIN_PASSWORD", raising=False)
    startup.prepare()
    with db.connect() as con:
        assert con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] == 0


def test_first_run_with_sample_families(monkeypatch):
    monkeypatch.setenv("MATRINOVA_ADMIN_PASSWORD", "admin-test-password")
    monkeypatch.setenv("MATRINOVA_DEMO_PASSWORD", "demo-test-password")
    for _ in range(2):  # a restart must not add anything twice
        startup.prepare()
        monkeypatch.setattr(startup, "_done", False)
    with db.connect() as con:
        assert con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] == 8
        assert con.execute("SELECT COUNT(*) AS n FROM records WHERE entity = 'patient'").fetchone()["n"] == 6
        assert con.execute("SELECT COUNT(*) AS n FROM assignments").fetchone()["n"] == 5
        newest = con.execute("SELECT MAX(payload) AS p FROM records WHERE id = 'sample-anemia'").fetchone()["p"]
    assert auth.iso(auth.now())[:7] in newest or auth.iso(auth.now() - auth.timedelta(days=1))[:7] in newest


def test_admin_sees_an_account_locked_from_one_address(app, sign_in):
    stranger = TestClient(app)
    for _ in range(5):
        stranger.post("/api/auth/login", json={"username": "worker1", "password": "not-the-password"})
    users = {u["username"]: u["lockedSeconds"] for u in sign_in("admin").get("/api/admin/users").json()}
    assert 0 < users["worker1"] <= 31 and users["worker2"] == 0


def test_people_can_register_only_as_mother_or_worker(app, sign_in):
    def register(**extra):
        client = TestClient(app)
        body = {
            "name": "New Person",
            "username": "newperson",
            "phone": "01712345678",
            "password": "a-long-password",
            **extra,
        }
        return client, client.post("/api/auth/register", json=body)

    for role in ("admin", "lab"):
        assert register(role=role)[1].status_code == 422
    assert register(phone="")[1].status_code == 422
    assert register(phone="12345")[1].status_code == 422
    sign_in("worker1").post("/api/sync", json={"patients": [{"id": "p1", "mother": "Fatema"}]})
    worker, reply = register(role="health_worker", phone="+8801712345678")
    assert reply.status_code == 201
    assert reply.json()["phone"] == "01712345678"
    assert worker.get("/api/records").json()["patients"] == []  # no family until one is added or assigned
    stolen = worker.post("/api/sync", json={"patients": [{"id": "p1", "mother": "Changed"}]}).json()
    assert stolen["reasons"] == {"patient:p1": "forbidden"}
    mother, reply = register(role="mother", username="newmother", phone="01812345678", weeks=20)
    assert reply.status_code == 201
    assert reply.json()["phone"] == "01812345678"
    mother_patient = mother.get("/api/records").json()["patients"][0]
    assert mother_patient["mother"] == "New Person"
    assert mother_patient["phone"] == "01812345678"
    assert register(role="mother", username="NewMother")[1].status_code == 409


def test_worker_cannot_reset_existing_mother_password_without_mother_otp(sign_in):
    worker, mother = sign_in("worker1"), sign_in("mother1")
    worker.post("/api/sync", json=family("p1", "Fatema"))
    with db.connect() as con:
        con.execute("UPDATE users SET phone = ? WHERE username = ?", ("01711000201", "mother1"))

    # 1. Attempting reset without OTP is blocked and leaves mother's session alive.
    blocked = worker.post("/api/patients/p1/account", json={})
    assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "otp_required"
    assert mother.get("/api/auth/me").status_code == 200

    # 2. CHW requests OTP -> masked phone returned, OTP code NEVER leaked to CHW.
    sent = worker.post("/api/patients/p1/account/otp")
    assert sent.status_code == 200
    sent_json = sent.json()
    assert sent_json["sent"] is True and sent_json["phoneMasked"] == "017****0201"
    assert "otp" not in sent_json and "code" not in sent_json

    # 3. Mother sees pending OTP and requester in her app.
    pending = mother.get("/api/mother/reset-otp").json()
    assert pending["pending"] is True and len(pending["otp"]) == 6 and pending["requestedBy"]

    # 4. Wrong OTP fails.
    wrong_otp = "000000" if pending["otp"] != "000000" else "999999"
    bad = worker.post("/api/patients/p1/account", json={"otp": wrong_otp})
    assert bad.status_code == 403 and bad.json()["detail"]["code"] == "otp_invalid"

    # 5. Mother denies request -> OTP invalidated.
    denied = mother.post("/api/mother/reset-otp/deny")
    assert denied.status_code == 200 and denied.json()["cancelled"] is True
    assert mother.get("/api/mother/reset-otp").json()["pending"] is False
    after_deny = worker.post("/api/patients/p1/account", json={"otp": pending["otp"]})
    assert after_deny.status_code == 403 and after_deny.json()["detail"]["code"] == "otp_expired"

    # 6. Fresh OTP approved by mother resets password and logs out old session; replay fails.
    assert worker.post("/api/patients/p1/account/otp").status_code == 200
    new_otp = mother.get("/api/mother/reset-otp").json()["otp"]
    ok = worker.post("/api/patients/p1/account", json={"otp": new_otp})
    assert ok.status_code == 200 and ok.json()["temporaryPassword"]
    assert mother.get("/api/auth/me").status_code == 401
    replay = worker.post("/api/patients/p1/account", json={"otp": new_otp})
    assert replay.status_code == 403
