from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class MasterORM(Base):
    __tablename__ = 'masters'

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    telegram_user_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    dismissal_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=lambda: datetime.utcnow().isoformat(timespec='seconds'))

    tasks: Mapped[list['TaskORM']] = relationship(back_populates='master')
    activity_events: Mapped[list['ActivityEventORM']] = relationship(back_populates='master')


class CustomerORM(Base):
    __tablename__ = 'customers'

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=lambda: datetime.utcnow().isoformat(timespec='seconds'))

    vehicles: Mapped[list['VehicleORM']] = relationship(back_populates='customer', cascade='all, delete-orphan')


class VehicleORM(Base):
    __tablename__ = 'vehicles'

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey('customers.id'), nullable=False, index=True)
    plate_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    brand: Mapped[str | None] = mapped_column(String(255), nullable=True)
    model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=lambda: datetime.utcnow().isoformat(timespec='seconds'))

    customer: Mapped['CustomerORM'] = relationship(back_populates='vehicles')


class TaskORM(Base):
    __tablename__ = 'tasks'

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    master_id: Mapped[str | None] = mapped_column(ForeignKey('masters.id'), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    work_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    client_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    vehicle_plate: Mapped[str | None] = mapped_column(String(32), nullable=True)
    client_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=lambda: datetime.utcnow().isoformat(timespec='seconds'))

    master: Mapped[MasterORM] = relationship(back_populates='tasks')


class ActivityEventORM(Base):
    __tablename__ = 'activity_events'

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    master_id: Mapped[str | None] = mapped_column(ForeignKey('masters.id'), nullable=True, index=True)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    sequence: Mapped[int] = mapped_column(nullable=False, index=True, default=0)
    logged_at: Mapped[str] = mapped_column(String(32), nullable=False, default=lambda: datetime.utcnow().isoformat(timespec='seconds'))

    master: Mapped[MasterORM | None] = relationship(back_populates='activity_events')
