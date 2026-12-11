"""Judges run with no .env: the demo-only login must work in demo mode and never in production."""

import pytest
from fastapi.testclient import TestClient

from server import main
from server.db import SessionLocal

DEMO = {"username": "demo", "password": "astra-demo"}


@pytest.fixture
def restore():
    yield
    main.DEMO_MODE = True
    with SessionLocal() as db:
        main.bootstrap_admin(db)


def test_demo_login_works_without_env_credentials(monkeypatch, restore):
    monkeypatch.delenv("ADMIN_PASSWORD")
    monkeypatch.setattr(main, "DEMO_MODE", True)
    with TestClient(main.app) as c:
        assert c.get("/api/config").json()["demo_login"] == DEMO
        for _ in range(8):   # typos must never lock the shared demo account
            c.post("/api/auth/login", json={"username": "demo", "password": "typo"})
        assert c.post("/api/auth/login", json=DEMO).status_code == 200
        for path in ("customers", "reviews", "metrics", "users", "callbacks", "admin/events"):
            assert c.get(f"/api/{path}").status_code == 200, path


def test_demo_login_off_when_admin_password_configured(restore):
    with TestClient(main.app) as c:
        assert c.get("/api/config").json()["demo_login"] is None
        assert c.post("/api/auth/login", json=DEMO).status_code == 401


def test_demo_login_rejected_in_production(monkeypatch, restore):
    monkeypatch.delenv("ADMIN_PASSWORD")
    monkeypatch.setattr(main, "DEMO_MODE", True)
    with TestClient(main.app) as c:                       # a demo run leaves the demo account behind
        assert c.post("/api/auth/login", json=DEMO).status_code == 200
    monkeypatch.setattr(main, "DEMO_MODE", False)
    monkeypatch.setenv("ADMIN_PASSWORD", "a-real-production-password")
    with TestClient(main.app) as c:
        assert c.get("/api/config").json()["demo_login"] is None
        assert c.post("/api/auth/login", json=DEMO).status_code == 401


@pytest.mark.parametrize("password", ["", "astra-demo", "short"])
def test_production_requires_real_credentials(monkeypatch, restore, password):
    monkeypatch.setattr(main, "DEMO_MODE", False)
    monkeypatch.setenv("ADMIN_PASSWORD", password)
    with SessionLocal() as db, pytest.raises(RuntimeError):
        main.bootstrap_admin(db)
