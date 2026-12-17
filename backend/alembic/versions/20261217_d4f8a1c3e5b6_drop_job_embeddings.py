"""drop job embeddings: Voyage removed (ADR-0008)

Revision ID: d4f8a1c3e5b6
Revises: 9b3d6e1f2a07
Create Date: 2026-12-17 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op

revision: str = "d4f8a1c3e5b6"
down_revision: str | None = "9b3d6e1f2a07"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The "vector" extension stays: an earlier migration creates it and other objects may use it.
    op.drop_table("job_embeddings")


def downgrade() -> None:
    op.create_table(
        "job_embeddings",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("model", sa.String(length=60), nullable=False),
        sa.Column("text_hash", sa.String(length=64), nullable=False),
        sa.Column("embedding", sa.JSON().with_variant(Vector(512), "postgresql"), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name=op.f("fk_job_embeddings_job_id_jobs"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("job_id", name=op.f("pk_job_embeddings")),
    )
