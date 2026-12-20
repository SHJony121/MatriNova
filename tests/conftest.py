"""Shared fixtures: an isolated database with one account per role and two separate families.

Set MATRINOVA_TEST_PG to a throwaway PostgreSQL URL to run the platform tests there too.
Its tables are dropped before every test, so never point it at real data.
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Set before anything imports the app, so module-wide fixtures cannot reach a real database either.
os.environ["MATRINOVA_PLATFORM_DB"] = str(pathlib.Path(tempfile.mkdtemp(prefix="mn-test-")) / "platform.db")

from engines import admin_api, auth, db, guard, platform_api, startup  # noqa: E402

db._DOTENV_LOADED = True

PASSWORD = "test-only-password"
STAFF = {
    "admin": ("admin", {}),
    "worker1": ("health_worker", {"program": "brac_chw", "facility": "Savar"}),
    "worker2": ("health_worker", {"program": "rmg_factory", "facility": "Gazipur"}),
    "lab1": ("lab", {"facility": "Test Lab"}),
    "lab2": ("lab", {"facility": "Other Lab"}),
    "mother1": ("mother", {"patient_id": "p1"}),
    "mother2": ("mother", {"patient_id": "p2"}),
}
DATABASES = ["sqlite"] + (["postgresql"] if os.getenv("MATRINOVA_TEST_PG") else [])


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """No test may read the developer's .env or touch a real database."""
    monkeypatch.setattr(db, "_DOTENV_LOADED", True)
    for name in ("DATABASE_URL", "SUPABASE_DATABASE_URL", "MATRINOVA_HASH_SECRET", "ENGINE_ORIGINS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MATRINOVA_PLATFORM_DB", str(tmp_path / "platform.db"))
    monkeypatch.setattr(guard, "limiter", guard.RateLimiter())
    monkeypatch.setattr(platform_api, "limiter", guard.limiter)
    monkeypatch.setattr(startup, "_done", False)
    guard.refresh_maintenance()


@pytest.fixture(params=DATABASES)
def app(request, monkeypatch):
    if request.param == "postgresql":
        monkeypatch.delenv("MATRINOVA_PLATFORM_DB")
        monkeypatch.setenv("DATABASE_URL", os.environ["MATRINOVA_TEST_PG"])
        with db.connect() as con:
            for table in db.TABLES:
                con.execute(f"DROP TABLE IF EXISTS {table}")
        db.close_pool()
    application = FastAPI()
    application.add_middleware(guard.Guard)
    for router in (auth.router, platform_api.router, admin_api.router):
        application.include_router(router)
    # Hash once: the accounts exist to be signed in to, not to test hashing speed.
    hashed = auth.hash_password(PASSWORD)
    monkeypatch.setattr(auth, "hash_password", lambda _password: hashed)
    with db.connect() as con:
        for username, (role, extra) in STAFF.items():
            auth.create_user(con, username, PASSWORD, username.title(), role, **extra)
    monkeypatch.setattr(auth, "hash_password", _real_hash)
    yield application
    db.close_pool()


_real_hash = auth.hash_password


@pytest.fixture()
def sign_in(app):
    """sign_in("worker1") returns a browser-like client holding that person's session."""

    def make(username: str, password: str = PASSWORD) -> TestClient:
        client = TestClient(app)
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return client

    return make


@pytest.fixture()
def user_id(app):
    def find(username: str) -> str:
        with db.connect() as con:
            return con.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]

    return find


@pytest.fixture()
def as_worker(monkeypatch):
    """Skip sign-in for tests about scan results; access itself is covered in test_access.py."""
    worker = auth.User("u-test", "worker", "Worker", "health_worker", None, None, None, False, "s-test")
    monkeypatch.setattr(guard, "resolve_session", lambda _token: worker)
