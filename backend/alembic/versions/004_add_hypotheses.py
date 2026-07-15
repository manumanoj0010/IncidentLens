"""add hypotheses table

Revision ID: 004
Revises: 003
Create Date: 2024-01-25 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hypotheses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("incidents.id"), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("confidence_level", sa.String(50), nullable=False),
        sa.Column("confidence_score", sa.Integer(), nullable=False),
        sa.Column("supporting_evidence", sa.Text(), nullable=False),
        sa.Column("missing_evidence", sa.Text(), nullable=False),
        sa.Column("is_leading", sa.Boolean(), default=False),
        sa.Column("status", sa.String(50), default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_index("ix_hypotheses_incident", "hypotheses", ["incident_id"])


def downgrade() -> None:
    op.drop_index("ix_hypotheses_incident", table_name="hypotheses")
    op.drop_table("hypotheses")
