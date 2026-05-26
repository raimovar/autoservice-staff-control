from fastapi import APIRouter, Depends, HTTPException, status

from app.api.routes.shared import require_admin
from app.services.master_task_store import MasterTaskStore, get_store

router = APIRouter(prefix='/api/v1/vehicles', tags=['vehicles'])


@router.get('/{plate_number}/history')
async def vehicle_history(
    plate_number: str,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    history = await store.get_vehicle_history(plate_number)
    if history is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Vehicle not found')
    return history
