from pydantic import BaseModel


class AdminProfile(BaseModel):
    login: str
    full_name: str
