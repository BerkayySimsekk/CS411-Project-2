"""Phase 0 Foundation automated smoke tests (`pytest`)."""

import os
from pathlib import Path
import tempfile

_TEST_DB_PATH = Path(tempfile.gettempdir()) / "hrm_test_phase0.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402

from app.core.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _prepare_seeded_db():
    seed_database(reset=True)
    yield
    engine.dispose()
    if _TEST_DB_PATH.exists():
        try:
            _TEST_DB_PATH.unlink()
        except OSError:
            pass


client = TestClient(app)


def test_health_endpoint():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"


def test_login_and_rbac_enforcement():
    # 1. Login as Alex Rivera (EMPLOYEE)
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "alex.rivera@enterprise-hrm.local",
            "password": DEMO_PASSWORD,
        },
    )
    assert login_res.status_code == 200
    emp_token = login_res.json()["access_token"]
    emp_headers = {"Authorization": f"Bearer {emp_token}"}

    # Employee CAN access Core HR, Talent, and AI starter summaries
    assert client.get("/api/v1/core-hr/starter-summary", headers=emp_headers).status_code == 200
    assert client.get("/api/v1/talent/starter-summary", headers=emp_headers).status_code == 200
    assert client.get("/api/v1/ai/starter-summary", headers=emp_headers).status_code == 200

    # Employee CANNOT access HR Admin People Analytics (403 Forbidden)
    assert client.get("/api/v1/analytics/starter-summary", headers=emp_headers).status_code == 403


def test_demo_persona_switcher_grants_real_hr_admin_jwt():
    personas_res = client.get("/api/v1/auth/demo-personas")
    assert personas_res.status_code == 200
    personas = personas_res.json()
    assert len(personas) == 3
    assert all(p["role"] in {"EMPLOYEE", "MANAGER", "HR_ADMIN"} for p in personas)

    admin_persona = next(p for p in personas if p["role"] == "HR_ADMIN")
    switch_res = client.post(
        "/api/v1/auth/demo-switch",
        json={"user_id": admin_persona["user_id"]},
    )
    assert switch_res.status_code == 200
    admin_token = switch_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # HR Admin CAN access People Analytics
    analytics_res = client.get("/api/v1/analytics/starter-summary", headers=admin_headers)
    assert analytics_res.status_code == 200
    assert analytics_res.json()["module_id"] == "analytics"


def test_sqlite_fallback_when_foreign_postgres_occupies_port_5432(monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.core import config as config_mod
    from app.core import database as db_mod

    monkeypatch.delenv("DATABASE_URL", raising=False)
    config_mod.get_settings.cache_clear()
    try:
        # Simulate port 5432 open on host, but non-HRM Postgres rejects hrm_user password
        monkeypatch.setattr(db_mod, "_is_tcp_port_open", lambda *_a, **_kw: True)

        class _FailingEngine:
            def connect(self):
                raise OperationalError("SELECT 1", {}, Exception("password authentication failed"))

            def dispose(self):
                pass

        monkeypatch.setattr(db_mod, "create_engine", lambda *_a, **_kw: _FailingEngine())
        resolved = db_mod.resolve_database_url()
        assert resolved.startswith("sqlite:///")
        assert resolved.endswith("/hrm_dev.db")
    finally:
        config_mod.get_settings.cache_clear()
