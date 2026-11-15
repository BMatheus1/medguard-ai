import os
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from alembic import command
from app.db.session import get_db, make_engine
from app.main import app
from app.services import uploads

KEY = "operator-one-test-key-at-least-24"
OTHER_KEY = "operator-two-test-key-at-least-24"
BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL") or "sqlite:///" + str(tmp_path / "test.sqlite")
    engine = make_engine(
        url, **({"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {})
    )
    existing = set(inspect(engine).get_table_names()) - {"alembic_version"}
    if existing:
        engine.dispose()
        pytest.fail("TEST_DATABASE_URL deve apontar para um banco vazio e descartável.")

    from app.db import session

    monkeypatch.setattr(session, "engine", engine)
    config = Config(str(BACKEND / "alembic.ini"))
    command.upgrade(config, "head")
    try:
        yield engine
    finally:
        command.downgrade(config, "base")
        engine.dispose()


@pytest.fixture
def client(database, tmp_path, monkeypatch):
    import json

    def test_db():
        with Session(database) as session:
            yield session

    monkeypatch.setenv("DEMO_OPERATORS", json.dumps({KEY: "demo", OTHER_KEY: "other"}))
    monkeypatch.setattr(uploads, "UPLOAD_DIR", tmp_path / "private")
    monkeypatch.setattr("app.api.media.UPLOAD_DIR", tmp_path / "private")
    app.dependency_overrides[get_db] = test_db
    try:
        with TestClient(app, headers={"Authorization": "Bearer " + KEY}) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def data():
    return {
        "name": "Paciente Fictício",
        "birth_date": "1990-05-01",
        "record_code": "MG-TEST",
        "sex": "other",
        "monitoring": True,
    }


@pytest.fixture
def patient_id(client, data):
    response = client.post("/api/patients", json=data)
    assert response.status_code == 201, response.text
    return response.json()["id"]
