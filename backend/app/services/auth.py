from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import hmac

from jose import JWTError, jwt

from app.core.config import get_settings
from app.domain.admin import AdminProfile


class AuthService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _build_admin(self) -> AdminProfile:
        return AdminProfile(
            login=self.settings.admin_login,
            full_name=self.settings.admin_full_name,
        )

    def authenticate(self, login: str, password: str) -> AdminProfile | None:
        if login != self.settings.admin_login:
            return None
        if not self.verify_password(password, self.settings.admin_password):
            return None
        return self._build_admin()

    def verify_password(self, plain_password: str, expected_password: str) -> bool:
        plain_digest = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
        expected_digest = hashlib.sha256(expected_password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(plain_digest, expected_digest)

    def create_access_token(self, admin: AdminProfile) -> str:
        expire = datetime.now(timezone.utc) + timedelta(minutes=self.settings.auth_access_token_minutes)
        payload = {"sub": admin.login, "full_name": admin.full_name, "exp": expire}
        return jwt.encode(payload, self.settings.auth_secret_key, algorithm=self.settings.auth_algorithm)

    def get_current_admin(self, token: str) -> AdminProfile | None:
        try:
            payload = jwt.decode(
                token,
                self.settings.auth_secret_key,
                algorithms=[self.settings.auth_algorithm],
            )
        except JWTError:
            return None

        login = payload.get("sub")
        if login != self.settings.admin_login:
            return None

        return self._build_admin()


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    return AuthService()
