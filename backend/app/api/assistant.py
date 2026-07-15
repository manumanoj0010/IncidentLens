import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import User
from app.services.incident_service import get_incident
from app.services.llm_service import ask_investigation_question, get_query_history

router = APIRouter(prefix="/incidents/{incident_id}/assistant", tags=["assistant"])


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AskResponse(BaseModel):
    id: str
    question: str
    answer: str
    citations: list[str]
    confidence: str | None
    context_events_used: int
    context_chunks_used: int
    created_at: str


class QueryHistoryItem(BaseModel):
    id: str
    question: str
    answer: str
    citations: list[str]
    confidence: str | None
    context_events_used: int
    context_chunks_used: int
    created_at: str


class QueryHistoryResponse(BaseModel):
    items: list[QueryHistoryItem]


@router.post("/ask", response_model=AskResponse)
def ask(
    incident_id: uuid.UUID,
    payload: AskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    result = ask_investigation_question(
        db,
        incident_id=incident_id,
        user_id=current_user.id,
        question=payload.question,
    )

    if "error" in result:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result["error"])

    return AskResponse(**result)


@router.get("/history", response_model=QueryHistoryResponse)
def history(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    queries = get_query_history(db, incident_id)
    return QueryHistoryResponse(
        items=[QueryHistoryItem(**q) for q in queries],
    )
