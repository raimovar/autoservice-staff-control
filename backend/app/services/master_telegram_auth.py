from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

from jose import JWTError, jwt

from app.core.config import get_settings
from app.domain.master_telegram import MasterTelegramIdentity
from app.services.master_task_store import MasterTaskStore, get_store


class MasterTelegramAuthService:
    def __init__(self, store: MasterTaskStore | None = None) -> None:
        self._settings = get_settings()
        self._store = store or get_store()

    async def authenticate(self, telegram_user_id: str, bot_secret: str) -> MasterTelegramIdentity | None:
        if bot_secret != self._settings.master_telegram_bot_secret:
            return None

        master = await self._store.get_master_by_telegram_user_id(telegram_user_id)
        if master is None or not master.is_active or not master.telegram_user_id:
            return None

        resolved_telegram_user_id = master.telegram_user_id
        if resolved_telegram_user_id is None:
            return None

        return MasterTelegramIdentity(
            master_id=master.id,
            telegram_user_id=resolved_telegram_user_id,
            full_name=master.full_name,
            is_active=master.is_active,
        )

    def create_access_token(self, identity: MasterTelegramIdentity) -> str:
        expire = datetime.now(timezone.utc) + timedelta(minutes=self._settings.master_telegram_auth_minutes)
        payload = {
            'sub': identity.master_id,
            'role': 'master_telegram',
            'telegram_user_id': identity.telegram_user_id,
            'full_name': identity.full_name,
            'exp': expire,
        }
        return jwt.encode(payload, self._settings.auth_secret_key, algorithm=self._settings.auth_algorithm)

    async def get_current_master(self, token: str) -> MasterTelegramIdentity | None:
        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                self._settings.auth_secret_key,
                algorithms=[self._settings.auth_algorithm],
            )
        except JWTError:
            return None

        if payload.get('role') != 'master_telegram':
            return None

        master_id = payload.get('sub')
        telegram_user_id = payload.get('telegram_user_id')
        full_name = payload.get('full_name')
        if not isinstance(master_id, str) or not isinstance(telegram_user_id, str) or not isinstance(full_name, str):
            return None

        master = await self._store.get_master(master_id)
        if master is None or not master.is_active or master.telegram_user_id != telegram_user_id:
            return None

        resolved_telegram_user_id = master.telegram_user_id
        if resolved_telegram_user_id is None:
            return None

        return MasterTelegramIdentity(
            master_id=master.id,
            telegram_user_id=resolved_telegram_user_id,
            full_name=master.full_name,
            is_active=master.is_active,
        )


@lru_cache(maxsize=1)
def get_master_telegram_auth_service() -> MasterTelegramAuthService:
    return MasterTelegramAuthService()
