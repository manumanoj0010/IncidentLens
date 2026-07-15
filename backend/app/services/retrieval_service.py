"""
Hybrid retrieval service for IncidentLens.

Combines multiple retrieval strategies:
1. SQL event search (keyword, service, severity, time range)
2. Semantic chunk search (pgvector cosine similarity)
3. Similar incident search (aggregate chunk similarity per incident)

This is the core RAG retrieval layer — it assembles context
BEFORE sending anything to an LLM.
"""

import uuid
import structlog
from datetime import datetime

from sqlalchemy import func, text, or_
from sqlalchemy.orm import Session

from app.models.models import DocumentChunk, Event, Incident, IncidentStatus, Source
from app.services.embedding_service import embed_query

logger = structlog.get_logger()


# ---------- Types ----------

class RetrievedEvent:
    def __init__(self, event: Event):
        self.id = str(event.id)
        self.timestamp = event.timestamp.isoformat()
        self.severity = event.severity
        self.service = event.service
        self.message = event.message
        self.trace_id = event.trace_id
        self.host = event.host
        self.source = "event"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "severity": self.severity,
            "service": self.service,
            "message": self.message,
            "trace_id": self.trace_id,
            "host": self.host,
            "source": self.source,
        }


class RetrievedChunk:
    def __init__(self, chunk_data: dict):
        self.chunk_id = chunk_data["chunk_id"]
        self.content = chunk_data["content"]
        self.filename = chunk_data["filename"]
        self.source_type = chunk_data["source_type"]
        self.similarity = chunk_data["similarity"]
        self.source = "document"

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "content": self.content,
            "filename": self.filename,
            "source_type": self.source_type,
            "similarity": self.similarity,
            "source": self.source,
        }


# ---------- SQL Event Retrieval ----------

def search_events_by_keyword(
    db: Session,
    incident_id: uuid.UUID,
    keywords: list[str],
    limit: int = 50,
) -> list[Event]:
    """Search events by keyword match in message field."""
    if not keywords:
        return []

    conditions = [Event.message.ilike(f"%{kw}%") for kw in keywords]
    return (
        db.query(Event)
        .filter(Event.incident_id == incident_id, or_(*conditions))
        .order_by(Event.timestamp.asc())
        .limit(limit)
        .all()
    )


def search_events_by_severity(
    db: Session,
    incident_id: uuid.UUID,
    severities: list[str],
    limit: int = 50,
) -> list[Event]:
    """Get events filtered by severity levels (e.g., ERROR, FATAL)."""
    return (
        db.query(Event)
        .filter(
            Event.incident_id == incident_id,
            Event.severity.in_(severities),
        )
        .order_by(Event.timestamp.asc())
        .limit(limit)
        .all()
    )


def get_events_around_time(
    db: Session,
    incident_id: uuid.UUID,
    target_time: datetime,
    window_minutes: int = 5,
    limit: int = 50,
) -> list[Event]:
    """Get events within a time window around a target timestamp."""
    from datetime import timedelta

    start = target_time - timedelta(minutes=window_minutes)
    end = target_time + timedelta(minutes=window_minutes)

    return (
        db.query(Event)
        .filter(
            Event.incident_id == incident_id,
            Event.timestamp >= start,
            Event.timestamp <= end,
        )
        .order_by(Event.timestamp.asc())
        .limit(limit)
        .all()
    )


# ---------- Semantic Chunk Retrieval ----------

def retrieve_relevant_chunks(
    db: Session,
    query: str,
    incident_id: uuid.UUID | None = None,
    limit: int = 10,
) -> list[dict]:
    """Retrieve semantically relevant document chunks for a query."""
    query_embedding = embed_query(query)
    if query_embedding is None:
        return []

    params: dict = {"embedding": str(query_embedding), "limit": limit}

    incident_filter = ""
    if incident_id:
        incident_filter = "AND dc.incident_id = :incident_id"
        params["incident_id"] = str(incident_id)

    sql = text(f"""
        SELECT
            dc.id,
            dc.content,
            dc.chunk_index,
            dc.source_id,
            dc.incident_id,
            s.filename,
            s.source_type,
            1 - (dc.embedding <=> :embedding::vector) AS similarity
        FROM document_chunks dc
        JOIN sources s ON s.id = dc.source_id
        WHERE dc.embedding IS NOT NULL
        {incident_filter}
        ORDER BY dc.embedding <=> :embedding::vector
        LIMIT :limit
    """)

    result = db.execute(sql, params)
    return [
        {
            "chunk_id": str(row.id),
            "content": row.content,
            "chunk_index": row.chunk_index,
            "source_id": str(row.source_id),
            "incident_id": str(row.incident_id),
            "filename": row.filename,
            "source_type": row.source_type,
            "similarity": round(float(row.similarity), 4),
        }
        for row in result.fetchall()
    ]


# ---------- Similar Incident Search ----------

def find_similar_incidents(
    db: Session,
    incident_id: uuid.UUID,
    limit: int = 5,
) -> list[dict]:
    """
    Find incidents similar to the given one by comparing their
    document chunk embeddings. Aggregates similarity across all
    chunks of each incident.
    """
    # Get the centroid embedding of the current incident's chunks
    # by averaging all chunk embeddings
    sql_centroid = text("""
        SELECT AVG(embedding) AS centroid
        FROM document_chunks
        WHERE incident_id = :incident_id
        AND embedding IS NOT NULL
    """)

    result = db.execute(sql_centroid, {"incident_id": str(incident_id)})
    row = result.fetchone()
    if not row or row.centroid is None:
        # Fallback: no embeddings for this incident, try title-based search
        return _find_similar_by_title(db, incident_id, limit)

    centroid = row.centroid

    # Find other incidents whose chunks are most similar
    sql_similar = text("""
        SELECT
            i.id,
            i.title,
            i.severity,
            i.status,
            i.service_affected,
            i.created_at,
            i.description,
            AVG(1 - (dc.embedding <=> :centroid::vector)) AS avg_similarity,
            MAX(1 - (dc.embedding <=> :centroid::vector)) AS max_similarity,
            COUNT(dc.id) AS matching_chunks
        FROM document_chunks dc
        JOIN incidents i ON i.id = dc.incident_id
        WHERE dc.embedding IS NOT NULL
        AND dc.incident_id != :incident_id
        GROUP BY i.id
        HAVING AVG(1 - (dc.embedding <=> :centroid::vector)) > 0.3
        ORDER BY avg_similarity DESC
        LIMIT :limit
    """)

    results = db.execute(
        sql_similar,
        {
            "centroid": str(centroid),
            "incident_id": str(incident_id),
            "limit": limit,
        },
    )

    return [
        {
            "incident_id": str(r.id),
            "title": r.title,
            "severity": r.severity,
            "status": r.status,
            "service_affected": r.service_affected,
            "description": r.description,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "avg_similarity": round(float(r.avg_similarity), 4),
            "max_similarity": round(float(r.max_similarity), 4),
            "matching_chunks": r.matching_chunks,
        }
        for r in results.fetchall()
    ]


def _find_similar_by_title(
    db: Session,
    incident_id: uuid.UUID,
    limit: int,
) -> list[dict]:
    """Fallback: find similar incidents by title embedding when no chunks exist."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        return []

    query_embedding = embed_query(f"{incident.title} {incident.description or ''}")
    if query_embedding is None:
        return []

    sql = text("""
        SELECT
            i.id,
            i.title,
            i.severity,
            i.status,
            i.service_affected,
            i.created_at,
            i.description,
            AVG(1 - (dc.embedding <=> :embedding::vector)) AS avg_similarity,
            MAX(1 - (dc.embedding <=> :embedding::vector)) AS max_similarity,
            COUNT(dc.id) AS matching_chunks
        FROM document_chunks dc
        JOIN incidents i ON i.id = dc.incident_id
        WHERE dc.embedding IS NOT NULL
        AND dc.incident_id != :incident_id
        GROUP BY i.id
        HAVING AVG(1 - (dc.embedding <=> :embedding::vector)) > 0.3
        ORDER BY avg_similarity DESC
        LIMIT :limit
    """)

    results = db.execute(
        sql,
        {
            "embedding": str(query_embedding),
            "incident_id": str(incident_id),
            "limit": limit,
        },
    )

    return [
        {
            "incident_id": str(r.id),
            "title": r.title,
            "severity": r.severity,
            "status": r.status,
            "service_affected": r.service_affected,
            "description": r.description,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "avg_similarity": round(float(r.avg_similarity), 4),
            "max_similarity": round(float(r.max_similarity), 4),
            "matching_chunks": r.matching_chunks,
        }
        for r in results.fetchall()
    ]


# ---------- Hybrid Retrieval (combines all strategies) ----------

def hybrid_retrieve(
    db: Session,
    query: str,
    incident_id: uuid.UUID,
    max_events: int = 30,
    max_chunks: int = 10,
) -> dict:
    """
    Perform hybrid retrieval for an investigation query.

    Combines:
    1. Keyword-matched events from the incident
    2. Error/fatal severity events
    3. Semantically similar document chunks (runbooks, docs, reports)

    Returns a structured context dict ready for LLM consumption.
    """
    # Extract keywords from the query for SQL search
    keywords = _extract_keywords(query)

    # 1. Keyword-matched events
    keyword_events = search_events_by_keyword(db, incident_id, keywords, limit=max_events)

    # 2. Error/fatal events (always useful context)
    error_events = search_events_by_severity(
        db, incident_id, ["ERROR", "FATAL", "WARN"], limit=20,
    )

    # Deduplicate events
    seen_ids: set[str] = set()
    all_events: list[dict] = []
    for ev in keyword_events + error_events:
        eid = str(ev.id)
        if eid not in seen_ids:
            seen_ids.add(eid)
            all_events.append(RetrievedEvent(ev).to_dict())

    # Sort by timestamp
    all_events.sort(key=lambda e: e["timestamp"])

    # 3. Semantic chunk search (current incident)
    incident_chunks = retrieve_relevant_chunks(
        db, query, incident_id=incident_id, limit=max_chunks,
    )

    # 4. Cross-incident chunk search (historical knowledge)
    cross_chunks = retrieve_relevant_chunks(
        db, query, incident_id=None, limit=5,
    )
    # Filter out chunks from current incident
    cross_chunks = [
        c for c in cross_chunks
        if c["incident_id"] != str(incident_id)
    ]

    return {
        "query": query,
        "incident_id": str(incident_id),
        "events": all_events[:max_events],
        "event_count": len(all_events),
        "incident_chunks": [RetrievedChunk(c).to_dict() for c in incident_chunks],
        "cross_incident_chunks": [RetrievedChunk(c).to_dict() for c in cross_chunks],
    }


def _extract_keywords(query: str) -> list[str]:
    """Extract meaningful keywords from a query for SQL search."""
    stop_words = {
        "what", "why", "how", "when", "where", "which", "who",
        "did", "does", "do", "is", "are", "was", "were", "been",
        "the", "a", "an", "and", "or", "but", "in", "on", "at",
        "to", "for", "of", "with", "by", "from", "this", "that",
        "it", "has", "have", "had", "can", "could", "should",
        "would", "will", "shall", "may", "might", "must",
        "before", "after", "about", "between",
    }
    words = query.lower().split()
    keywords = [w for w in words if w not in stop_words and len(w) > 2]
    return keywords[:10]  # Limit to avoid overly broad SQL queries
