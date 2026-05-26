"""master dismissal and nullable task master

Revision ID: 0002_master_dismissal_and_nullable_task_master
Revises: 0001_baseline
Create Date: 2026-05-23 18:20:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_master_dismissal_and_nullable_task_master"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("masters", sa.Column("dismissal_date", sa.String(length=16), nullable=True))
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.alter_column("master_id", existing_type=sa.String(length=36), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.alter_column("master_id", existing_type=sa.String(length=36), nullable=False)
    op.drop_column("masters", "dismissal_date")
