from pydantic import BaseModel

from app.domain.customer import CustomerProfile, VehicleProfile
from app.domain.task import TaskStatus, TaskView


class MasterTelegramIncomingMessage(BaseModel):
    telegram_user_id: str
    bot_secret: str
    text: str


class MasterTelegramMessageAccepted(BaseModel):
    message: str
    task: TaskView


class MasterTelegramTaskCard(BaseModel):
    task: TaskView
    available_statuses: list[TaskStatus]


class MasterTelegramDashboard(BaseModel):
    master: 'MasterTelegramIdentity'
    summary: dict[str, int]
    tasks: list[MasterTelegramTaskCard]


class MasterTelegramIdentity(BaseModel):
    master_id: str
    telegram_user_id: str
    full_name: str
    is_active: bool


class MasterTelegramAuthRequest(BaseModel):
    telegram_user_id: str
    bot_secret: str


class MasterTelegramAuthResponse(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    master: MasterTelegramIdentity


class MasterTelegramTaskStatusUpdate(BaseModel):
    status: TaskStatus


class MasterTelegramTaskCommentCreate(BaseModel):
    comment: str


class MasterTelegramTaskCompletionNoteCreate(BaseModel):
    note: str


class MasterTelegramTaskCommentAccepted(BaseModel):
    task: TaskView
    comment: str


class MasterTelegramTaskCompletionNoteAccepted(BaseModel):
    task: TaskView
    note: str
    available_statuses: list[TaskStatus]


class MasterTelegramTaskActionResult(BaseModel):
    task: TaskView
    available_statuses: list[TaskStatus]


class MasterTelegramTaskContext(BaseModel):
    task: TaskView
    available_statuses: list[TaskStatus]
    completion_note: str | None = None
    customer: CustomerProfile | None = None
    vehicle: VehicleProfile | None = None
    customer_history: dict | None = None
    vehicle_history: dict | None = None


MasterTelegramDashboard.model_rebuild()
