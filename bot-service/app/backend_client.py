from __future__ import annotations

from typing import Any

import httpx


class BackendClient:
    def __init__(self, base_url: str) -> None:
        self._client = httpx.AsyncClient(base_url=base_url.rstrip('/'), timeout=15.0)

    async def close(self) -> None:
        await self._client.aclose()

    async def auth_master(self, telegram_user_id: str, bot_secret: str) -> dict[str, Any]:
        response = await self._client.post(
            '/api/v1/master-telegram/auth',
            json={'telegram_user_id': telegram_user_id, 'bot_secret': bot_secret},
        )
        response.raise_for_status()
        return response.json()

    async def ingest_message(self, telegram_user_id: str, bot_secret: str, text: str) -> dict[str, Any]:
        response = await self._client.post(
            '/api/v1/master-telegram/messages',
            json={'telegram_user_id': telegram_user_id, 'bot_secret': bot_secret, 'text': text},
        )
        response.raise_for_status()
        return response.json()

    async def get_dashboard(self, access_token: str) -> dict[str, Any]:
        response = await self._client.get(
            '/api/v1/master-telegram/dashboard',
            headers={'Authorization': f'Bearer {access_token}'},
        )
        response.raise_for_status()
        return response.json()

    async def get_task_context(self, access_token: str, task_id: str) -> dict[str, Any]:
        response = await self._client.get(
            f'/api/v1/master-telegram/tasks/{task_id}/context',
            headers={'Authorization': f'Bearer {access_token}'},
        )
        response.raise_for_status()
        return response.json()

    async def update_task_status(self, access_token: str, task_id: str, status: str) -> dict[str, Any]:
        response = await self._client.patch(
            f'/api/v1/master-telegram/tasks/{task_id}',
            headers={'Authorization': f'Bearer {access_token}'},
            json={'status': status},
        )
        response.raise_for_status()
        return response.json()

    async def add_task_comment(self, access_token: str, task_id: str, comment: str) -> dict[str, Any]:
        response = await self._client.post(
            f'/api/v1/master-telegram/tasks/{task_id}/comments',
            headers={'Authorization': f'Bearer {access_token}'},
            json={'comment': comment},
        )
        response.raise_for_status()
        return response.json()

    async def add_task_completion_note(self, access_token: str, task_id: str, note: str) -> dict[str, Any]:
        response = await self._client.post(
            f'/api/v1/master-telegram/tasks/{task_id}/completion-note',
            headers={'Authorization': f'Bearer {access_token}'},
            json={'note': note},
        )
        response.raise_for_status()
        return response.json()
