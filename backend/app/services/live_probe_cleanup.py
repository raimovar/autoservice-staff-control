from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from sqlalchemy import delete, or_

from app.db.models import ActivityEventORM, CustomerORM, MasterORM, TaskORM, VehicleORM
from app.db.session import get_session_factory


@dataclass(slots=True)
class LiveProbeCleanupPlan:
    master_ids: list[str] = field(default_factory=list)
    customer_ids: list[str] = field(default_factory=list)
    vehicle_ids: list[str] = field(default_factory=list)
    task_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class LiveProbeCleanupSummary:
    deleted_activity_events: int = 0
    deleted_tasks: int = 0
    deleted_vehicles: int = 0
    deleted_customers: int = 0
    deleted_masters: int = 0


async def cleanup_live_probe_entities_async(plan: LiveProbeCleanupPlan) -> LiveProbeCleanupSummary:
    session_factory = get_session_factory()
    async with session_factory() as session:
        activity_filters = []
        if plan.task_ids:
            activity_filters.append(ActivityEventORM.task_id.in_(plan.task_ids))
        if plan.master_ids:
            activity_filters.append(ActivityEventORM.master_id.in_(plan.master_ids))

        deleted_activity_events = 0
        if activity_filters:
            activity_result = await session.execute(
                delete(ActivityEventORM).where(or_(*activity_filters))
            )
            deleted_activity_events = int(activity_result.rowcount or 0)

        deleted_tasks = 0
        if plan.task_ids:
            tasks_result = await session.execute(delete(TaskORM).where(TaskORM.id.in_(plan.task_ids)))
            deleted_tasks = int(tasks_result.rowcount or 0)

        deleted_vehicles = 0
        if plan.vehicle_ids:
            vehicles_result = await session.execute(delete(VehicleORM).where(VehicleORM.id.in_(plan.vehicle_ids)))
            deleted_vehicles = int(vehicles_result.rowcount or 0)

        deleted_customers = 0
        if plan.customer_ids:
            customers_result = await session.execute(delete(CustomerORM).where(CustomerORM.id.in_(plan.customer_ids)))
            deleted_customers = int(customers_result.rowcount or 0)

        deleted_masters = 0
        if plan.master_ids:
            masters_result = await session.execute(delete(MasterORM).where(MasterORM.id.in_(plan.master_ids)))
            deleted_masters = int(masters_result.rowcount or 0)

        await session.commit()
        return LiveProbeCleanupSummary(
            deleted_activity_events=deleted_activity_events,
            deleted_tasks=deleted_tasks,
            deleted_vehicles=deleted_vehicles,
            deleted_customers=deleted_customers,
            deleted_masters=deleted_masters,
        )


def cleanup_live_probe_entities(plan: LiveProbeCleanupPlan) -> LiveProbeCleanupSummary:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(cleanup_live_probe_entities_async(plan))
    raise RuntimeError("cleanup_live_probe_entities() cannot run inside an active event loop; use cleanup_live_probe_entities_async()")
