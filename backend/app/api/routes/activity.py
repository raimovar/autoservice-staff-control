from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.routes.shared import require_admin
from app.services.master_task_store import MasterTaskStore, get_store

router = APIRouter(prefix='/api/v1/activity', tags=['activity'])


@router.get('')
async def list_activity(
    master_id: str | None = None,
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    source: str | None = None,
    event_type: str | None = None,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> list[dict]:
    try:
        events = await store.list_activity(
            master_id=master_id,
            date_from=date_from,
            date_to=date_to,
            source=source,
            event_type=event_type,
        )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error

    return [event.model_dump() for event in events]
