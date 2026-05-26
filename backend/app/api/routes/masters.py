from fastapi import APIRouter, Depends, HTTPException, status

from app.api.routes.shared import require_admin
from app.services.master_task_store import MasterCreate, MasterDismiss, MasterTaskStore, get_store

router = APIRouter(prefix='/api/v1/masters', tags=['masters'])


@router.get('')
async def list_masters(_: dict = Depends(require_admin), store: MasterTaskStore = Depends(get_store)) -> list[dict]:
    return [master.model_dump() for master in await store.list_masters()]


@router.post('', status_code=status.HTTP_201_CREATED)
async def create_master(
    payload: MasterCreate,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    try:
        master = await store.create_master(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    return master.model_dump()


@router.patch('/{master_id}')
async def dismiss_master(
    master_id: str,
    payload: MasterDismiss,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    try:
        master = await store.dismiss_master(master_id, payload)
    except ValueError as error:
        detail = str(error)
        status_code = status.HTTP_404_NOT_FOUND if detail == 'Master not found' else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=detail) from error
    return master.model_dump()


@router.delete('/{master_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_master(
    master_id: str,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> None:
    try:
        await store.delete_master(master_id)
    except ValueError as error:
        detail = str(error)
        status_code = status.HTTP_409_CONFLICT if detail == 'Cannot delete master with existing tasks' else status.HTTP_404_NOT_FOUND
        raise HTTPException(status_code=status_code, detail=detail) from error
