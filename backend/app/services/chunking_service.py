"""
Document chunking service for IncidentLens.

Splits documents (runbooks, architecture docs, incident reports)
into overlapping chunks suitable for embedding and retrieval.
"""

import uuid
import re
import structlog

from sqlalchemy.orm import Session

from app.models.models import DocumentChunk, Source

logger = structlog.get_logger()

# Chunking parameters
CHUNK_SIZE = 512        # target tokens per chunk
CHUNK_OVERLAP = 64      # overlap tokens between chunks
APPROX_CHARS_PER_TOKEN = 4  # rough estimate for splitting without tiktoken


def chunk_document(content: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[dict]:
    """
    Split document content into overlapping chunks.

    Returns list of dicts with 'content', 'chunk_index', 'token_count'.
    Uses paragraph-aware splitting to avoid breaking mid-sentence.
    """
    if not content or not content.strip():
        return []

    # Split by paragraphs first (double newline or markdown headers)
    paragraphs = re.split(r"\n{2,}|\n(?=#)", content.strip())
    paragraphs = [p.strip() for p in paragraphs if p.strip()]

    chunks: list[dict] = []
    current_chunk: list[str] = []
    current_length = 0
    chunk_index = 0

    for para in paragraphs:
        para_tokens = _estimate_tokens(para)

        # If a single paragraph exceeds chunk_size, split it by sentences
        if para_tokens > chunk_size:
            # Flush current chunk first
            if current_chunk:
                text = "\n\n".join(current_chunk)
                chunks.append({
                    "content": text,
                    "chunk_index": chunk_index,
                    "token_count": _estimate_tokens(text),
                })
                chunk_index += 1
                # Keep overlap
                current_chunk = _get_overlap_paragraphs(current_chunk, overlap)
                current_length = sum(_estimate_tokens(p) for p in current_chunk)

            # Split the large paragraph by sentences
            sentence_chunks = _split_large_paragraph(para, chunk_size, overlap)
            for sc in sentence_chunks:
                chunks.append({
                    "content": sc,
                    "chunk_index": chunk_index,
                    "token_count": _estimate_tokens(sc),
                })
                chunk_index += 1
            current_chunk = []
            current_length = 0
            continue

        # Would adding this paragraph exceed chunk_size?
        if current_length + para_tokens > chunk_size and current_chunk:
            text = "\n\n".join(current_chunk)
            chunks.append({
                "content": text,
                "chunk_index": chunk_index,
                "token_count": _estimate_tokens(text),
            })
            chunk_index += 1
            # Keep overlap
            current_chunk = _get_overlap_paragraphs(current_chunk, overlap)
            current_length = sum(_estimate_tokens(p) for p in current_chunk)

        current_chunk.append(para)
        current_length += para_tokens

    # Flush remaining
    if current_chunk:
        text = "\n\n".join(current_chunk)
        chunks.append({
            "content": text,
            "chunk_index": chunk_index,
            "token_count": _estimate_tokens(text),
        })

    return chunks


def store_chunks(
    db: Session,
    chunks: list[dict],
    source_id: uuid.UUID,
    incident_id: uuid.UUID,
) -> int:
    """Store document chunks in the database. Returns count."""
    db_chunks = [
        DocumentChunk(
            source_id=source_id,
            incident_id=incident_id,
            chunk_index=c["chunk_index"],
            content=c["content"],
            token_count=c["token_count"],
        )
        for c in chunks
    ]
    db.add_all(db_chunks)
    db.commit()
    return len(db_chunks)


def get_chunks_for_source(db: Session, source_id: uuid.UUID) -> list[DocumentChunk]:
    """Get all chunks for a source, ordered by index."""
    return (
        db.query(DocumentChunk)
        .filter(DocumentChunk.source_id == source_id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )


def get_unembedded_chunks(db: Session, limit: int = 100) -> list[DocumentChunk]:
    """Get chunks that haven't been embedded yet."""
    return (
        db.query(DocumentChunk)
        .filter(DocumentChunk.embedding.is_(None))
        .order_by(DocumentChunk.created_at)
        .limit(limit)
        .all()
    )


# ---------- Helpers ----------


def _estimate_tokens(text: str) -> int:
    """Rough token estimate. Good enough for chunking boundaries."""
    return max(1, len(text) // APPROX_CHARS_PER_TOKEN)


def _get_overlap_paragraphs(paragraphs: list[str], overlap_tokens: int) -> list[str]:
    """Get the last N paragraphs that fit within overlap_tokens."""
    result: list[str] = []
    total = 0
    for para in reversed(paragraphs):
        tokens = _estimate_tokens(para)
        if total + tokens > overlap_tokens:
            break
        result.insert(0, para)
        total += tokens
    return result


def _split_large_paragraph(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split a large paragraph into sentence-based chunks."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        s_tokens = _estimate_tokens(sentence)
        if current_len + s_tokens > chunk_size and current:
            chunks.append(" ".join(current))
            # Overlap: keep last few sentences
            overlap_sents: list[str] = []
            overlap_len = 0
            for s in reversed(current):
                st = _estimate_tokens(s)
                if overlap_len + st > overlap:
                    break
                overlap_sents.insert(0, s)
                overlap_len += st
            current = overlap_sents
            current_len = overlap_len

        current.append(sentence)
        current_len += s_tokens

    if current:
        chunks.append(" ".join(current))

    return chunks
