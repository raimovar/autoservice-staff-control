import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bot as bot_module


class DummyBot:
    def __init__(self, username: str = 'service_tracker_bot'):
        self.send_chat_action = AsyncMock()
        self.username = username


class DummyMessage:
    def __init__(self, text: str = '', chat_id: int = -1003906573788):
        self.text = text
        self.chat_id = chat_id
        self.replies: list[tuple[str, object]] = []
        self.reply_text = AsyncMock(side_effect=self._store_reply)

    async def _store_reply(self, text: str, reply_markup=None):
        self.replies.append((text, reply_markup))


class DummyCallbackQuery:
    def __init__(self, data: str, chat_id: int = -1003906573788):
        self.data = data
        self.message = SimpleNamespace(chat_id=chat_id)
        self.answers: list[tuple[str | None, bool]] = []
        self.edits: list[tuple[str, object]] = []

    async def answer(self, text: str | None = None, show_alert: bool = False):
        self.answers.append((text, show_alert))

    async def edit_message_text(self, text: str, reply_markup=None):
        self.edits.append((text, reply_markup))


class DummyApplication:
    def __init__(self, backend_client):
        self.bot_data = {'backend_client': backend_client}


class DummyContext:
    def __init__(self, backend_client, bot_username: str = 'service_tracker_bot'):
        self.bot = DummyBot(bot_username)
        self.application = DummyApplication(backend_client)
        self.user_data = {'master_access_token': 'token-123'}


@pytest.mark.asyncio
async def test_comment_command_adds_comment_to_selected_task(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(
        add_task_comment=AsyncMock(
            return_value={
                'task': {'id': 'task-1', 'title': 'Замена масла', 'status': 'in_progress'},
                'comment': 'Начал работу, жду фильтр',
            }
        ),
        ingest_message=AsyncMock(),
    )
    context = DummyContext(backend_client)
    context.user_data['selected_task_id'] = 'task-1'
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot коммент Начал работу, жду фильтр'),
    )

    await bot_module.handle_text_message(update, context)  # type: ignore[arg-type]

    backend_client.add_task_comment.assert_awaited_once_with('token-123', 'task-1', 'Начал работу, жду фильтр')
    assert update.message.replies
    assert 'Комментарий добавлен' in update.message.replies[0][0]


@pytest.mark.asyncio
async def test_comment_command_without_selected_task_returns_hint(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(add_task_comment=AsyncMock(), ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    context.user_data.pop('selected_task_id', None)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot коммент Нужна запчасть'),
    )

    await bot_module.handle_text_message(update, context)  # type: ignore[arg-type]

    backend_client.add_task_comment.assert_not_called()
    assert update.message.replies
    assert 'Сначала откройте задачу' in update.message.replies[0][0]


@pytest.mark.asyncio
async def test_exact_comment_command_without_text_returns_validation_and_skips_ingest(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(add_task_comment=AsyncMock(), ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    context.user_data['selected_task_id'] = 'task-1'
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage('@service_tracker_bot коммент'),
    )

    await bot_module.handle_text_message(update, context)  # type: ignore[arg-type]

    backend_client.add_task_comment.assert_not_called()
    backend_client.ingest_message.assert_not_called()
    assert update.message.replies
    assert 'Комментарий пустой' in update.message.replies[0][0]


@pytest.mark.asyncio
async def test_opening_task_context_sets_selected_task(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(
        get_task_context=AsyncMock(
            return_value={
                'task': {'id': 'task-55', 'title': 'Диагностика', 'description': 'Проверка', 'status': 'planned'},
                'customer': None,
                'vehicle': None,
                'customer_history': {'completed_tasks': []},
                'vehicle_history': {'completed_tasks': []},
            }
        )
    )
    context = DummyContext(backend_client)
    callback_query = DummyCallbackQuery('task:task-55')
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=callback_query,
        message=None,
    )

    await bot_module.show_task_context(update, context, 'task-55')  # type: ignore[arg-type]

    assert context.user_data['selected_task_id'] == 'task-55'
    assert callback_query.edits
