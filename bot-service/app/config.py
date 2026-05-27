from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class BotServiceSettings(BaseSettings):
    backend_base_url: str = Field(default='http://backend:8000', alias='BACKEND_BASE_URL')
    bot_token: str = Field(default='', alias='BOT_TOKEN')
    bot_mode: str = Field(default='scaffold', alias='BOT_MODE')
    telegram_work_chat_id: str = Field(default='-1003906573788', alias='TELEGRAM_WORK_CHAT_ID')
    master_telegram_bot_secret: str = Field(default='', alias='MASTER_TELEGRAM_BOT_SECRET')
    openai_api_key: Optional[str] = Field(default=None, alias='OPENAI_API_KEY')
    openai_transcription_model: str = Field(default='gpt-4o-mini-transcribe', alias='OPENAI_TRANSCRIPTION_MODEL')
    voice_max_duration_seconds: int = Field(default=30, alias='VOICE_MAX_DURATION_SECONDS')
    voice_max_file_size_bytes: int = Field(default=1_500_000, alias='VOICE_MAX_FILE_SIZE_BYTES')

    model_config = SettingsConfigDict(
        env_file=(".env", "docker/.env"),
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
    )


@lru_cache(maxsize=1)
def get_bot_service_settings() -> BotServiceSettings:
    return BotServiceSettings()
