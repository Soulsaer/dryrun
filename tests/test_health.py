import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_is_independent_of_database(monkeypatch: pytest.MonkeyPatch) -> None:
    def offline(**kwargs: object) -> None:
        raise psycopg.OperationalError("private connection details")

    monkeypatch.setattr(psycopg, "connect", offline)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "dryrun"}

    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}


def test_readiness(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.main.database_ready", lambda settings: True)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


@pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Requires running PostgreSQL")
def test_real_postgres() -> None:
    assert client.get("/health/ready").status_code == 200
