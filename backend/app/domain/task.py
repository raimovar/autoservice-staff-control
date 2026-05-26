from enum import Enum

from pydantic import BaseModel

from app.domain.master import MasterProfile


class TaskStatus(str, Enum):
    planned = 'planned'
    in_progress = 'in_progress'
    completed = 'completed'


class TaskItem(BaseModel):
    id: str
    master_id: str | None = None
    title: str
    description: str
    status: TaskStatus
    work_date: str
    client_name: str | None = None
    vehicle_plate: str | None = None
    client_phone: str | None = None


class TaskView(TaskItem):
    master: MasterProfile | None = None
