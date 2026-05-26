from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
import re

from pydantic import field_validator
from uuid import uuid4

from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.db.models import ActivityEventORM, CustomerORM, MasterORM, TaskORM, VehicleORM
from app.db.session import get_session_factory
from app.domain.customer import CustomerProfile, VehicleProfile
from app.domain.master import MasterProfile
from app.domain.task import TaskItem, TaskStatus, TaskView


def normalize_plate(plate_number: str | None) -> str | None:
    if plate_number is None:
        return None
    return plate_number.strip().upper() or None


def normalize_phone(phone: str | None) -> str:
    if phone is None:
        return ''
    digits = ''.join(char for char in phone if char.isdigit())
    if len(digits) == 11 and digits.startswith('8'):
        return f'7{digits[1:]}'
    return digits


def normalize_person_name(name: str | None) -> str:
    if name is None:
        return ''
    return ' '.join(name.lower().split())


def parse_iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError('Invalid date format, expected YYYY-MM-DD') from error


class MasterCreate(BaseModel):
    full_name: str
    telegram_user_id: str | None = None
    is_active: bool = True


class MasterDismiss(BaseModel):
    dismissal_date: str

    @field_validator('dismissal_date')
    @classmethod
    def validate_dismissal_date(cls, value: str) -> str:
        parse_iso_date(value)
        return value


class VehicleCreate(BaseModel):
    plate_number: str
    brand: str | None = None
    model: str | None = None
    year: int | None = None


class CustomerCreate(BaseModel):
    full_name: str
    phone: str
    notes: str | None = None
    vehicle: VehicleCreate | None = None


class TaskCreate(BaseModel):
    master_id: str | None = None
    title: str
    description: str
    status: TaskStatus
    work_date: str | None = None
    client_name: str | None = None
    vehicle_plate: str | None = None
    client_phone: str | None = None

    @field_validator('work_date')
    @classmethod
    def validate_work_date(cls, value: str | None) -> str | None:
        if value is None:
            return value
        parse_iso_date(value)
        return value


class TaskUpdate(BaseModel):
    status: TaskStatus | None = None
    master_id: str | None = None


class TaskCommentCreate(BaseModel):
    comment: str


class TaskCompletionNoteCreate(BaseModel):
    note: str


class TelegramTaskDraft(BaseModel):
    title: str
    description: str
    client_phone: str | None = None
    vehicle_plate: str | None = None


class DashboardMasterTask(BaseModel):
    id: str
    title: str
    description: str
    status: TaskStatus
    work_date: str
    client_name: str | None = None
    vehicle_plate: str | None = None
    client_phone: str | None = None


class DashboardMasterCard(BaseModel):
    master: MasterProfile
    tasks: list[DashboardMasterTask]


class DashboardSummary(BaseModel):
    date: str
    masters_total: int
    tasks_total: int
    planned_total: int
    in_progress_total: int
    completed_total: int
    masters: list[DashboardMasterCard]


class MasterReportPeriod(BaseModel):
    date_from: str
    date_to: str


class MasterReportSummary(BaseModel):
    total: int
    planned: int
    in_progress: int
    completed: int


class MasterReport(BaseModel):
    master: MasterProfile
    period: MasterReportPeriod
    summary: MasterReportSummary
    tasks: list[TaskView]


class ActivityEvent(BaseModel):
    id: str
    event_type: str
    source: str
    created_at: str
    description: str
    master: MasterProfile | None = None
    task_id: str | None = None


class MasterTaskStore:
    def __init__(self) -> None:
        self._session_factory = get_session_factory()

    def get_available_statuses(self, status: TaskStatus) -> list[TaskStatus]:
        return [candidate for candidate in TaskStatus if candidate != status]

    def validate_status_transition(self, current_status: TaskStatus, next_status: TaskStatus) -> None:
        return

    async def list_masters(self) -> list[MasterProfile]:
        async with self._session_factory() as session:
            result = await session.execute(select(MasterORM).order_by(MasterORM.created_at, MasterORM.id))
            return [self._master_profile(master) for master in result.scalars().all()]

    async def create_master(self, payload: MasterCreate) -> MasterProfile:
        telegram_user_id = payload.telegram_user_id.strip() if payload.telegram_user_id else None
        async with self._session_factory() as session:
            master = MasterORM(
                id=str(uuid4()),
                full_name=payload.full_name,
                telegram_user_id=telegram_user_id,
                is_active=payload.is_active,
            )
            session.add(master)
            try:
                await session.flush()
            except IntegrityError as error:
                await session.rollback()
                raise ValueError('Master with this telegram_user_id already exists') from error

            master_profile = self._master_profile(master)
            await self._record_activity_db(
                session,
                event_type='master_created',
                description=f'Создан мастер «{master.full_name}»',
                master=master_profile,
            )
            await session.commit()
            return master_profile

    async def delete_master(self, master_id: str) -> None:
        async with self._session_factory() as session:
            master = await session.get(MasterORM, master_id)
            if master is None:
                raise ValueError('Master not found')

            task_count = await session.scalar(select(func.count()).select_from(TaskORM).where(TaskORM.master_id == master_id))
            if task_count:
                raise ValueError('Cannot delete master with existing tasks')

            await session.execute(
                update(ActivityEventORM)
                .where(ActivityEventORM.master_id == master_id)
                .values(master_id=None)
            )
            await self._record_activity_db(
                session,
                event_type='master_deleted',
                description=f'Удалён мастер «{master.full_name}»',
                master=None,
            )
            await session.delete(master)
            await session.commit()

    async def dismiss_master(self, master_id: str, payload: MasterDismiss) -> MasterProfile:
        async with self._session_factory() as session:
            master = await session.get(MasterORM, master_id)
            if master is None:
                raise ValueError('Master not found')
            if master.dismissal_date is not None:
                raise ValueError('Master is already dismissed')

            dismissal_date = parse_iso_date(payload.dismissal_date)
            master.dismissal_date = dismissal_date.isoformat()
            master.is_active = False
            await session.flush()

            release_stmt = (
                select(TaskORM)
                .options(selectinload(TaskORM.master))
                .where(TaskORM.master_id == master_id)
                .where(TaskORM.work_date >= master.dismissal_date)
                .where(TaskORM.status == TaskStatus.planned.value)
                .order_by(TaskORM.work_date, TaskORM.id)
            )
            release_result = await session.execute(release_stmt)
            tasks_to_release = release_result.scalars().all()
            for task in tasks_to_release:
                task.master_id = None
                await session.flush()
                await session.refresh(task, attribute_names=['master'])
                task_view = self._task_view_from_orm(task)
                await self._record_activity_db(
                    session,
                    event_type='task_master_reassigned',
                    description=(
                        f'Задача «{task.title}» снята с мастера '
                        f'«{master.full_name}» из-за увольнения с {master.dismissal_date}'
                    ),
                    master=task_view.master,
                    task_id=task.id,
                    created_at=task.work_date,
                )

            master_profile = self._master_profile(master)
            await self._record_activity_db(
                session,
                event_type='master_dismissed',
                description=f'Мастер «{master.full_name}» уволен с {master.dismissal_date}',
                master=master_profile,
            )
            await session.commit()
            return master_profile

    async def get_master(self, master_id: str) -> MasterProfile | None:
        async with self._session_factory() as session:
            master = await session.get(MasterORM, master_id)
            return self._master_profile(master) if master else None

    async def get_master_by_telegram_user_id(self, telegram_user_id: str) -> MasterProfile | None:
        async with self._session_factory() as session:
            result = await session.execute(select(MasterORM).where(MasterORM.telegram_user_id == telegram_user_id))
            master = result.scalar_one_or_none()
            return self._master_profile(master) if master else None

    async def create_customer(self, payload: CustomerCreate) -> CustomerProfile:
        customer_id = str(uuid4())
        async with self._session_factory() as session:
            vehicles: list[VehicleORM] = []
            if payload.vehicle is not None:
                normalized_plate = normalize_plate(payload.vehicle.plate_number)
                if normalized_plate is None:
                    raise ValueError('Vehicle plate number is required')

                existing_vehicle = await session.scalar(select(VehicleORM).where(VehicleORM.plate_number == normalized_plate))
                if existing_vehicle is not None:
                    raise ValueError('Vehicle plate already exists')

                vehicles.append(
                    VehicleORM(
                        id=str(uuid4()),
                        customer_id=customer_id,
                        plate_number=normalized_plate,
                        brand=payload.vehicle.brand,
                        model=payload.vehicle.model,
                        year=payload.vehicle.year,
                    )
                )

            customer = CustomerORM(
                id=customer_id,
                full_name=payload.full_name,
                phone=payload.phone,
                notes=payload.notes,
                vehicles=vehicles,
            )
            session.add(customer)
            await session.commit()
            await session.refresh(customer, attribute_names=['vehicles'])
            return self._customer_profile(customer)

    async def search_customers(self, query: str) -> list[CustomerProfile]:
        value = query.lower().strip()
        normalized_query_phone = normalize_phone(query)
        if not value:
            raise ValueError('Search query must not be empty')

        async with self._session_factory() as session:
            result = await session.execute(select(CustomerORM).options(selectinload(CustomerORM.vehicles)).order_by(CustomerORM.created_at, CustomerORM.id))
            results: list[CustomerProfile] = []
            for customer in result.scalars().all():
                phone_matches = False
                normalized_customer_phone = normalize_phone(customer.phone)
                if normalized_query_phone:
                    phone_matches = normalized_query_phone in normalized_customer_phone
                text_haystacks = [customer.full_name.lower()]
                text_haystacks.extend(vehicle.plate_number.lower() for vehicle in customer.vehicles)
                if phone_matches or any(value in item for item in text_haystacks):
                    results.append(self._customer_profile(customer))
            return results

    async def list_tasks(self, master_id: str | None = None, work_date: str | None = None) -> list[TaskView]:
        async with self._session_factory() as session:
            stmt = select(TaskORM).options(selectinload(TaskORM.master)).order_by(TaskORM.work_date, TaskORM.id)
            if master_id:
                stmt = stmt.where(TaskORM.master_id == master_id)
            if work_date:
                stmt = stmt.where(TaskORM.work_date == work_date)
            result = await session.execute(stmt)
            return [self._task_view_from_orm(task) for task in result.scalars().all()]

    async def create_task(self, payload: TaskCreate, source: str = 'admin_ui') -> TaskView:
        async with self._session_factory() as session:
            target_work_date = payload.work_date or date.today().isoformat()
            master = None
            if payload.master_id is not None:
                master = await session.get(MasterORM, payload.master_id)
                if master is None:
                    raise ValueError('Master not found')
                self._ensure_master_assignment_allowed(master, target_work_date)

            task = TaskORM(
                id=str(uuid4()),
                master_id=payload.master_id,
                title=payload.title,
                description=payload.description,
                status=payload.status.value,
                work_date=target_work_date,
                client_name=payload.client_name,
                vehicle_plate=normalize_plate(payload.vehicle_plate),
                client_phone=payload.client_phone,
            )
            session.add(task)
            await session.flush()
            await session.refresh(task, attribute_names=['master'])
            task_view = self._task_view_from_orm(task)
            await self._record_activity_db(
                session,
                event_type='task_created',
                description=f'Создана задача «{task.title}»',
                master=task_view.master,
                task_id=task.id,
                created_at=task.work_date,
                source=source,
            )
            await session.commit()
            return task_view

    async def create_task_from_telegram_message(self, telegram_user_id: str, text: str) -> TaskView:
        master = await self.get_master_by_telegram_user_id(telegram_user_id)
        if master is None:
            raise ValueError('Master not found')

        draft = self._parse_telegram_text(text)
        return await self.create_task(
            TaskCreate(
                master_id=master.id,
                title=draft.title,
                description=draft.description,
                status=TaskStatus.completed,
                client_phone=draft.client_phone,
                vehicle_plate=draft.vehicle_plate,
            ),
            source='telegram_bot',
        )

    async def get_task(self, task_id: str) -> TaskItem | None:
        async with self._session_factory() as session:
            task = await session.get(TaskORM, task_id)
            return self._task_item(task) if task else None

    async def get_task_view(self, task_id: str) -> TaskView:
        async with self._session_factory() as session:
            result = await session.execute(select(TaskORM).options(selectinload(TaskORM.master)).where(TaskORM.id == task_id))
            task = result.scalar_one_or_none()
            if task is None:
                raise ValueError('Task not found')
            return self._task_view_from_orm(task)

    async def update_task(self, task_id: str, payload: TaskUpdate, *, source: str = 'admin_ui') -> TaskView:
        async with self._session_factory() as session:
            result = await session.execute(select(TaskORM).options(selectinload(TaskORM.master)).where(TaskORM.id == task_id))
            task = result.scalar_one_or_none()
            if task is None:
                raise ValueError('Task not found')

            previous_status = task.status
            previous_master_id = task.master_id
            previous_master_name = task.master.full_name if task.master else 'unassigned'

            if 'master_id' in payload.model_fields_set and payload.master_id != task.master_id:
                if payload.master_id is None:
                    task.master_id = None
                else:
                    new_master = await session.get(MasterORM, payload.master_id)
                    if new_master is None:
                        raise ValueError('Master not found')
                    self._ensure_master_assignment_allowed(new_master, task.work_date)
                    task.master_id = new_master.id
                await session.flush()
                await session.refresh(task, attribute_names=['master'])

            if payload.status is not None:
                self.validate_status_transition(TaskStatus(previous_status), payload.status)
                task.status = payload.status.value

            await session.flush()
            await session.refresh(task, attribute_names=['master'])
            task_view = self._task_view_from_orm(task)

            if task.master_id != previous_master_id:
                target_master_name = task_view.master.full_name if task_view.master else 'unassigned'
                await self._record_activity_db(
                    session,
                    event_type='task_master_reassigned',
                    description=(
                        f'Задача «{task.title}» переназначена с мастера '
                        f'«{previous_master_name}» на мастера «{target_master_name}»'
                    ),
                    master=task_view.master,
                    task_id=task.id,
                    created_at=task.work_date,
                    source=source,
                )

            if task.status != previous_status:
                await self._record_activity_db(
                    session,
                    event_type='task_status_updated',
                    description=f'Статус задачи «{task.title}» изменён с {previous_status} на {task.status}',
                    master=task_view.master,
                    task_id=task.id,
                    created_at=task.work_date,
                    source=source,
                )
            await session.commit()
            return task_view

    async def add_task_comment(self, task_id: str, payload: TaskCommentCreate, *, source: str = 'telegram_bot') -> TaskView:
        comment = payload.comment.strip()
        if not comment:
            raise ValueError('Comment must not be empty')

        async with self._session_factory() as session:
            result = await session.execute(select(TaskORM).options(selectinload(TaskORM.master)).where(TaskORM.id == task_id))
            task = result.scalar_one_or_none()
            if task is None:
                raise ValueError('Task not found')

            task_view = self._task_view_from_orm(task)
            await self._record_activity_db(
                session,
                event_type='task_comment_added',
                description=f'Комментарий по задаче «{task.title}»: {comment}',
                master=task_view.master,
                task_id=task.id,
                created_at=task.work_date,
                source=source,
            )
            await session.commit()
            return task_view

    async def add_task_completion_note(
        self,
        task_id: str,
        payload: TaskCompletionNoteCreate,
        *,
        source: str = 'telegram_bot',
    ) -> TaskView:
        note = payload.note.strip()
        if not note:
            raise ValueError('Completion note must not be empty')

        async with self._session_factory() as session:
            result = await session.execute(select(TaskORM).options(selectinload(TaskORM.master)).where(TaskORM.id == task_id))
            task = result.scalar_one_or_none()
            if task is None:
                raise ValueError('Task not found')
            if task.status != TaskStatus.completed.value:
                raise ValueError('Completion note can only be added to completed tasks')

            task_view = self._task_view_from_orm(task)
            await self._record_activity_db(
                session,
                event_type='task_completion_note_added',
                description=f'Итог по задаче «{task.title}»: {note}',
                master=task_view.master,
                task_id=task.id,
                created_at=task.work_date,
                source=source,
            )
            await session.commit()
            return task_view

    async def get_task_completion_note(self, task_id: str) -> str | None:
        async with self._session_factory() as session:
            stmt = (
                select(ActivityEventORM)
                .where(
                    ActivityEventORM.task_id == task_id,
                    ActivityEventORM.event_type == 'task_completion_note_added',
                )
                .order_by(ActivityEventORM.sequence.desc(), ActivityEventORM.id.desc())
            )
            result = await session.execute(stmt)
            event = result.scalars().first()
            if event is None:
                return None

            description = event.description or ''
            marker = '»: '
            if marker in description:
                return description.split(marker, 1)[1]
            return description or None

    async def dashboard_summary(self, work_date: str | None = None) -> DashboardSummary:
        target_date = work_date or date.today().isoformat()
        day_tasks = await self.list_tasks(work_date=target_date)
        masters = await self.list_masters()
        tasks_by_master: dict[str, list[TaskView]] = {}
        for task in day_tasks:
            if task.master_id is None:
                continue
            tasks_by_master.setdefault(task.master_id, []).append(task)

        masters_cards = [
            DashboardMasterCard(
                master=master,
                tasks=[DashboardMasterTask(**task.model_dump(exclude={'master'})) for task in tasks_by_master.get(master.id, [])],
            )
            for master in masters
        ]

        return DashboardSummary(
            date=target_date,
            masters_total=len(masters),
            tasks_total=len(day_tasks),
            planned_total=sum(1 for task in day_tasks if task.status == TaskStatus.planned),
            in_progress_total=sum(1 for task in day_tasks if task.status == TaskStatus.in_progress),
            completed_total=sum(1 for task in day_tasks if task.status == TaskStatus.completed),
            masters=masters_cards,
        )

    async def master_report(self, master_id: str, date_from: str, date_to: str) -> MasterReport:
        master = await self.get_master(master_id)
        if master is None:
            raise ValueError('Master not found')
        if date_from > date_to:
            raise ValueError('date_from must be less than or equal to date_to')

        tasks = [task for task in await self.list_tasks(master_id=master_id) if date_from <= task.work_date <= date_to]
        tasks.sort(key=lambda task: (task.work_date, task.title))

        return MasterReport(
            master=master,
            period=MasterReportPeriod(date_from=date_from, date_to=date_to),
            summary=MasterReportSummary(
                total=len(tasks),
                planned=sum(1 for task in tasks if task.status == TaskStatus.planned),
                in_progress=sum(1 for task in tasks if task.status == TaskStatus.in_progress),
                completed=sum(1 for task in tasks if task.status == TaskStatus.completed),
            ),
            tasks=tasks,
        )

    async def list_activity(
        self,
        master_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        source: str | None = None,
        event_type: str | None = None,
    ) -> list[ActivityEvent]:
        if date_from and date_to and date_from > date_to:
            raise ValueError('date_from must be less than or equal to date_to')

        async with self._session_factory() as session:
            stmt = select(ActivityEventORM).options(selectinload(ActivityEventORM.master)).order_by(ActivityEventORM.sequence.desc(), ActivityEventORM.id.desc())
            if master_id:
                stmt = stmt.where(ActivityEventORM.master_id == master_id)
            if date_from:
                stmt = stmt.where(ActivityEventORM.created_at >= date_from)
            if date_to:
                stmt = stmt.where(ActivityEventORM.created_at <= f'{date_to}T99:99:99')
            if source:
                stmt = stmt.where(ActivityEventORM.source == source)
            if event_type:
                stmt = stmt.where(ActivityEventORM.event_type == event_type)
            result = await session.execute(stmt)
            return [self._activity_event(item) for item in result.scalars().all()]

    async def find_customer_for_task(self, task_id: str) -> CustomerProfile | None:
        task = await self._task_for_matching(task_id)
        if task is None:
            return None

        customers = await self._list_customers()
        task_phone = normalize_phone(task.client_phone)
        task_name = normalize_person_name(task.client_name)
        task_plate = normalize_plate(task.vehicle_plate)
        ambiguous_names = self._ambiguous_customer_names(customers)
        for customer in customers:
            customer_phone = normalize_phone(customer.phone)
            customer_name = normalize_person_name(customer.full_name)
            customer_plates = {normalize_plate(vehicle.plate_number) for vehicle in customer.vehicles}
            if (task_phone and customer_phone == task_phone) or (task_plate and task_plate in customer_plates):
                return customer
            if task_name and customer_name == task_name and customer_name not in ambiguous_names:
                return customer
        return None

    async def find_vehicle_for_task(self, task_id: str) -> VehicleProfile | None:
        task = await self._task_for_matching(task_id)
        if task is None:
            return None
        normalized_plate = normalize_plate(task.vehicle_plate)
        if normalized_plate is None:
            return None
        return await self._get_vehicle_by_plate(normalized_plate)

    async def get_customer_history(self, customer_id: str) -> dict | None:
        customer = await self._get_customer(customer_id)
        if customer is None:
            return None
        customers = await self._list_customers()
        customer_plates = {normalize_plate(vehicle.plate_number) for vehicle in customer.vehicles}
        normalized_customer_phone = normalize_phone(customer.phone)
        normalized_customer_name = normalize_person_name(customer.full_name)
        allow_name_only_match = normalized_customer_name not in self._ambiguous_customer_names(customers)
        completed_tasks = [
            task.model_dump()
            for task in await self.list_tasks()
            if task.status == TaskStatus.completed
            and (
                (normalize_phone(task.client_phone) and normalize_phone(task.client_phone) == normalized_customer_phone)
                or (
                    allow_name_only_match
                    and normalize_person_name(task.client_name)
                    and normalize_person_name(task.client_name) == normalized_customer_name
                )
                or (normalize_plate(task.vehicle_plate) in customer_plates)
            )
        ]
        return {'customer': customer.model_dump(), 'completed_tasks': completed_tasks}

    async def get_vehicle_history(self, plate_number: str) -> dict | None:
        normalized_plate = normalize_plate(plate_number)
        if normalized_plate is None:
            return None
        vehicle = await self._get_vehicle_by_plate(normalized_plate)
        if vehicle is None:
            return None
        completed_tasks = [
            task.model_dump()
            for task in await self.list_tasks()
            if task.status == TaskStatus.completed and normalize_plate(task.vehicle_plate) == normalized_plate
        ]
        customer = await self._get_customer(vehicle.customer_id)
        return {
            'vehicle': vehicle.model_dump(),
            'customer': customer.model_dump() if customer else None,
            'completed_tasks': completed_tasks,
        }

    async def _get_customer(self, customer_id: str) -> CustomerProfile | None:
        async with self._session_factory() as session:
            result = await session.execute(select(CustomerORM).options(selectinload(CustomerORM.vehicles)).where(CustomerORM.id == customer_id))
            customer = result.scalar_one_or_none()
            return self._customer_profile(customer) if customer else None

    async def _list_customers(self) -> list[CustomerProfile]:
        async with self._session_factory() as session:
            result = await session.execute(select(CustomerORM).options(selectinload(CustomerORM.vehicles)).order_by(CustomerORM.created_at, CustomerORM.id))
            return [self._customer_profile(customer) for customer in result.scalars().all()]

    async def _get_vehicle_by_plate(self, normalized_plate: str) -> VehicleProfile | None:
        async with self._session_factory() as session:
            result = await session.execute(select(VehicleORM).where(VehicleORM.plate_number == normalized_plate))
            vehicle = result.scalar_one_or_none()
            return self._vehicle_profile(vehicle) if vehicle else None

    def _ambiguous_customer_names(self, customers: list[CustomerProfile]) -> set[str]:
        counts: dict[str, int] = {}
        for customer in customers:
            normalized_name = normalize_person_name(customer.full_name)
            counts[normalized_name] = counts.get(normalized_name, 0) + 1
        return {name for name, count in counts.items() if name and count > 1}

    def _customer_profile(self, customer: CustomerORM) -> CustomerProfile:
        return CustomerProfile(
            id=customer.id,
            full_name=customer.full_name,
            phone=customer.phone,
            notes=customer.notes,
            vehicles=[self._vehicle_profile(vehicle) for vehicle in customer.vehicles],
        )

    def _vehicle_profile(self, vehicle: VehicleORM) -> VehicleProfile:
        return VehicleProfile(
            id=vehicle.id,
            customer_id=vehicle.customer_id,
            plate_number=vehicle.plate_number,
            brand=vehicle.brand,
            model=vehicle.model,
            year=vehicle.year,
        )

    async def _task_for_matching(self, task_id: str) -> TaskView | None:
        for task in await self.list_tasks():
            if task.id == task_id:
                return task
        return None

    def _task_item(self, task: TaskORM) -> TaskItem:
        return TaskItem(
            id=task.id,
            master_id=task.master_id,
            title=task.title,
            description=task.description,
            status=TaskStatus(task.status),
            work_date=task.work_date,
            client_name=task.client_name,
            vehicle_plate=task.vehicle_plate,
            client_phone=task.client_phone,
        )

    def _task_view_from_orm(self, task: TaskORM) -> TaskView:
        return TaskView(**self._task_item(task).model_dump(), master=self._master_profile(task.master) if task.master else None)

    def _master_profile(self, master: MasterORM) -> MasterProfile:
        return MasterProfile(
            id=master.id,
            full_name=master.full_name,
            telegram_user_id=master.telegram_user_id,
            is_active=master.is_active,
            dismissal_date=master.dismissal_date,
        )

    def _activity_event(self, event: ActivityEventORM) -> ActivityEvent:
        return ActivityEvent(
            id=event.id,
            event_type=event.event_type,
            source=event.source,
            created_at=event.created_at,
            description=event.description,
            master=self._master_profile(event.master) if event.master else None,
            task_id=event.task_id,
        )

    def _ensure_master_assignment_allowed(self, master: MasterORM, work_date: str) -> None:
        normalized_work_date = parse_iso_date(work_date)
        if not master.is_active and master.dismissal_date is None:
            raise ValueError('Cannot assign task to inactive master')
        if master.dismissal_date and normalized_work_date >= parse_iso_date(master.dismissal_date):
            raise ValueError('Cannot assign task to dismissed master on or after dismissal date')

    def _parse_telegram_text(self, text: str) -> TelegramTaskDraft:
        value = text.strip()
        if not value:
            raise ValueError('Message text must not be empty')

        phone_match = re.search(r'(?:\+7|8)\d{10}', ''.join(ch for ch in value if ch.isdigit() or ch == '+'))
        phone = phone_match.group(0) if phone_match else None
        plate_match = re.search(r'\b[ABEKMHOPCTYXАВЕКМНОРСТУХ]\d{3}[ABEKMHOPCTYXАВЕКМНОРСТУХ]{2}\d{2,3}\b', value.upper())
        plate = plate_match.group(0) if plate_match else None

        title = value
        lowered = value.lower()
        if 'авто ' in lowered:
            title = value.split('авто ', 1)[-1]
        if ',' in title:
            title = title.split(',')[-1]
        title = title.strip(' ,.-') or 'Работа из Telegram'

        return TelegramTaskDraft(
            title=title[:120],
            description=value,
            client_phone=phone,
            vehicle_plate=plate,
        )

    async def _record_activity_db(
        self,
        session,
        event_type: str,
        description: str,
        master: MasterProfile | None = None,
        task_id: str | None = None,
        created_at: str | None = None,
        source: str = 'admin_ui',
    ) -> None:
        timestamp = created_at or datetime.utcnow().isoformat(timespec='seconds')
        sequence = await session.scalar(select(func.count()).select_from(ActivityEventORM)) or 0
        session.add(
            ActivityEventORM(
                id=str(uuid4()),
                event_type=event_type,
                source=source,
                created_at=timestamp,
                description=description,
                master_id=master.id if master else None,
                task_id=task_id,
                sequence=int(sequence) + 1,
            )
        )


@lru_cache(maxsize=1)
def get_store() -> MasterTaskStore:
    return MasterTaskStore()
