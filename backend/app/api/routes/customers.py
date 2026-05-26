from fastapi import APIRouter, Depends, HTTPException, status

from app.api.routes.shared import require_admin
from app.services.master_task_store import CustomerCreate, MasterTaskStore, get_store

router = APIRouter(prefix='/api/v1/customers', tags=['customers'])


@router.post('', status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    try:
        customer = await store.create_customer(payload)
    except ValueError as exc:
        detail = str(exc)
        status_code = status.HTTP_409_CONFLICT if detail == 'Vehicle plate already exists' else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=detail) from exc
    return customer.model_dump()


@router.get('/search')
async def search_customers(
    q: str,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> list[dict]:
    try:
        return [customer.model_dump() for customer in await store.search_customers(q)]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get('/{customer_id}/history')
async def customer_history(
    customer_id: str,
    _: dict = Depends(require_admin),
    store: MasterTaskStore = Depends(get_store),
) -> dict:
    history = await store.get_customer_history(customer_id)
    if history is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Customer not found')
    return history
