from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.routes.shared import require_admin
from app.services.master_task_store import MasterTaskStore, get_store

router = APIRouter(prefix='/api/v1/reports', tags=['reports'])


@router.get('/masters/{master_id}')
async def get_master_report(
    master_id: str,
    date_from: str = Query(...),
    date_to: str = Query(...),
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    try:
        report = await store.master_report(master_id=master_id, date_from=date_from, date_to=date_to)
    except ValueError as error:
        detail = str(error)
        status_code = status.HTTP_404_NOT_FOUND if detail == 'Master not found' else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=detail) from error

    return report.model_dump()
