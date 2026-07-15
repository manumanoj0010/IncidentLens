import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import Incident, IncidentStatus, Severity, Source, Event


def create_incident(
    db: Session,
    *,
    title: str,
    severity: str,
    created_by: uuid.UUID,
    description: str | None = None,
    service_affected: str | None = None,
    environment: str = "production",
) -> Incident:
    incident = Incident(
        title=title,
        description=description,
        severity=Severity(severity),
        status=IncidentStatus.INVESTIGATING,
        service_affected=service_affected,
        environment=environment,
        created_by=created_by,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


def get_incident(db: Session, incident_id: uuid.UUID) -> Incident | None:
    return db.query(Incident).filter(Incident.id == incident_id).first()


def list_incidents(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    status_filter: str | None = None,
    severity_filter: str | None = None,
) -> tuple[list[Incident], int]:
    query = db.query(Incident)

    if status_filter:
        query = query.filter(Incident.status == IncidentStatus(status_filter))
    if severity_filter:
        query = query.filter(Incident.severity == Severity(severity_filter))

    total = query.count()
    incidents = (
        query.order_by(Incident.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return incidents, total


def update_incident(
    db: Session,
    incident: Incident,
    *,
    title: str | None = None,
    description: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    service_affected: str | None = None,
    environment: str | None = None,
) -> Incident:
    if title is not None:
        incident.title = title
    if description is not None:
        incident.description = description
    if severity is not None:
        incident.severity = Severity(severity)
    if status is not None:
        incident.status = IncidentStatus(status)
    if service_affected is not None:
        incident.service_affected = service_affected
    if environment is not None:
        incident.environment = environment

    db.commit()
    db.refresh(incident)
    return incident


def delete_incident(db: Session, incident: Incident) -> None:
    db.delete(incident)
    db.commit()


def get_incident_source_count(db: Session, incident_id: uuid.UUID) -> int:
    return db.query(func.count(Source.id)).filter(Source.incident_id == incident_id).scalar() or 0


def get_incident_event_count(db: Session, incident_id: uuid.UUID) -> int:
    return db.query(func.count(Event.id)).filter(Event.incident_id == incident_id).scalar() or 0


def get_dashboard_stats(db: Session) -> dict:
    open_count = (
        db.query(func.count(Incident.id))
        .filter(Incident.status != IncidentStatus.RESOLVED)
        .scalar() or 0
    )
    investigating_count = (
        db.query(func.count(Incident.id))
        .filter(Incident.status == IncidentStatus.INVESTIGATING)
        .scalar() or 0
    )
    monitoring_count = (
        db.query(func.count(Incident.id))
        .filter(Incident.status == IncidentStatus.MONITORING)
        .scalar() or 0
    )
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    resolved_30d = (
        db.query(func.count(Incident.id))
        .filter(
            Incident.status == IncidentStatus.RESOLVED,
            Incident.updated_at >= thirty_days_ago,
        )
        .scalar() or 0
    )
    return {
        "open_incidents": open_count,
        "investigating": investigating_count,
        "monitoring": monitoring_count,
        "resolved_30d": resolved_30d,
    }


def get_recent_incidents(db: Session, limit: int = 5) -> list[Incident]:
    return (
        db.query(Incident)
        .order_by(Incident.created_at.desc())
        .limit(limit)
        .all()
    )
