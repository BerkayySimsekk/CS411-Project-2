"""Isolated SQLite and upload fixtures for the Talent demo tests."""

from contextlib import contextmanager
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker


@dataclass
class TalentDemo:
    client: TestClient
    sessions: sessionmaker
    password: str

    def login(self, email: str) -> tuple[dict[str, str], dict]:
        if "@" not in email:
            email += "@enterprise-hrm.local"
        response = self.client.post("/api/v1/auth/login", json={"email": email, "password": self.password})
        assert response.status_code == 200, response.text
        body = response.json()
        return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


@contextmanager
def _talent_demo(root):
    from app.core.database import get_db
    from app.main import app
    from app.modules.core_hr import hris_service
    from app.modules.talent import cv_text
    from scripts import seed

    url = f"sqlite:///{(root / 'talent-demo.db').as_posix()}"
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    sessions = sessionmaker(bind=engine, autoflush=False)

    def database_session():
        with sessions() as session:
            yield session

    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(seed, "engine", engine)
            patch.setattr(seed, "SessionLocal", sessions)
            patch.setattr(seed, "ACTIVE_DATABASE_URL", url)
            patch.setattr(seed, "BACKEND_DIR", root)
            patch.setattr(hris_service, "BACKEND_DIR", root)
            patch.setattr(hris_service, "UPLOADS_ROOT", root / "uploads" / "core_hr")
            patch.setattr(cv_text, "UPLOADS_ROOT", root / "uploads" / "talent")
            patch.setitem(app.dependency_overrides, get_db, database_session)
            seed.seed_database()
            client = TestClient(app)
            try:
                yield TalentDemo(client=client, sessions=sessions, password=seed.DEMO_PASSWORD)
            finally:
                client.close()
    finally:
        engine.dispose()


@pytest.fixture
def talent_demo(tmp_path):
    with _talent_demo(tmp_path) as demo:
        yield demo


@pytest.fixture(scope="module")
def talent_demo_module(tmp_path_factory):
    with _talent_demo(tmp_path_factory.mktemp("talent-demo")) as demo:
        yield demo
