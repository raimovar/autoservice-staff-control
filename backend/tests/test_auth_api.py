from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.migrations import upgrade
from app.db.session import get_engine, get_session_factory
from app.services.auth import get_auth_service


def build_client(monkeypatch):
    from app.main import create_app

    db_name = f'test_auth_{uuid4().hex}.db'
    db_path = Path(db_name)
    if db_path.exists():
        db_path.unlink()
    monkeypatch.setenv('DATABASE_URL', f'sqlite+aiosqlite:///./{db_name}')

    get_settings.cache_clear()
    get_auth_service.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    upgrade()
    app = create_app()
    return TestClient(app)


def test_login_rejects_invalid_credentials(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch)

    response = client.post(
        "/api/v1/auth/login",
        json={"login": "wrong", "password": "wrong"},
    )

    assert response.status_code == 401


def test_login_returns_token_for_valid_credentials(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch)

    response = client.post(
        "/api/v1/auth/login",
        json={"login": "admin", "password": "secret123"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["access_token"]
    assert payload["admin"]["login"] == "admin"


def test_me_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_me_returns_admin_profile_for_valid_token(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch)

    login_response = client.post(
        "/api/v1/auth/login",
        json={"login": "admin", "password": "secret123"},
    )
    token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["login"] == "admin"
