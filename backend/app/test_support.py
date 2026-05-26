from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.migrations import upgrade
from app.db.session import get_engine, get_session_factory
from app.services.auth import get_auth_service


def build_client(monkeypatch=None, db_name: str | None = None, *, master_telegram: bool = False) -> TestClient:
    if db_name is None:
        db_name = f'test_{uuid4().hex}.db'

    db_path = Path(db_name)
    if db_path.exists():
        db_path.unlink()

    db_url = f'sqlite+aiosqlite:///./{db_name}'
    if monkeypatch is not None:
        monkeypatch.setenv('DATABASE_URL', db_url)
    else:
        os.environ['DATABASE_URL'] = db_url

    from app.main import create_app
    from app.services.master_task_store import get_store

    get_settings.cache_clear()
    get_auth_service.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    get_store.cache_clear()
    upgrade()

    if master_telegram:
        from app.services.master_telegram_auth import get_master_telegram_auth_service

        get_master_telegram_auth_service.cache_clear()

    app = create_app()
    client = TestClient(app)
    client.__enter__()
    return client


def auth_headers(client: TestClient, monkeypatch) -> dict[str, str]:
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    login_response = client.post(
        '/api/v1/auth/login',
        json={'login': 'admin', 'password': 'secret123'},
    )
    token = login_response.json()['access_token']
    return {'Authorization': f'Bearer {token}'}
