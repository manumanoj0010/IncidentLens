"""
Embedding service for IncidentLens.

Uses OpenAI's text-embedding-3-small model to generate vector embeddings
for document chunks. Embeddings are stored in pgvector for similarity search.
"""

import uuid
import structlog
from openai import OpenAI

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.models import DocumentChunk

logger = structlog.get_logger()

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
MAX_BATCH_SIZE = 100  # OpenAI allows up to 2048, but keep batches manageable


def get_openai_client() -> OpenAI | None:
    """Get OpenAI client if API key is configured."""
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    return OpenAI(api_key=settings.openai_api_key)


def generate_embeddings(texts: list[str]) -> list[list[float]] | None:
    """
    Generate embeddings for a list of texts using OpenAI.
    Returns None if the API key is not configured.
    """
    client = get_openai_client()
    if not client:
        logger.warning("embedding.no_api_key", msg="OpenAI API key not configured, skipping embeddings")
        return None

    if not texts:
        return []

    try:
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=texts,
            dimensions=EMBEDDING_DIMENSIONS,
        )
        return [item.embedding for item in response.data]
    except Exception as exc:
        logger.error("embedding.api_error", error=str(exc))
        return None


def embed_chunks(db: Session, chunks: list[DocumentChunk]) -> int:
    """
    Generate and store embeddings for a batch of document chunks.
    Returns the number of chunks successfully embedded.
    """
    if not chunks:
        return 0

    texts = [chunk.content for chunk in chunks]
    embeddings = generate_embeddings(texts)

    if embeddings is None:
        return 0

    count = 0
    for chunk, embedding in zip(chunks, embeddings):
        chunk.embedding = embedding
        count += 1

    db.commit()
    logger.info("embedding.batch_complete", count=count)
    return count


def embed_source_chunks(db: Session, source_id: uuid.UUID) -> int:
    """Embed all un-embedded chunks for a specific source."""
    chunks = (
        db.query(DocumentChunk)
        .filter(
            DocumentChunk.source_id == source_id,
            DocumentChunk.embedding.is_(None),
        )
        .order_by(DocumentChunk.chunk_index)
        .all()
    )

    if not chunks:
        return 0

    total = 0
    # Process in batches
    for i in range(0, len(chunks), MAX_BATCH_SIZE):
        batch = chunks[i : i + MAX_BATCH_SIZE]
        total += embed_chunks(db, batch)

    return total


def embed_query(query: str) -> list[float] | None:
    """Generate embedding for a search query."""
    client = get_openai_client()
    if not client:
        return None

    try:
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=[query],
            dimensions=EMBEDDING_DIMENSIONS,
        )
        return response.data[0].embedding
    except Exception as exc:
        logger.error("embedding.query_error", error=str(exc))
        return None


def search_similar_chunks(
    db: Session,
    query_embedding: list[float],
    incident_id: uuid.UUID | None = None,
    limit: int = 10,
) -> list[dict]:
    """
    Search for document chunks similar to the query embedding.
    Uses pgvector's cosine distance for similarity.
    """
    from sqlalchemy import text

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
    rows = result.fetchall()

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
        for row in rows
    ]
