import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import Event, User
from app.services.incident_service import get_incident

router = APIRouter(prefix="/incidents/{incident_id}/events", tags=["events"])


class EventResponse(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    source_id: uuid.UUID | None
    timestamp: datetime
    severity: str | None
    service: str | None
    message: str
    trace_id: str | None
    host: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class EventListResponse(BaseModel):
    items: list[EventResponse]
    total: int


@router.get("", response_model=EventListResponse)
def list_events(
    incident_id: uuid.UUID,
    severity: str | None = Query(default=None),
    service: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    query = db.query(Event).filter(Event.incident_id == incident_id)

    if severity:
        query = query.filter(Event.severity == severity.upper())
    if service:
        query = query.filter(Event.service == service)

    total = query.count()
    events = (
        query.order_by(Event.timestamp.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return EventListResponse(
        items=[
            EventResponse(
                id=e.id,
                incident_id=e.incident_id,
                source_id=e.source_id,
                timestamp=e.timestamp,
                severity=e.severity,
                service=e.service,
                message=e.message,
                trace_id=e.trace_id,
                host=e.host,
                created_at=e.created_at,
            )
            for e in events
        ],
        total=total,
    )


@router.get("/services", response_model=list[str])
def list_event_services(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get distinct service names from events for filtering."""
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    results = (
        db.query(Event.service)
        .filter(Event.incident_id == incident_id, Event.service.isnot(None))
        .distinct()
        .all()
    )
    return [r[0] for r in results]
