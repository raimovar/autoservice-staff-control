from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="Autoservice Staff Control API", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=True, alias="DEBUG")
    api_prefix: str = Field(default="/api/v1", alias="API_PREFIX")
    cors_allow_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000", alias="CORS_ALLOW_ORIGINS")

    postgres_db: str = Field(default="autoservice", alias="POSTGRES_DB")
    postgres_user: str = Field(default="autoservice", alias="POSTGRES_USER")
    postgres_password: str = Field(default="autoservice", alias="POSTGRES_PASSWORD")
    postgres_host: str = Field(default="postgres", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    database_url: str | None = Field(default=None, alias="DATABASE_URL")

    admin_login: str = Field(alias="ADMIN_LOGIN")
    admin_password: str = Field(alias="ADMIN_PASSWORD")
    admin_full_name: str = Field(default="Главный администратор", alias="ADMIN_FULL_NAME")
    auth_secret_key: str = Field(alias="AUTH_SECRET_KEY")
    auth_algorithm: str = Field(default="HS256", alias="AUTH_ALGORITHM")
    auth_access_token_minutes: int = Field(default=60 * 12, alias="AUTH_ACCESS_TOKEN_MINUTES")
    master_telegram_bot_secret: str = Field(alias="MASTER_TELEGRAM_BOT_SECRET")
    master_telegram_auth_minutes: int = Field(default=60, alias="MASTER_TELEGRAM_AUTH_MINUTES")

    model_config = SettingsConfigDict(
        env_file=(".env", "docker/.env", "../docker/.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def normalize_and_validate(self) -> "Settings":
        if self.database_url is not None and not self.database_url.strip():
            self.database_url = None

        invalid_passwords = {"", "admin123", "change-me", "replace-me", "__GENERATE_ME__"}
        invalid_secrets = {"", "change-me-secret-key", "change-me", "replace-me", "__GENERATE_ME__"}
        invalid_logins = {"", "__GENERATE_ME__"}

        if self.admin_login.strip() in invalid_logins:
            raise ValueError("ADMIN_LOGIN must be explicitly configured")
        if self.admin_password.strip() in invalid_passwords:
            raise ValueError("ADMIN_PASSWORD must be explicitly configured and not use insecure defaults")
        if self.auth_secret_key.strip() in invalid_secrets:
            raise ValueError("AUTH_SECRET_KEY must be explicitly configured and not use insecure defaults")
        if self.master_telegram_bot_secret.strip() in invalid_secrets:
            raise ValueError("MASTER_TELEGRAM_BOT_SECRET must be explicitly configured and not use insecure defaults")
        return self

    @property
    def sqlalchemy_database_uri(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def allowed_origins(self) -> list[str]:
        value = self.cors_allow_origins.strip()
        return [item.strip() for item in value.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
