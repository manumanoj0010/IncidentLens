import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import DocumentChunk, Source, User
from app.schemas.schemas import SourceListResponse, SourceResponse, SourceTypeStr
from app.services.incident_service import get_incident
from app.services.task_processor import process_source
from app.services.upload_service import (
    delete_source,
    get_source,
    list_sources,
    save_upload,
    validate_file,
)

router = APIRouter(prefix="/incidents/{incident_id}/sources", tags=["sources"])


def _source_response(source: Source, db: Session) -> SourceResponse:
    chunk_count = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.source_id == source.id)
        .scalar() or 0
    )
    embedded_count = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.source_id == source.id, DocumentChunk.embedding.isnot(None))
        .scalar() or 0
    )
    return SourceResponse(
        id=source.id,
        incident_id=source.incident_id,
        filename=source.filename,
        source_type=source.source_type.value,
        file_size=source.file_size,
        mime_type=source.mime_type,
        processed=source.processed,
        chunk_count=chunk_count,
        embedded_count=embedded_count,
        created_at=source.created_at,
    )

router = APIRouter(prefix="/incidents/{incident_id}/sources", tags=["sources"])


@router.post("", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
async def upload_source(
    incident_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    source_type: SourceTypeStr = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify incident exists
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    # Validate file
    error = validate_file(file)
    if error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error)

    # Save file
    try:
        source = await save_upload(
            db,
            file=file,
            incident_id=incident_id,
            source_type=source_type,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e))

    # Queue background processing
    background_tasks.add_task(process_source, source.id)

    return _source_response(source, db)


@router.get("", response_model=SourceListResponse)
def list_incident_sources(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(db, incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    sources = list_sources(db, incident_id)
    return SourceListResponse(
        items=[_source_response(s, db) for s in sources],
        total=len(sources),
    )


@router.get("/{source_id}", response_model=SourceResponse)
def get_one_source(
    incident_id: uuid.UUID,
    source_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    source = get_source(db, source_id)
    if not source or source.incident_id != incident_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    return _source_response(source, db)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_one_source(
    incident_id: uuid.UUID,
    source_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    source = get_source(db, source_id)
    if not source or source.incident_id != incident_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    delete_source(db, source)
