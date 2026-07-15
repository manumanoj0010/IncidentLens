import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import User
from app.services.incident_service import get_incident
from app.services.report_service import generate_report, get_report, get_reports

router = APIRouter(prefix="/incidents/{incident_id}/reports", tags=["reports"])


class ReportResponse(BaseModel):
    id: str
    incident_id: str
    executive_summary: str
    timeline_summary: str
    impact: str
    root_cause: str
    supporting_evidence: str
    resolution: str
    preventive_actions: str
    lessons_learned: str
    full_markdown: str
    created_at: str


class ReportsListResponse(BaseModel):
    items: list[ReportResponse]


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def generate(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    result = generate_report(db, incident_id, current_user.id)
    if "error" in result:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result["error"])

    return ReportResponse(**result)


@router.get("", response_model=ReportsListResponse)
def list_reports(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    reports = get_reports(db, incident_id)
    return ReportsListResponse(items=[ReportResponse(**r) for r in reports])


@router.get("/{report_id}", response_model=ReportResponse)
def get_one(
    incident_id: uuid.UUID,
    report_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = get_report(db, report_id)
    if not report or report["incident_id"] != str(incident_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return ReportResponse(**report)
