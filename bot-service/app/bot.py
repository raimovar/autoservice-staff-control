from __future__ import annotations

import io
import logging
from typing import Any

import httpx
from openai import AsyncOpenAI
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.backend_client import BackendClient
from app.config import get_bot_service_settings
from app.formatters import format_dashboard, format_status_update, format_task_context, format_task_status_card
from app.keyboards import dashboard_keyboard, status_updated_keyboard, task_context_keyboard

logger = logging.getLogger(__name__)

TOKEN_CACHE_KEY = 'master_access_token'
SELECTED_TASK_KEY = 'selected_task_id'


async def transcribe_voice_bytes(voice_bytes: bytes, *, filename: str = 'voice.ogg') -> str:
    settings = get_bot_service_settings()
    if not settings.openai_api_key:
        raise RuntimeError('OPENAI_API_KEY is not configured')

    audio_file = io.BytesIO(voice_bytes)
    audio_file.name = filename

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    try:
        response = await client.audio.transcriptions.create(
            model=settings.openai_transcription_model,
            file=audio_file,
        )
    finally:
        await client.close()
    text = getattr(response, 'text', '') or ''
    return text.strip()


async def ingest_master_update(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
) -> dict[str, Any] | None:
    settings = get_bot_service_settings()
    user = update.effective_user
    if user is None:
        await send_feedback(update, 'Не удалось определить Telegram пользователя.')
        return None

    backend = context.application.bot_data.setdefault('backend_client', BackendClient(settings.backend_base_url))
    try:
        return await backend.ingest_message(str(user.id), settings.master_telegram_bot_secret, text)
    except httpx.HTTPStatusError as error:
        logger.warning('Backend ingest HTTP error: %s', error)
        status_code = error.response.status_code
        if status_code in {401, 403}:
            reply = 'Нет доступа к данным мастера. Проверьте привязку Telegram в системе.'
        elif status_code == 404:
            reply = 'Данные не найдены. Возможно, мастер ещё не привязан.'
        else:
            reply = 'Backend временно недоступен. Повторите ещё раз.'
        await send_feedback(update, reply)
        return None
    except httpx.HTTPError as error:
        logger.warning('Backend ingest transport error: %s', error)
        await send_feedback(update, 'Не удалось связаться с backend. Повторите ещё раз.')
        return None
    except Exception as error:  # pragma: no cover
        logger.exception('Unexpected bot ingest error: %s', error)
        await send_feedback(update, 'Произошла внутренняя ошибка. Попробуйте ещё раз.')
        return None


def format_ingest_reply(payload: dict[str, Any], *, default_message: str, transcript: str | None = None) -> str:
    task = payload.get('task', {})
    reply_lines = [payload.get('message', default_message)]
    if transcript:
        reply_lines.append(f'Текст: {transcript}')
    if task.get('title'):
        reply_lines.append(f"Задача: {task['title']}")
    if task.get('vehicle_plate'):
        reply_lines.append(f"Авто: {task['vehicle_plate']}")
    if task.get('client_phone'):
        reply_lines.append(f"Телефон: {task['client_phone']}")
    return '\n'.join(reply_lines)


async def ensure_work_chat(update: Update) -> bool:
    settings = get_bot_service_settings()
    chat = update.effective_chat
    if chat is None:
        return False
    return str(chat.id) == str(settings.telegram_work_chat_id)


async def reply_wrong_chat(update: Update) -> None:
    if update.callback_query is not None:
        await update.callback_query.answer('Этот бот работает только в рабочем чате автосервиса.', show_alert=True)
        return
    if update.message is not None:
        await update.message.reply_text('Этот бот работает только в рабочем чате автосервиса.')


async def resolve_backend_identity(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    force_refresh: bool = False,
) -> tuple[BackendClient, str] | None:
    settings = get_bot_service_settings()
    user = update.effective_user
    if user is None:
        return None

    backend = context.application.bot_data.setdefault('backend_client', BackendClient(settings.backend_base_url))
    user_data = get_user_data(context)
    if force_refresh:
        user_data.pop(TOKEN_CACHE_KEY, None)

    access_token = user_data.get(TOKEN_CACHE_KEY)
    if access_token:
        return backend, access_token

    response = await backend.auth_master(str(user.id), settings.master_telegram_bot_secret)
    access_token = response['access_token']
    user_data[TOKEN_CACHE_KEY] = access_token
    return backend, access_token


async def call_backend_with_reauth(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    action,
):
    identity = await resolve_backend_identity(update, context)
    if identity is None:
        raise RuntimeError('Не удалось определить пользователя Telegram')
    backend, access_token = identity
    try:
        return await action(backend, access_token)
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 401:
            identity = await resolve_backend_identity(update, context, force_refresh=True)
            if identity is None:
                raise
            backend, access_token = identity
            return await action(backend, access_token)
        raise


async def safe_backend_call(update: Update, context: ContextTypes.DEFAULT_TYPE, action):
    try:
        return await call_backend_with_reauth(update, context, action)
    except httpx.HTTPStatusError as error:
        logger.warning('Backend HTTP error: %s', error)
        status_code = error.response.status_code
        if status_code in {401, 403}:
            message = 'Нет доступа к данным мастера. Проверьте привязку Telegram в системе.'
        elif status_code == 400:
            detail = ''
            try:
                detail = error.response.json().get('detail', '')
            except Exception:
                detail = ''
            if detail.startswith('Invalid task status transition:'):
                message = 'Переход статуса недопустим для этой задачи.'
            elif detail == 'Completion note can only be added to completed tasks':
                message = 'Итог можно добавить только после перевода задачи в статус «Выполнено».'
            else:
                message = 'Запрос отклонён backend. Проверьте данные и повторите ещё раз.'
        elif status_code == 404:
            message = 'Данные не найдены. Возможно, мастер или задача ещё не привязаны.'
        else:
            message = 'Backend временно недоступен. Повторите ещё раз.'
        await send_feedback(update, message)
        return None
    except httpx.HTTPError as error:
        logger.warning('Backend transport error: %s', error)
        await send_feedback(update, 'Не удалось связаться с backend. Повторите ещё раз.')
        return None
    except Exception as error:  # pragma: no cover
        logger.exception('Unexpected bot error: %s', error)
        await send_feedback(update, 'Произошла внутренняя ошибка. Попробуйте ещё раз.')
        return None


async def send_feedback(update: Update, text: str) -> None:
    if update.callback_query is not None:
        await update.callback_query.answer(text, show_alert=True)
        return
    if update.message is not None:
        await update.message.reply_text(text)


def strip_direct_mention(raw_text: str, bot_username: str | None) -> str | None:
    text = raw_text.strip()
    if not text:
        return None
    if not bot_username:
        return None

    mention = f'@{bot_username}'.lower()
    lowered = text.lower()
    if lowered == mention:
        return ''
    if lowered.startswith(f'{mention} '):
        return text[len(mention):].strip()
    return None


def get_user_data(context: ContextTypes.DEFAULT_TYPE) -> dict[str, Any]:
    if context.user_data is None:
        return {}
    return context.user_data


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    if not await ensure_work_chat(update):
        await reply_wrong_chat(update)
        return
    await update.message.reply_text('Бот мастера автосервиса готов. Напишите: мои задачи')


async def show_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_work_chat(update):
        await reply_wrong_chat(update)
        return

    payload = await safe_backend_call(
        update,
        context,
        lambda backend, access_token: backend.get_dashboard(access_token),
    )
    if payload is None:
        return

    text = format_dashboard(payload)
    keyboard = dashboard_keyboard(payload['tasks'])
    if update.callback_query is not None:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text=text, reply_markup=keyboard)
        return
    if update.message is not None:
        await update.message.reply_text(text, reply_markup=keyboard)


async def show_task_context(update: Update, context: ContextTypes.DEFAULT_TYPE, task_id: str) -> None:
    if update.callback_query is None:
        return
    if not await ensure_work_chat(update):
        await reply_wrong_chat(update)
        return

    payload = await safe_backend_call(
        update,
        context,
        lambda backend, access_token: backend.get_task_context(access_token, task_id),
    )
    if payload is None:
        return

    get_user_data(context)[SELECTED_TASK_KEY] = task_id
    await update.callback_query.answer()
    await update.callback_query.edit_message_text(
        text=format_task_context(payload),
        reply_markup=task_context_keyboard(task_id, payload.get('available_statuses')),
    )


async def update_selected_task_status(update: Update, context: ContextTypes.DEFAULT_TYPE, task_id: str, status: str) -> None:
    if update.callback_query is None:
        return
    if not await ensure_work_chat(update):
        await reply_wrong_chat(update)
        return

    payload = await safe_backend_call(
        update,
        context,
        lambda backend, access_token: backend.update_task_status(access_token, task_id, status),
    )
    if payload is None:
        return

    await update.callback_query.answer('Статус обновлён')
    await update.callback_query.edit_message_text(
        text=format_task_status_card(payload),
        reply_markup=status_updated_keyboard(task_id, payload.get('available_statuses')),
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None or query.data is None:
        return
    if query.data.startswith('task:'):
        await show_task_context(update, context, query.data.split(':', 1)[1])
        return
    if query.data.startswith('status:'):
        _, task_id, status = query.data.split(':', 2)
        await update_selected_task_status(update, context, task_id, status)
        return
    if query.data == 'dashboard':
        await show_dashboard(update, context)


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None or not message.text:
        return
    if not await ensure_work_chat(update):
        await reply_wrong_chat(update)
        return

    raw_text = message.text.strip()
    logger.info(
        'Incoming Telegram text: user_id=%s chat_id=%s text=%r',
        getattr(update.effective_user, 'id', None),
        getattr(update.effective_chat, 'id', None),
        raw_text,
    )

    normalized_text = strip_direct_mention(raw_text, getattr(context.bot, 'username', None))
    if normalized_text is None:
        logger.info('Ignoring unmentioned Telegram text in work chat: %r', raw_text)
        return

    text = normalized_text.lower()
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    if text in {'мои задачи', '/tasks', 'задачи'}:
        await show_dashboard(update, context)
        return

    if text == 'коммент' or text.startswith('коммент '):
        selected_task_id = get_user_data(context).get(SELECTED_TASK_KEY)
        if not selected_task_id:
            await message.reply_text('Сначала откройте задачу из списка, затем отправьте комментарий командой: коммент ...')
            return

        comment = normalized_text[len('коммент'):].strip()
        if not comment:
            await message.reply_text('Комментарий пустой. После слова "коммент" добавьте текст сообщения.')
            return

        payload = await safe_backend_call(
            update,
            context,
            lambda backend, access_token: backend.add_task_comment(access_token, selected_task_id, comment),
        )
        if payload is None:
            return

        task = payload.get('task', {})
        reply_lines = [f"Комментарий добавлен: {payload.get('comment', comment)}"]
        if task.get('title'):
            reply_lines.append(f"Задача: {task['title']}")
        await message.reply_text('\n'.join(reply_lines))
        return

    if text == 'итог' or text.startswith('итог '):
        selected_task_id = get_user_data(context).get(SELECTED_TASK_KEY)
        if not selected_task_id:
            await message.reply_text('Сначала откройте задачу из списка, затем отправьте итог командой: итог ...')
            return

        note = normalized_text[len('итог'):].strip()
        if not note:
            await message.reply_text('Итог пустой. После слова "итог" добавьте текст сообщения.')
            return

        payload = await safe_backend_call(
            update,
            context,
            lambda backend, access_token: backend.add_task_completion_note(access_token, selected_task_id, note),
        )
        if payload is None:
            return

        await message.reply_text(format_task_status_card(payload, header='Итог сохранён.'))
        return

    payload = await ingest_master_update(update, context, normalized_text)
    if payload is None:
        return

    await message.reply_text(format_ingest_reply(payload, default_message='Работа зафиксирована.'))


async def handle_voice_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:
        return
    if not await ensure_work_chat(update):
        await reply_wrong_chat(update)
        return

    settings = get_bot_service_settings()
    if not settings.openai_api_key:
        await message.reply_text('Распознавание голоса не настроено: отсутствует OPENAI_API_KEY.')
        return

    raw_caption = getattr(message, 'caption', '') or ''
    normalized_caption = strip_direct_mention(raw_caption, getattr(context.bot, 'username', None))
    if normalized_caption is None:
        logger.info('Ignoring unmentioned Telegram voice in work chat: chat_id=%s', getattr(update.effective_chat, 'id', None))
        return

    voice = message.voice
    if voice is None:
        await message.reply_text('Не удалось обработать голосовое сообщение. Попробуйте ещё раз.')
        return

    voice_duration = int(getattr(voice, 'duration', 0) or 0)
    if voice_duration > settings.voice_max_duration_seconds:
        await message.reply_text(
            f'Голосовое слишком длинное. Отправьте запись короче {settings.voice_max_duration_seconds} секунд или напишите текстом.'
        )
        return

    voice_file_size = int(getattr(voice, 'file_size', 0) or 0)
    if voice_file_size > settings.voice_max_file_size_bytes:
        await message.reply_text('Голосовое слишком большое. Отправьте более короткую запись или напишите текстом.')
        return

    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.RECORD_VOICE)
    try:
        telegram_file = await context.bot.get_file(voice.file_id)
        buffer = io.BytesIO()
        await telegram_file.download_to_memory(buffer)
        voice_bytes = buffer.getvalue()
        if len(voice_bytes) > settings.voice_max_file_size_bytes:
            await message.reply_text('Голосовое слишком большое. Отправьте более короткую запись или напишите текстом.')
            return
        transcript = (await transcribe_voice_bytes(voice_bytes, filename=f'{voice.file_id}.ogg')).strip()
    except Exception as error:  # pragma: no cover
        logger.exception('Voice transcription error: %s', error)
        await message.reply_text('Не удалось распознать голосовое сообщение. Попробуйте ещё раз позже или отправьте текстом.')
        return

    if not transcript:
        await message.reply_text('Не удалось распознать голосовое сообщение. Попробуйте говорить чётче или отправьте текстом.')
        return

    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    payload = await ingest_master_update(update, context, transcript)
    if payload is None:
        return

    await message.reply_text(format_ingest_reply(payload, default_message='Голосовой апдейт зафиксирован.', transcript=transcript))


async def on_shutdown(application: Application) -> None:
    backend = application.bot_data.get('backend_client')
    if backend is not None:
        await backend.close()


def build_application() -> Application:
    settings = get_bot_service_settings()
    if not settings.bot_token:
        raise RuntimeError('BOT_TOKEN is not configured for bot-service')
    if not settings.master_telegram_bot_secret:
        raise RuntimeError('MASTER_TELEGRAM_BOT_SECRET is not configured for bot-service')

    application = Application.builder().token(settings.bot_token).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('tasks', show_dashboard))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.VOICE, handle_voice_message))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
    application.post_shutdown = on_shutdown
    return application


def main() -> None:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    application = build_application()
    logger.info('Starting bot-service in scaffold mode')
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
