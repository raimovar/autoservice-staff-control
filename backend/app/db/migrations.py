from __future__ import annotations

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.db.models import Base

from app.core.config import get_settings


BASELINE_REVISION = "0001_baseline"


def resolve_migration_root(module_file: Path | None = None) -> Path:
    module_path = (module_file or Path(__file__)).resolve()
    candidates = [module_path.parent, *module_path.parents, Path.cwd().resolve()]
    seen: set[Path] = set()

    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if (candidate / "alembic.ini").exists() and (candidate / "alembic").is_dir():
            return candidate

    raise FileNotFoundError("Could not resolve migration root containing alembic.ini and alembic/")


def project_root() -> Path:
    return resolve_migration_root()


def sync_database_url() -> str:
    return (
        get_settings()
        .sqlalchemy_database_uri.replace("+aiosqlite", "")
        .replace("+asyncpg", "+psycopg")
    )


def alembic_config() -> Config:
    root = project_root()
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    config.set_main_option("sqlalchemy.url", sync_database_url())
    return config


def head_revision() -> str:
    head = ScriptDirectory.from_config(alembic_config()).get_current_head()
    if head is None:
        raise RuntimeError('Alembic head revision is not configured')
    return head


def _existing_domain_tables(inspector) -> set[str]:
    known_tables = set(Base.metadata.tables.keys())
    return {table for table in inspector.get_table_names() if table in known_tables}


def _schema_matches_head(inspector) -> bool:
    table_names = set(inspector.get_table_names())
    required_tables = set(Base.metadata.tables.keys())
    if not required_tables.issubset(table_names):
        return False

    master_columns = {column['name'] for column in inspector.get_columns('masters')}
    if 'dismissal_date' not in master_columns:
        return False

    task_columns = {column['name']: column for column in inspector.get_columns('tasks')}
    master_id_column = task_columns.get('master_id')
    if master_id_column is None:
        return False
    if master_id_column.get('nullable') is not True:
        return False

    return True


def _current_revision_sync() -> str | None:
    engine = create_engine(sync_database_url(), future=True)
    try:
        with engine.connect() as conn:
            inspector = inspect(conn)
            if not inspector.has_table("alembic_version"):
                return None
            result = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
            return result.scalar_one_or_none()
    finally:
        engine.dispose()


async def current_revision_async() -> str | None:
    return await asyncio.to_thread(_current_revision_sync)


async def upgrade_async() -> list[str]:
    return await asyncio.to_thread(upgrade)


def current_revision() -> str | None:
    return _current_revision_sync()


def upgrade() -> list[str]:
    before = _current_revision_sync()
    config = alembic_config()

    if before is None:
        engine = create_engine(sync_database_url(), future=True)
        try:
            with engine.connect() as conn:
                inspector = inspect(conn)
                existing_tables = _existing_domain_tables(inspector)
                schema_matches_head = _schema_matches_head(inspector) if existing_tables else False
        finally:
            engine.dispose()

        if existing_tables:
            if schema_matches_head:
                command.stamp(config, head_revision())
            else:
                command.stamp(config, BASELINE_REVISION)
                command.upgrade(config, "head")
        else:
            command.upgrade(config, "head")
    else:
        command.upgrade(config, "head")

    after = _current_revision_sync()
    if after is None or after == before:
        return []
    return [after]
