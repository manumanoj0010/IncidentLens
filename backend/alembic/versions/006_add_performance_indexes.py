"""add performance indexes

Revision ID: 006
Revises: 005
Create Date: 2024-02-05 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Incidents
    op.create_index("ix_incidents_status", "incidents", ["status"])
    op.create_index("ix_incidents_severity", "incidents", ["severity"])
    op.create_index("ix_incidents_created_at", "incidents", ["created_at"])
    op.create_index("ix_incidents_created_by", "incidents", ["created_by"])

    # Sources
    op.create_index("ix_sources_incident_id", "sources", ["incident_id"])
    op.create_index("ix_sources_processed", "sources", ["processed"])

    # Events - compound indexes for common queries
    op.create_index("ix_events_incident_severity", "events", ["incident_id", "severity"])
    op.create_index("ix_events_incident_service", "events", ["incident_id", "service"])

    # Investigation queries
    op.create_index("ix_investigation_queries_user", "investigation_queries", ["user_id"])

    # Hypotheses
    op.create_index("ix_hypotheses_leading", "hypotheses", ["incident_id", "is_leading"])

    # Reports
    op.create_index("ix_incident_reports_created", "incident_reports", ["incident_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_incident_reports_created", table_name="incident_reports")
    op.drop_index("ix_hypotheses_leading", table_name="hypotheses")
    op.drop_index("ix_investigation_queries_user", table_name="investigation_queries")
    op.drop_index("ix_events_incident_service", table_name="events")
    op.drop_index("ix_events_incident_severity", table_name="events")
    op.drop_index("ix_sources_processed", table_name="sources")
    op.drop_index("ix_sources_incident_id", table_name="sources")
    op.drop_index("ix_incidents_created_by", table_name="incidents")
    op.drop_index("ix_incidents_created_at", table_name="incidents")
    op.drop_index("ix_incidents_severity", table_name="incidents")
    op.drop_index("ix_incidents_status", table_name="incidents")
