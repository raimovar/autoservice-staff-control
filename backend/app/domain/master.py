from pydantic import BaseModel


class MasterProfile(BaseModel):
    id: str
    full_name: str
    telegram_user_id: str | None = None
    is_active: bool = True
    dismissal_date: str | None = None
