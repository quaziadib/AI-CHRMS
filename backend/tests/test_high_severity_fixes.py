"""Regression tests for the high-severity defects found in the 2026-11-25 test run.

- DEF-016 / IT-033: Celery worker started with ``-A app.celery_app`` had no registered tasks.
- DEF-009 / CT-020: logout did not revoke refresh tokens.
- DEF-023 / SEC-031: python-jose replaced by PyJWT; algorithm confusion still rejected.
- DEF-040 / AI-006: chat prompts must forbid glucagon/sugar advice for suspected DKA.

DB-backed tests are skipped when no PostgreSQL is reachable at DATABASE_URL.
"""

from __future__ import annotations

import base64
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import security
from app.db.base import engine
from app.db.init_db import create_tables
from app.main import app
from app.models.audit import AuditLog
from app.models.user import RefreshToken, User


# --- Celery task registration (DEF-016) -------------------------------------

def test_celery_app_registers_forecast_tasks_without_worker_module():
    from app.celery_app import TASK_MODULES, celery_app

    assert set(TASK_MODULES) == {
        "app.tasks.forecast",
        "app.tasks.population_forecast",
        "app.tasks.epidemic_forecast",
    }
    # What a worker does at boot for ``-A app.celery_app``.
    celery_app.loader.import_default_modules()
    for name in (
        "app.tasks.forecast.run_forecast_job",
        "app.tasks.population_forecast.run_population_forecast_job",
        "app.tasks.epidemic_forecast.run_epidemic_forecast_job",
        "app.tasks.epidemic_forecast.run_division_epidemic_forecast_job",
    ):
        assert name in celery_app.tasks, name


# --- PyJWT swap (DEF-023) -----------------------------------------------------

def _b64(d: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()


def test_pyjwt_round_trip_and_rejections():
    token = security.create_access_token("user-1", ["admin", "user"])
    claims = security.decode_token(token)
    assert claims["sub"] == "user-1" and claims["roles"] == ["admin", "user"]

    header, payload, sig = token.split(".")
    tampered = f"{header}.{_b64(dict(claims, roles=['admin', 'national_admin']))}.{sig}"
    unsigned = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64(claims)}."
    for bad in (tampered, unsigned, "not.a.token"):
        with pytest.raises(security.JWTError):
            security.decode_token(bad)


# --- Chat safety prompt (DEF-040) --------------------------------------------

@pytest.mark.parametrize("module", ["app.ai.rag_chain", "app.ai.chat_chain"])
def test_chat_prompts_include_emergency_rules(module):
    import importlib

    prompt = importlib.import_module(module)._SYSTEM_PROMPT
    assert "Do NOT suggest glucagon" in prompt
    assert "ketoacidosis" in prompt
    assert "call emergency services" in prompt


# --- Logout revocation (DEF-009), needs PostgreSQL ---------------------------

def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


db_required = pytest.mark.skipif(not _db_available(), reason="PostgreSQL not available")
SUFFIX = "@logout-test.example.com"


@pytest.fixture()
def client():
    create_tables()
    yield TestClient(app)
    with Session(engine) as session:
        ids = [u.id for u in session.query(User).filter(User.email.like(f"%{SUFFIX}"))]
        if ids:
            session.query(RefreshToken).filter(RefreshToken.user_id.in_(ids)).delete(synchronize_session=False)
            session.query(AuditLog).filter(AuditLog.user_id.in_(ids)).delete(synchronize_session=False)
            session.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        session.commit()


def _register(client: TestClient) -> tuple[str, dict]:
    email = f"lo-{uuid.uuid4().hex[:8]}{SUFFIX}"
    r = client.post("/v1/auth/register", json={"email": email, "password": "Passw0rd!x", "full_name": "Logout Test"})
    assert r.status_code == 201
    return email, r.json()


@db_required
def test_logout_with_token_revokes_only_that_session(client):
    email, first = _register(client)
    second = client.post("/v1/auth/login", json={"email": email, "password": "Passw0rd!x"}).json()

    r = client.post(
        "/v1/auth/logout",
        json={"refresh_token": first["refresh_token"]},
        headers={"Authorization": f"Bearer {first['access_token']}"},
    )
    assert r.status_code == 200 and r.json()["revoked_sessions"] == 1
    assert client.post("/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}).status_code == 401
    assert client.post("/v1/auth/refresh", json={"refresh_token": second["refresh_token"]}).status_code == 200


@db_required
def test_logout_without_body_revokes_all_sessions(client):
    email, first = _register(client)
    second = client.post("/v1/auth/login", json={"email": email, "password": "Passw0rd!x"}).json()

    r = client.post("/v1/auth/logout", headers={"Authorization": f"Bearer {first['access_token']}"})
    assert r.status_code == 200 and r.json()["revoked_sessions"] == 2
    for tok in (first["refresh_token"], second["refresh_token"]):
        assert client.post("/v1/auth/refresh", json={"refresh_token": tok}).status_code == 401


@db_required
def test_logout_cannot_revoke_another_users_token(client):
    _, alice = _register(client)
    _, bob = _register(client)
    r = client.post(
        "/v1/auth/logout",
        json={"refresh_token": bob["refresh_token"]},
        headers={"Authorization": f"Bearer {alice['access_token']}"},
    )
    assert r.status_code == 200 and r.json()["revoked_sessions"] == 0
    assert client.post("/v1/auth/refresh", json={"refresh_token": bob["refresh_token"]}).status_code == 200
