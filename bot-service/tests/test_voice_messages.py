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


class DummyVoice:
    def __init__(self, file_id: str = 'voice-file-id', duration: int = 5, file_size: int = 1024):
        self.file_id = file_id
        self.duration = duration
        self.file_size = file_size


class DummyFile:
    def __init__(self, payload: bytes = b'ogg-bytes'):
        self.payload = payload
        self.download_to_memory = AsyncMock(side_effect=self._download)

    async def _download(self, buffer):
        buffer.write(self.payload)


class DummyMessage:
    def __init__(self, chat_id: int = -1003906573788, voice: DummyVoice | None = None, caption: str | None = '@service_tracker_bot'):
        self.chat_id = chat_id
        self.voice = voice or DummyVoice()
        self.caption = caption
        self.replies: list[tuple[str, object]] = []
        self.reply_text = AsyncMock(side_effect=self._store_reply)

    async def _store_reply(self, text: str, reply_markup=None):
        self.replies.append((text, reply_markup))


class DummyApplication:
    def __init__(self, backend_client):
        self.bot_data = {'backend_client': backend_client}


class DummyContext:
    def __init__(self, backend_client, telegram_file: DummyFile | None = None):
        self.bot = DummyBot()
        self.application = DummyApplication(backend_client)
        self.bot.get_file = AsyncMock(return_value=telegram_file or DummyFile())
        self.user_data = {}


@pytest.mark.asyncio
async def test_backend_client_can_ingest_master_voice_transcript_via_text_endpoint():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            201,
            json={
                'message': 'Голосовой апдейт зафиксирован.',
                'task': {'id': 'task-voice-1', 'title': 'Диагностика кондиционера'},
            },
        )
    )
    client = BackendClient('http://backend.test')
    client._client = httpx.AsyncClient(base_url='http://backend.test', transport=transport)

    payload = await client.ingest_message('1001', 'secret', 'Расшифровка голоса')

    assert payload['message'] == 'Голосовой апдейт зафиксирован.'
    assert payload['task']['id'] == 'task-voice-1'
    await client.close()


@pytest.mark.asyncio
async def test_voice_message_is_transcribed_and_forwarded_to_backend(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-secret')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock(return_value={
        'message': 'Голосовой апдейт зафиксирован.',
        'task': {
            'id': 'task-voice-1',
            'title': 'Диагностика кондиционера',
            'vehicle_plate': 'A777AA123',
            'client_phone': '89991112233',
        },
    }))
    context = DummyContext(backend_client, telegram_file=DummyFile(b'voice-bytes'))
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(),
    )

    transcriber = AsyncMock(return_value='Клиент ждёт, диагностика кондиционера завершена')
    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', transcriber)

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    context.bot.send_chat_action.assert_any_await(chat_id=-1003906573788, action=bot_module.ChatAction.RECORD_VOICE)
    context.bot.send_chat_action.assert_any_await(chat_id=-1003906573788, action=bot_module.ChatAction.TYPING)
    context.bot.get_file.assert_awaited_once_with('voice-file-id')
    transcriber.assert_awaited_once()
    backend_client.ingest_message.assert_awaited_once_with(
        '1001',
        'telegram-secret',
        'Клиент ждёт, диагностика кондиционера завершена',
    )
    assert update.message.replies
    assert 'Голосовой апдейт зафиксирован.' in update.message.replies[0][0]
    assert 'Текст: Клиент ждёт, диагностика кондиционера завершена' in update.message.replies[0][0]


@pytest.mark.asyncio
async def test_voice_message_without_openai_key_returns_configuration_hint(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(),
    )

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    backend_client.ingest_message.assert_not_called()
    assert update.message.replies == [('Распознавание голоса не настроено: отсутствует OPENAI_API_KEY.', None)]


@pytest.mark.asyncio
async def test_unmentioned_voice_message_is_ignored_in_work_chat(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(caption=None),
    )

    transcriber = AsyncMock(return_value='Не должен вызываться')
    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', transcriber)

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    context.bot.get_file.assert_not_awaited()
    transcriber.assert_not_awaited()
    backend_client.ingest_message.assert_not_called()
    assert update.message.replies == []


@pytest.mark.asyncio
async def test_voice_message_longer_than_limit_is_rejected_before_transcription(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    monkeypatch.setenv('VOICE_MAX_DURATION_SECONDS', '30')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(voice=DummyVoice(duration=45)),
    )

    transcriber = AsyncMock(return_value='Не должен вызываться')
    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', transcriber)

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    context.bot.get_file.assert_not_awaited()
    transcriber.assert_not_awaited()
    backend_client.ingest_message.assert_not_called()
    assert update.message.replies == [('Голосовое слишком длинное. Отправьте запись короче 30 секунд или напишите текстом.', None)]


@pytest.mark.asyncio
async def test_voice_message_larger_than_limit_is_rejected_before_transcription(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    monkeypatch.setenv('VOICE_MAX_FILE_SIZE_BYTES', '2048')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(voice=DummyVoice(file_size=4096)),
    )

    transcriber = AsyncMock(return_value='Не должен вызываться')
    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', transcriber)

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    context.bot.get_file.assert_not_awaited()
    transcriber.assert_not_awaited()
    backend_client.ingest_message.assert_not_called()
    assert update.message.replies == [('Голосовое слишком большое. Отправьте более короткую запись или напишите текстом.', None)]


@pytest.mark.asyncio
async def test_voice_message_with_missing_metadata_but_large_payload_is_rejected_after_download(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    monkeypatch.setenv('VOICE_MAX_FILE_SIZE_BYTES', '2048')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client, telegram_file=DummyFile(b'x' * 4096))
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(voice=DummyVoice(file_size=0)),
    )

    transcriber = AsyncMock(return_value='Не должен вызываться')
    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', transcriber)

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    context.bot.get_file.assert_awaited_once_with('voice-file-id')
    transcriber.assert_not_awaited()
    backend_client.ingest_message.assert_not_called()
    assert update.message.replies == [('Голосовое слишком большое. Отправьте более короткую запись или напишите текстом.', None)]


@pytest.mark.asyncio
async def test_voice_message_with_empty_transcription_returns_retry_hint(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    bot_module.get_bot_service_settings.cache_clear()

    backend_client = SimpleNamespace(ingest_message=AsyncMock())
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(),
    )

    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', AsyncMock(return_value='   '))

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    backend_client.ingest_message.assert_not_called()
    assert update.message.replies == [('Не удалось распознать голосовое сообщение. Попробуйте говорить чётче или отправьте текстом.', None)]


@pytest.mark.asyncio
async def test_voice_message_backend_http_error_returns_master_binding_hint(monkeypatch):
    monkeypatch.setenv('TELEGRAM_WORK_CHAT_ID', '-1003906573788')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-secret')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-openai-key')
    bot_module.get_bot_service_settings.cache_clear()

    error = httpx.HTTPStatusError('forbidden', request=httpx.Request('POST', 'http://backend.test/api/v1/master-telegram/messages'), response=httpx.Response(403, request=httpx.Request('POST', 'http://backend.test/api/v1/master-telegram/messages')))
    backend_client = SimpleNamespace(ingest_message=AsyncMock(side_effect=error))
    context = DummyContext(backend_client)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=-1003906573788),
        effective_user=SimpleNamespace(id=1001),
        callback_query=None,
        message=DummyMessage(),
    )

    monkeypatch.setattr(bot_module, 'transcribe_voice_bytes', AsyncMock(return_value='Готово'))

    await bot_module.handle_voice_message(update, context)  # type: ignore[arg-type]

    backend_client.ingest_message.assert_awaited_once()
    assert update.message.replies == [('Нет доступа к данным мастера. Проверьте привязку Telegram в системе.', None)]
