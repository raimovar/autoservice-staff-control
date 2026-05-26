from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.services.auth import AuthService, get_auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    login: str
    password: str


@router.post("/login")
async def login(payload: LoginRequest, auth_service: AuthService = Depends(get_auth_service)) -> dict:
    admin = auth_service.authenticate(payload.login, payload.password)
    if not admin:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = auth_service.create_access_token(admin)
    return {
        "access_token": token,
        "token_type": "bearer",
        "admin": admin.model_dump(),
    }


@router.get("/me")
async def me(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    admin = auth_service.get_current_admin(credentials.credentials)
    if not admin:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    return admin.model_dump()
