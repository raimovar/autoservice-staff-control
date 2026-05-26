from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.domain.master_telegram import (
    MasterTelegramTaskActionResult,
    MasterTelegramAuthRequest,
    MasterTelegramAuthResponse,
    MasterTelegramDashboard,
    MasterTelegramIncomingMessage,
    MasterTelegramMessageAccepted,
    MasterTelegramTaskCard,
    MasterTelegramTaskCommentAccepted,
    MasterTelegramTaskCommentCreate,
    MasterTelegramTaskCompletionNoteAccepted,
    MasterTelegramTaskCompletionNoteCreate,
    MasterTelegramTaskContext,
    MasterTelegramTaskStatusUpdate,
)
from app.domain.task import TaskStatus
from app.services.master_task_store import MasterTaskStore, TaskCommentCreate, TaskCompletionNoteCreate, TaskUpdate, get_store
from app.services.master_telegram_auth import MasterTelegramAuthService, get_master_telegram_auth_service

router = APIRouter(prefix='/api/v1/master-telegram', tags=['master-telegram'])
security = HTTPBearer(auto_error=False)


async def require_master_telegram(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    auth_service: MasterTelegramAuthService = Depends(get_master_telegram_auth_service),
):
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Authentication required')

    master = await auth_service.get_current_master(credentials.credentials)
    if not master:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token')
    return master


@router.post('/auth', response_model=MasterTelegramAuthResponse)
async def auth_master_telegram(
    payload: MasterTelegramAuthRequest,
    auth_service: MasterTelegramAuthService = Depends(get_master_telegram_auth_service),
) -> MasterTelegramAuthResponse:
    master = await auth_service.authenticate(payload.telegram_user_id, payload.bot_secret)
    if not master:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Master not found')

    token = auth_service.create_access_token(master)
    return MasterTelegramAuthResponse(access_token=token, master=master)


@router.post('/messages', response_model=MasterTelegramMessageAccepted, status_code=status.HTTP_201_CREATED)
async def ingest_master_message(
    payload: MasterTelegramIncomingMessage,
    auth_service: MasterTelegramAuthService = Depends(get_master_telegram_auth_service),
    store: MasterTaskStore = Depends(get_store),
) -> MasterTelegramMessageAccepted:
    master = await auth_service.authenticate(payload.telegram_user_id, payload.bot_secret)
    if not master:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Master not found')

    try:
        task = await store.create_task_from_telegram_message(payload.telegram_user_id, payload.text)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error

    return MasterTelegramMessageAccepted(message='Работа зафиксирована.', task=task)


@router.get('/dashboard', response_model=MasterTelegramDashboard)
async def get_master_dashboard(
    master=Depends(require_master_telegram),
    store: MasterTaskStore = Depends(get_store),
) -> MasterTelegramDashboard:
    tasks = await store.list_tasks(master_id=master.master_id)
    summary = {
        'total': len(tasks),
        'planned': sum(1 for task in tasks if task.status == 'planned'),
        'in_progress': sum(1 for task in tasks if task.status == 'in_progress'),
        'completed': sum(1 for task in tasks if task.status == 'completed'),
    }
    task_cards = [
        MasterTelegramTaskCard(
            task=task,
            available_statuses=store.get_available_statuses(task.status),
        )
        for task in tasks
    ]
    return MasterTelegramDashboard(master=master, summary=summary, tasks=task_cards)


@router.get('/tasks')
async def list_my_tasks(
    master=Depends(require_master_telegram),
    store: MasterTaskStore = Depends(get_store),
) -> list[dict]:
    return [task.model_dump() for task in await store.list_tasks(master_id=master.master_id)]


@router.patch('/tasks/{task_id}', response_model=MasterTelegramTaskActionResult)
async def update_my_task_status(
    task_id: str,
    payload: MasterTelegramTaskStatusUpdate,
    master=Depends(require_master_telegram),
    store: MasterTaskStore = Depends(get_store),
) -> MasterTelegramTaskActionResult:
    task = await store.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Task not found')
    if task.master_id != master.master_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Task is not assigned to current master')

    try:
        updated = await store.update_task(task_id, TaskUpdate(status=payload.status), source='telegram_bot')
    except ValueError as exc:
        detail = str(exc)
        status_code = status.HTTP_404_NOT_FOUND if detail == 'Task not found' else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=detail) from exc
    return MasterTelegramTaskActionResult(task=updated, available_statuses=store.get_available_statuses(updated.status))


@router.post('/tasks/{task_id}/comments', response_model=MasterTelegramTaskCommentAccepted, status_code=status.HTTP_201_CREATED)
async def add_task_comment(
    task_id: str,
    payload: MasterTelegramTaskCommentCreate,
    master=Depends(require_master_telegram),
    store: MasterTaskStore = Depends(get_store),
) -> MasterTelegramTaskCommentAccepted:
    task = await store.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Task not found')
    if task.master_id != master.master_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Task is not assigned to current master')

    try:
        task_view = await store.add_task_comment(task_id, TaskCommentCreate(comment=payload.comment), source='telegram_bot')
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MasterTelegramTaskCommentAccepted(task=task_view, comment=payload.comment.strip())


@router.post('/tasks/{task_id}/completion-note', response_model=MasterTelegramTaskCompletionNoteAccepted, status_code=status.HTTP_201_CREATED)
async def add_task_completion_note(
    task_id: str,
    payload: MasterTelegramTaskCompletionNoteCreate,
    master=Depends(require_master_telegram),
    store: MasterTaskStore = Depends(get_store),
) -> MasterTelegramTaskCompletionNoteAccepted:
    task = await store.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Task not found')
    if task.master_id != master.master_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Task is not assigned to current master')

    try:
        task_view = await store.add_task_completion_note(task_id, TaskCompletionNoteCreate(note=payload.note), source='telegram_bot')
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MasterTelegramTaskCompletionNoteAccepted(
        task=task_view,
        note=payload.note.strip(),
        available_statuses=store.get_available_statuses(task_view.status),
    )


@router.get('/tasks/{task_id}/context', response_model=MasterTelegramTaskContext)
async def get_task_context(
    task_id: str,
    master=Depends(require_master_telegram),
    store: MasterTaskStore = Depends(get_store),
) -> MasterTelegramTaskContext:
    task = await store.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Task not found')
    if task.master_id != master.master_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Task is not assigned to current master')

    task_view = await store.get_task_view(task_id)
    customer = await store.find_customer_for_task(task_id)
    vehicle = await store.find_vehicle_for_task(task_id)
    customer_history = await store.get_customer_history(customer.id) if customer else None
    vehicle_history = await store.get_vehicle_history(vehicle.plate_number) if vehicle else None

    return MasterTelegramTaskContext(
        task=task_view,
        available_statuses=store.get_available_statuses(task_view.status),
        completion_note=await store.get_task_completion_note(task_id),
        customer=customer,
        vehicle=vehicle,
        customer_history=customer_history,
        vehicle_history=vehicle_history,
    )
