"""log events

Revision ID: 9b3d6e1f2a07
Revises: 5c1e7a2b9d40
Create Date: 2026-12-17 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "9b3d6e1f2a07"
down_revision: str | None = "5c1e7a2b9d40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "log_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("event", sa.String(length=64), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "details",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_log_events")),
    )
    op.create_index(op.f("ix_log_events_created_at"), "log_events", ["created_at"])
    op.create_index(op.f("ix_log_events_event"), "log_events", ["event"])
    op.create_index(op.f("ix_log_events_level"), "log_events", ["level"])


def downgrade() -> None:
    op.drop_index(op.f("ix_log_events_level"), table_name="log_events")
    op.drop_index(op.f("ix_log_events_event"), table_name="log_events")
    op.drop_index(op.f("ix_log_events_created_at"), table_name="log_events")
    op.drop_table("log_events")
