import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import User
from app.services.embedding_service import embed_query, search_similar_chunks
from app.services.incident_service import get_incident
from app.services.retrieval_service import find_similar_incidents, hybrid_retrieve

router = APIRouter(prefix="/search", tags=["search"])


# ---------- Semantic Search ----------

class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    incident_id: uuid.UUID | None = None
    limit: int = Field(default=10, ge=1, le=50)


class ChunkResult(BaseModel):
    chunk_id: str
    content: str
    chunk_index: int
    source_id: str
    incident_id: str
    filename: str
    source_type: str
    similarity: float


class SearchResponse(BaseModel):
    results: list[ChunkResult]
    query: str


@router.post("", response_model=SearchResponse)
def semantic_search(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query_embedding = embed_query(payload.query)
    if query_embedding is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding service unavailable. Ensure OPENAI_API_KEY is configured.",
        )

    results = search_similar_chunks(
        db,
        query_embedding=query_embedding,
        incident_id=payload.incident_id,
        limit=payload.limit,
    )

    return SearchResponse(
        results=[ChunkResult(**r) for r in results],
        query=payload.query,
    )


# ---------- Similar Incidents ----------

class SimilarIncidentResult(BaseModel):
    incident_id: str
    title: str
    severity: str
    status: str
    service_affected: str | None
    description: str | None
    created_at: str | None
    avg_similarity: float
    max_similarity: float
    matching_chunks: int


class SimilarIncidentsResponse(BaseModel):
    incident_id: str
    similar: list[SimilarIncidentResult]


@router.get(
    "/similar/{incident_id}",
    response_model=SimilarIncidentsResponse,
)
def get_similar_incidents(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    similar = find_similar_incidents(db, incident_id, limit=5)

    return SimilarIncidentsResponse(
        incident_id=str(incident_id),
        similar=[SimilarIncidentResult(**s) for s in similar],
    )


# ---------- Hybrid Retrieval ----------

class RetrieveRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    incident_id: uuid.UUID


class RetrievedEventItem(BaseModel):
    id: str
    timestamp: str
    severity: str | None
    service: str | None
    message: str
    trace_id: str | None
    host: str | None
    source: str


class RetrievedChunkItem(BaseModel):
    chunk_id: str
    content: str
    filename: str
    source_type: str
    similarity: float
    source: str


class RetrievalResponse(BaseModel):
    query: str
    incident_id: str
    events: list[RetrievedEventItem]
    event_count: int
    incident_chunks: list[RetrievedChunkItem]
    cross_incident_chunks: list[RetrievedChunkItem]


@router.post("/retrieve", response_model=RetrievalResponse)
def retrieve_context(
    payload: RetrieveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, payload.incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    context = hybrid_retrieve(db, payload.query, payload.incident_id)

    return RetrievalResponse(
        query=context["query"],
        incident_id=context["incident_id"],
        events=[RetrievedEventItem(**e) for e in context["events"]],
        event_count=context["event_count"],
        incident_chunks=[RetrievedChunkItem(**c) for c in context["incident_chunks"]],
        cross_incident_chunks=[RetrievedChunkItem(**c) for c in context["cross_incident_chunks"]],
    )
