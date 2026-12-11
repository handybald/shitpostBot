"""add ContentPlan persistence and nullable legacy stock foreign keys

Preserves existing reels and schedules. Downgrade refuses to discard reels
that cannot be represented by the legacy schema.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("generated_reels", schema=None) as batch_op:
        batch_op.add_column(sa.Column("content_plan_id", sa.String(128), nullable=True))
        batch_op.add_column(sa.Column("content_plan_json", sa.Text(), nullable=True))
        batch_op.alter_column("video_id", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("music_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    count = op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM generated_reels WHERE video_id IS NULL OR music_id IS NULL"
    )).scalar_one()
    if count:
        raise RuntimeError("Downgrade refused because ContentPlan reels exist; no rows are deleted")
    with op.batch_alter_table("generated_reels", schema=None) as batch_op:
        batch_op.drop_column("content_plan_json")
        batch_op.drop_column("content_plan_id")
        batch_op.alter_column("video_id", existing_type=sa.Integer(), nullable=False)
        batch_op.alter_column("music_id", existing_type=sa.Integer(), nullable=False)
