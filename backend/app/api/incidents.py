import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import User
from app.schemas.schemas import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentUpdate,
)
from app.services.incident_service import (
    create_incident,
    delete_incident,
    get_incident,
    get_incident_event_count,
    get_incident_source_count,
    list_incidents,
    update_incident,
)

router = APIRouter(prefix="/incidents", tags=["incidents"])


def _enrich_response(incident, db: Session) -> IncidentResponse:
    return IncidentResponse(
        id=incident.id,
        title=incident.title,
        description=incident.description,
        severity=incident.severity.value,
        status=incident.status.value,
        service_affected=incident.service_affected,
        environment=incident.environment,
        created_by=incident.created_by,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        source_count=get_incident_source_count(db, incident.id),
        event_count=get_incident_event_count(db, incident.id),
    )


@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
def create(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = create_incident(
        db,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        service_affected=payload.service_affected,
        environment=payload.environment,
        created_by=current_user.id,
    )
    return _enrich_response(incident, db)


@router.get("", response_model=IncidentListResponse)
def list_all(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incidents, total = list_incidents(
        db, page=page, page_size=page_size,
        status_filter=status_filter, severity_filter=severity,
    )
    return IncidentListResponse(
        items=[_enrich_response(i, db) for i in incidents],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_one(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return _enrich_response(incident, db)


@router.patch("/{incident_id}", response_model=IncidentResponse)
def update(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    update_data = payload.model_dump(exclude_unset=True)
    updated = update_incident(db, incident, **update_data)
    return _enrich_response(updated, db)


@router.delete("/{incident_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    delete_incident(db, incident)
