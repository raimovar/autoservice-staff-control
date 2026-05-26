import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bot as bot_module


class DummyCallbackQuery:
    def __init__(self, data: str):
        self.data = data
        self.answers: list[tuple[str | None, bool]] = []
        self.edits: list[tuple[str, object]] = []
        self.answer = AsyncMock(side_effect=self._store_answer)
        self.edit_message_text = AsyncMock(side_effect=self._store_edit)

    async def _store_answer(self, text: str | None = None, show_alert: bool = False):
        self.answers.append((text, show_alert))

    async def _store_edit(self, text: str, reply_markup=None):
        self.edits.append((text, reply_markup))


class DummyApplication:
    def __init__(self, backend_client):
        self.bot_data = {'backend_client': backend_client}


class DummyContext:
    def __init__(self, backend_client):
        self.application = DummyApplication(backend_client)
        self.user_data = {bot_module.TOKEN_CACHE_KEY: 'cached-token'}


@pytest.mark.asyncio
async def test_status_callback_updates_task_and_refreshes_task_card(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(
        update_task_status=AsyncMock(
            return_value={
                'task': {
                    'id': 'task-1',
                    'title': 'Замена масла',
                    'description': 'ТО',
                    'status': 'in_progress',
                },
                'available_statuses': ['completed'],
            }
        )
    )
    context = DummyContext(backend_client)
    query = DummyCallbackQuery('status:task-1:in_progress')
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=query,
        message=None,
    )

    await bot_module.handle_callback(update, context)

    backend_client.update_task_status.assert_awaited_once_with('cached-token', 'task-1', 'in_progress')
    assert query.answers == [('Статус обновлён', False)]
    assert query.edits
    assert 'Замена масла' in query.edits[0][0]
    assert 'В работе' in query.edits[0][0]


@pytest.mark.asyncio
async def test_status_callback_shows_backend_validation_error(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    class DummyResponse:
        status_code = 400

        def json(self):
            return {'detail': 'Invalid task status transition: planned -> completed'}

    import httpx
    error = httpx.HTTPStatusError('bad request', request=SimpleNamespace(), response=DummyResponse())

    backend_client = SimpleNamespace(update_task_status=AsyncMock(side_effect=error))
    context = DummyContext(backend_client)
    query = DummyCallbackQuery('status:task-1:completed')
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=query,
        message=None,
    )

    await bot_module.handle_callback(update, context)

    backend_client.update_task_status.assert_awaited_once_with('cached-token', 'task-1', 'completed')
    assert query.answers == [('Переход статуса недопустим для этой задачи.', True)]
    assert query.edits == []
