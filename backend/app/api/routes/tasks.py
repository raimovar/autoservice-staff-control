from fastapi import APIRouter, Depends, HTTPException, status

from app.api.routes.shared import require_admin
from app.services.master_task_store import TaskCreate, TaskUpdate, MasterTaskStore, get_store

router = APIRouter(prefix='/api/v1/tasks', tags=['tasks'])


@router.get('')
async def list_tasks(
    master_id: str | None = None,
    work_date: str | None = None,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> list[dict]:
    return [task.model_dump() for task in await store.list_tasks(master_id=master_id, work_date=work_date)]


@router.post('', status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    try:
        task = await store.create_task(payload)
    except ValueError as exc:
        detail = str(exc)
        status_code = status.HTTP_404_NOT_FOUND if detail == 'Master not found' else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=detail) from exc
    return task.model_dump()


@router.patch('/{task_id}')
async def update_task(
    task_id: str,
    payload: TaskUpdate,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    try:
        task = await store.update_task(task_id, payload)
    except ValueError as exc:
        detail = str(exc)
        status_code = status.HTTP_404_NOT_FOUND if detail == 'Task not found' else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=detail) from exc
    return task.model_dump()
