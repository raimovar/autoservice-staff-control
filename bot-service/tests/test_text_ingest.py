import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bot as bot_module
from app.backend_client import BackendClient


class DummyBot:
    def __init__(self, username: str = 'service_tracker_bot'):
        self.send_chat_action = AsyncMock()
        self.username = username


class DummyMessage:
    def __init__(self, text: str, chat_id: int = -1003906573788):
        self.text = text
        self.chat_id = chat_id
        self.replies: list[tuple[str, object]] = []
        self.reply_text = AsyncMock(side_effect=self._store_reply)

    async def _store_reply(self, text: str, reply_markup=None):
        self.replies.append((text, reply_markup))


class DummyApplication:
    def __init__(self, backend_client):
        self.bot_data = {'backend_client': backend_client}


class DummyContext:
    def __init__(self, backend_client, bot_username: str = 'service_tracker_bot'):
        self.bot = DummyBot(bot_username)
        self.application = DummyApplication(backend_client)
        self.user_data = {}


@pytest.mark.asyncio
async def test_backend_client_can_ingest_master_message():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            201,
            json={
                'message': 'Работа зафиксирована.',
                'task': {'id': 'task-1', 'title': 'замена масла'},
            },
        )
    )
    client = BackendClient('http://backend.test')
    client._client = httpx.AsyncClient(base_url='http://backend.test', transport=transport)

    payload = await client.ingest_message('1001', 'secret', 'замена масла')

    assert payload['message'] == 'Работа зафиксирована.'
    assert payload['task']['id'] == 'task-1'
    await client.close()


@pytest.mark.asyncio
async def test_unmentioned_free_text_message_is_ignored_in_work_chat(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-secret')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock(return_value={
        'message': 'Работа зафиксирована.',
        'task': {'id': 'task-1', 'title': 'замена масла'},
    }))
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('Клиент 8 (999) 111-22-33, авто A777AA123, замена масла'),
    )

    await bot_module.handle_text_message(update, context)

    backend_client.ingest_message.assert_not_called()
    assert context.bot.send_chat_action.await_count == 0
    assert update.message.replies == []


@pytest.mark.asyncio
async def test_mentioned_free_text_message_is_forwarded_to_ingest(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-secret')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock(return_value={
        'message': 'Работа зафиксирована.',
        'task': {
            'id': 'task-1',
            'title': 'замена масла',
            'vehicle_plate': 'A777AA123',
            'client_phone': '89991112233',
        },
    }))
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot Клиент 8 (999) 111-22-33, авто A777AA123, замена масла'),
    )

    await bot_module.handle_text_message(update, context)

    backend_client.ingest_message.assert_awaited_once_with(
        '1001',
        'telegram-secret',
        'Клиент 8 (999) 111-22-33, авто A777AA123, замена масла',
    )
    assert context.bot.send_chat_action.await_count == 1
    assert update.message.replies
    assert 'Работа зафиксирована.' in update.message.replies[0][0]


@pytest.mark.asyncio
async def test_unmentioned_dashboard_command_is_ignored_in_work_chat(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('мои задачи'),
    )

    show_dashboard = AsyncMock()
    monkeypatch.setattr(bot_module, 'show_dashboard', show_dashboard)

    await bot_module.handle_text_message(update, context)

    show_dashboard.assert_not_awaited()
    backend_client.ingest_message.assert_not_called()
    assert context.bot.send_chat_action.await_count == 0
    assert update.message.replies == []


@pytest.mark.asyncio
async def test_mentioned_dashboard_command_still_uses_dashboard_flow(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot мои задачи'),
    )

    show_dashboard = AsyncMock()
    monkeypatch.setattr(bot_module, 'show_dashboard', show_dashboard)

    await bot_module.handle_text_message(update, context)

    show_dashboard.assert_awaited_once()
    backend_client.ingest_message.assert_not_called()


@pytest.mark.asyncio
async def test_mentioned_itog_keeps_selected_task_flow(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(add_task_completion_note=AsyncMock(return_value={
        'task': {
            'title': 'Stage15 Real TG c01ffd72',
            'description': 'Откройте задачу и отправьте итог для live Telegram проверки',
            'status': 'completed',
        },
        'note': 'Готово полностью',
        'available_statuses': [],
    }))
    context = DummyContext(backend_client)
    context.user_data[bot_module.SELECTED_TASK_KEY] = 'task-123'
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot итог Готово полностью'),
    )

    monkeypatch.setattr(bot_module, 'resolve_backend_identity', AsyncMock(return_value=(backend_client, 'token')))

    await bot_module.handle_text_message(update, context)

    backend_client.add_task_completion_note.assert_awaited_once_with('token', 'task-123', 'Готово полностью')
    assert context.bot.send_chat_action.await_count == 1
    assert update.message.replies
    assert 'Итог сохранён.' in update.message.replies[0][0]
    assert 'Итог: Готово полностью' in update.message.replies[0][0]
