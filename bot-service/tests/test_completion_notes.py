import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bot as bot_module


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
    def __init__(self, backend_client):
        self.bot = DummyBot()
        self.application = DummyApplication(backend_client)
        self.user_data = {
            bot_module.TOKEN_CACHE_KEY: 'cached-token',
            bot_module.SELECTED_TASK_KEY: 'task-1',
        }


@pytest.mark.asyncio
async def test_completion_note_command_replies_with_refreshed_task_card_including_note(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(
        add_task_completion_note=AsyncMock(
            return_value={
                'task': {
                    'id': 'task-1',
                    'title': 'Финальная сборка',
                    'description': 'Проверить и выдать авто',
                    'status': 'completed',
                },
                'available_statuses': [],
                'note': 'Авто выдано клиенту, рекомендации переданы.',
            }
        )
    )
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot итог Авто выдано клиенту, рекомендации переданы.'),
    )

    await bot_module.handle_text_message(update, context)

    backend_client.add_task_completion_note.assert_awaited_once_with(
        'cached-token',
        'task-1',
        'Авто выдано клиенту, рекомендации переданы.',
    )
    assert update.message.replies
    assert update.message.replies[0][0] == (
        'Итог сохранён.\n'
        'Задача: Финальная сборка\n'
        'Статус: Выполнено\n'
        'Описание: Проверить и выдать авто\n'
        'Итог: Авто выдано клиенту, рекомендации переданы.'
    )


@pytest.mark.asyncio
async def test_completion_note_command_shows_backend_validation_error(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    class DummyResponse:
        status_code = 400

        def json(self):
            return {'detail': 'Completion note can only be added to completed tasks'}

    error = httpx.HTTPStatusError('bad request', request=SimpleNamespace(), response=DummyResponse())

    backend_client = SimpleNamespace(add_task_completion_note=AsyncMock(side_effect=error))
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot итог Работа завершена'),
    )

    await bot_module.handle_text_message(update, context)

    backend_client.add_task_completion_note.assert_awaited_once_with('cached-token', 'task-1', 'Работа завершена')
    assert update.message.replies == [('Итог можно добавить только после перевода задачи в статус «Выполнено».', None)]
