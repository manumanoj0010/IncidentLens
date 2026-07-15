import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import User
from app.services.incident_service import get_incident
from app.services.hypothesis_service import (
    generate_hypotheses,
    get_hypotheses,
    update_hypothesis_status,
)

router = APIRouter(prefix="/incidents/{incident_id}/hypotheses", tags=["hypotheses"])


class HypothesisResponse(BaseModel):
    id: str
    title: str
    description: str
    confidence_level: str
    confidence_score: int
    confidence_explanation: str | None = None
    supporting_evidence: list[str]
    missing_evidence: list[str]
    is_leading: bool
    status: str
    created_at: str | None = None


class HypothesesListResponse(BaseModel):
    items: list[HypothesisResponse]


class StatusUpdateRequest(BaseModel):
    status: str = Field(pattern=r"^(proposed|investigating|confirmed|rejected)$")


@router.post("/generate", response_model=HypothesesListResponse)
def generate(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    results = generate_hypotheses(db, incident_id)
    return HypothesesListResponse(items=[HypothesisResponse(**h) for h in results])


@router.get("", response_model=HypothesesListResponse)
def list_hypotheses(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    hypotheses = get_hypotheses(db, incident_id)
    return HypothesesListResponse(items=[HypothesisResponse(**h) for h in hypotheses])


@router.patch("/{hypothesis_id}/status", response_model=HypothesisResponse)
def update_status(
    incident_id: uuid.UUID,
    hypothesis_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = update_hypothesis_status(db, hypothesis_id, payload.status)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hypothesis not found")
    return HypothesisResponse(**result)
