"""
Background task processing for IncidentLens.

Uses FastAPI's BackgroundTasks for Phase 3+.
Can be swapped to Celery/Redis in production if needed.
"""

import uuid
import structlog
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.models import Source, SourceType
from app.services.log_parser import parse_log_content, store_events
from app.services.chunking_service import chunk_document, store_chunks
from app.services.embedding_service import embed_source_chunks
from app.services.upload_service import get_source_content

logger = structlog.get_logger()

# Source types that contain parseable log content
LOG_TYPES = {
    SourceType.APPLICATION_LOG,
    SourceType.WORKER_LOG,
    SourceType.ALERT,
    SourceType.DEPLOYMENT,
}

# Source types that should be chunked and embedded
DOC_TYPES = {
    SourceType.RUNBOOK,
    SourceType.ARCHITECTURE_DOC,
    SourceType.INCIDENT_REPORT,
}


def process_source(source_id: uuid.UUID) -> None:
    """
    Background task to process an uploaded source file.
    - Log types: parse and extract structured events
    - Doc types: chunk, then generate embeddings
    """
    db: Session = SessionLocal()
    try:
        source = db.query(Source).filter(Source.id == source_id).first()
        if not source:
            logger.warning("process_source.not_found", source_id=str(source_id))
            return

        logger.info(
            "process_source.start",
            source_id=str(source_id),
            filename=source.filename,
            source_type=source.source_type.value,
        )

        content = get_source_content(source)

        # Parse log-type files into structured events
        if source.source_type in LOG_TYPES:
            if content:
                events = parse_log_content(content, source)
                if events:
                    count = store_events(db, events, source.incident_id, source.id)
                    logger.info(
                        "process_source.events_stored",
                        source_id=str(source_id),
                        event_count=count,
                    )
                else:
                    logger.info("process_source.no_events_parsed", source_id=str(source_id))
            else:
                logger.warning("process_source.no_content", source_id=str(source_id))

        # Chunk and embed doc-type files
        if source.source_type in DOC_TYPES:
            if content:
                chunks = chunk_document(content)
                if chunks:
                    chunk_count = store_chunks(db, chunks, source.id, source.incident_id)
                    logger.info(
                        "process_source.chunks_stored",
                        source_id=str(source_id),
                        chunk_count=chunk_count,
                    )

                    # Generate embeddings (non-blocking; skips if no API key)
                    embedded = embed_source_chunks(db, source.id)
                    logger.info(
                        "process_source.embeddings_generated",
                        source_id=str(source_id),
                        embedded_count=embedded,
                    )
                else:
                    logger.info("process_source.no_chunks", source_id=str(source_id))
            else:
                logger.warning("process_source.no_content", source_id=str(source_id))

        # Mark as processed
        source.processed = True
        db.commit()

        logger.info("process_source.complete", source_id=str(source_id))
    except Exception as exc:
        logger.error("process_source.failed", source_id=str(source_id), error=str(exc))
        db.rollback()
    finally:
        db.close()
