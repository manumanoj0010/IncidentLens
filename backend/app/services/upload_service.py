import os
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.models.models import Source, SourceType

UPLOAD_DIR = Path("/app/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".log", ".txt", ".json", ".csv", ".md", ".pdf"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


def validate_file(file: UploadFile) -> str | None:
    """Returns error message or None if valid."""
    if not file.filename:
        return "Filename is required"

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return f"File type '{ext}' not allowed. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"

    return None


def get_mime_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    mime_map = {
        ".log": "text/plain",
        ".txt": "text/plain",
        ".json": "application/json",
        ".csv": "text/csv",
        ".md": "text/markdown",
        ".pdf": "application/pdf",
    }
    return mime_map.get(ext, "application/octet-stream")


async def save_upload(
    db: Session,
    *,
    file: UploadFile,
    incident_id: uuid.UUID,
    source_type: str,
) -> Source:
    """Save uploaded file to disk and create DB record."""
    # Create incident-specific directory
    incident_dir = UPLOAD_DIR / str(incident_id)
    incident_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename to avoid collisions
    file_id = uuid.uuid4()
    ext = Path(file.filename or "file").suffix.lower()
    stored_filename = f"{file_id}{ext}"
    file_path = incident_dir / stored_filename

    # Stream file to disk
    total_size = 0
    with open(file_path, "wb") as f:
        while chunk := await file.read(8192):
            total_size += len(chunk)
            if total_size > MAX_FILE_SIZE:
                # Clean up partial file
                os.unlink(file_path)
                raise ValueError(f"File exceeds maximum size of {MAX_FILE_SIZE // (1024*1024)}MB")
            f.write(chunk)

    # Create database record
    source = Source(
        incident_id=incident_id,
        filename=file.filename or "unnamed",
        source_type=SourceType(source_type),
        file_path=str(file_path),
        file_size=total_size,
        mime_type=get_mime_type(file.filename or ""),
        processed=False,
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    return source


def get_source(db: Session, source_id: uuid.UUID) -> Source | None:
    return db.query(Source).filter(Source.id == source_id).first()


def list_sources(db: Session, incident_id: uuid.UUID) -> list[Source]:
    return (
        db.query(Source)
        .filter(Source.incident_id == incident_id)
        .order_by(Source.created_at.desc())
        .all()
    )


def delete_source(db: Session, source: Source) -> None:
    # Remove file from disk
    if os.path.exists(source.file_path):
        os.unlink(source.file_path)
    db.delete(source)
    db.commit()


def get_source_content(source: Source) -> str | None:
    """Read text content of a source file. Returns None for binary files."""
    if source.mime_type == "application/pdf":
        return None  # PDF parsing will be handled in Phase 4
    try:
        with open(source.file_path, "r", encoding="utf-8") as f:
            return f.read()
    except (UnicodeDecodeError, FileNotFoundError):
        return None
