import asyncio
from pathlib import Path

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text


def _prepare_env(monkeypatch, db_name: str) -> None:
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")

    db_path = Path(db_name)
    if db_path.exists():
        db_path.unlink()
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///./{db_name}")

    from app.core.config import get_settings
    from app.db.session import get_engine, get_session_factory

    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()


def test_upgrade_creates_baseline_schema_and_records_revision(monkeypatch):
    _prepare_env(monkeypatch, "test_migrations.db")

    from app.db.migrations import current_revision, head_revision, upgrade

    assert current_revision() is None

    applied = upgrade()

    assert applied == [head_revision()]
    assert current_revision() == head_revision()


def test_upgrade_is_idempotent(monkeypatch):
    _prepare_env(monkeypatch, "test_migrations_idempotent.db")

    from app.db.migrations import current_revision, head_revision, upgrade

    assert upgrade() == [head_revision()]
    assert upgrade() == []
    assert current_revision() == head_revision()


def test_app_startup_runs_migrations_on_clean_db(monkeypatch):
    _prepare_env(monkeypatch, "test_migrations_startup.db")

    from app.db.migrations import current_revision, head_revision
    from app.main import create_app

    assert current_revision() is None

    app = create_app()
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert current_revision() == head_revision()


def test_resolve_migration_root_for_container_like_layout(monkeypatch, tmp_path):
    _prepare_env(monkeypatch, "test_migrations_container_root.db")

    root = tmp_path / "container_app"
    app_dir = root / "app"
    migrations_module = app_dir / "db" / "migrations.py"
    migrations_module.parent.mkdir(parents=True)
    migrations_module.write_text("# marker\n", encoding="utf-8")
    (root / "alembic").mkdir()
    (root / "alembic.ini").write_text("[alembic]\nscript_location = alembic\n", encoding="utf-8")

    from app.db.migrations import resolve_migration_root

    assert resolve_migration_root(migrations_module) == root


def test_upgrade_stamps_legacy_schema_without_recreating_tables(monkeypatch):
    _prepare_env(monkeypatch, "test_migrations_legacy_stamp.db")

    from app.db.migrations import current_revision, head_revision, upgrade
    from app.db.session import get_engine
    from app.db.models import Base
    from sqlalchemy import inspect

    engine = get_engine()

    async def bootstrap_legacy_schema():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(bootstrap_legacy_schema())

    assert current_revision() is None
    applied = upgrade()
    assert applied == [head_revision()]
    assert current_revision() == head_revision()

    sync_engine = create_engine('sqlite:///./test_migrations_legacy_stamp.db')
    try:
        sync_inspector = inspect(sync_engine)
        assert 'masters' in sync_inspector.get_table_names()
    finally:
        sync_engine.dispose()



def test_upgrade_from_baseline_revision_to_head_preserves_data(monkeypatch):
    _prepare_env(monkeypatch, "test_migrations_upgrade_path.db")

    from app.db.migrations import alembic_config, current_revision, head_revision

    config = alembic_config()
    command.upgrade(config, "0001_baseline")

    sync_engine = create_engine('sqlite:///./test_migrations_upgrade_path.db')
    try:
        with sync_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO masters (id, full_name, telegram_user_id, is_active, created_at) "
                    "VALUES (:id, :full_name, :telegram_user_id, :is_active, :created_at)"
                ),
                {
                    "id": "master-1",
                    "full_name": "Иван Петров",
                    "telegram_user_id": "1001",
                    "is_active": 1,
                    "created_at": "2026-05-25T00:00:00",
                },
            )
            conn.execute(
                text(
                    "INSERT INTO tasks (id, master_id, title, description, status, work_date, created_at) "
                    "VALUES (:id, :master_id, :title, :description, :status, :work_date, :created_at)"
                ),
                {
                    "id": "task-1",
                    "master_id": "master-1",
                    "title": "Замена масла",
                    "description": "ТО",
                    "status": "planned",
                    "work_date": "2026-05-26",
                    "created_at": "2026-05-25T00:00:00",
                },
            )
    finally:
        sync_engine.dispose()

    assert current_revision() == "0001_baseline"
    command.upgrade(config, "head")
    assert current_revision() == head_revision()

    verify_engine = create_engine('sqlite:///./test_migrations_upgrade_path.db')
    try:
        inspector = inspect(verify_engine)
        master_columns = {column['name'] for column in inspector.get_columns('masters')}
        assert 'dismissal_date' in master_columns
        task_columns = {column['name']: column for column in inspector.get_columns('tasks')}
        assert task_columns['master_id']['nullable'] is True

        with verify_engine.connect() as conn:
            master_row = conn.execute(
                text("SELECT id, dismissal_date FROM masters WHERE id = 'master-1'")
            ).mappings().one()
            task_row = conn.execute(
                text("SELECT id, master_id FROM tasks WHERE id = 'task-1'")
            ).mappings().one()

        assert master_row['id'] == 'master-1'
        assert master_row['dismissal_date'] is None
        assert task_row['id'] == 'task-1'
        assert task_row['master_id'] == 'master-1'
    finally:
        verify_engine.dispose()
