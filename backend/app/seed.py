"""
Seed script for IncidentLens demo data.

Creates a demo user, incidents, and uploads demo evidence files.
Run after migrations: python -m app.seed
"""

import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database import SessionLocal, engine
from app.models.models import (
    Base,
    Event,
    Hypothesis,
    Incident,
    IncidentStatus,
    Severity,
    Source,
    SourceType,
    User,
)
from app.services.auth_service import hash_password
from app.services.log_parser import parse_log_content, store_events

DEMO_DATA_DIR = Path("/demo-data") if Path("/demo-data").exists() else Path(__file__).parent.parent.parent / "demo-data"
UPLOADS_DIR = Path("/app/uploads") if Path("/app/uploads").exists() else Path(__file__).parent.parent / "uploads"


def seed():
    """Populate the database with demo data."""
    db = SessionLocal()

    try:
        # Check if already seeded
        existing_user = db.query(User).filter(User.email == "demo@incidentlens.dev").first()
        if existing_user:
            print("Database already seeded. Skipping.")
            return

        print("Seeding database...")

        # 1. Create demo user
        user = User(
            email="demo@incidentlens.dev",
            hashed_password=hash_password("demo1234"),
            full_name="Demo Engineer",
        )
        db.add(user)
        db.flush()
        print(f"  Created user: {user.email}")

        # 2. Create primary incident
        incident = Incident(
            title="Payroll Export Failure",
            description="Payroll export worker failed with database connection timeout. "
                       "The mongo-connector service was deployed 3 minutes before the failure, "
                       "resetting all database connections. The worker started before the connection pool warmed up.",
            severity=Severity.SEV2,
            status=IncidentStatus.INVESTIGATING,
            service_affected="payroll-worker",
            environment="production",
            created_by=user.id,
        )
        db.add(incident)
        db.flush()
        print(f"  Created incident: {incident.title}")

        # 3. Create historical incident (for similarity search)
        historical = Incident(
            title="Payroll Export Delay Due to MongoDB Failover",
            description="Payroll export job failed during a scheduled MongoDB maintenance window.",
            severity=Severity.SEV3,
            status=IncidentStatus.RESOLVED,
            service_affected="payroll-worker",
            environment="production",
            created_by=user.id,
            created_at=datetime(2023, 11, 2, 8, 0, tzinfo=timezone.utc),
        )
        db.add(historical)
        db.flush()
        print(f"  Created historical incident: {historical.title}")

        # 4. Upload demo files as sources
        source_files = [
            ("payroll-worker.log", SourceType.WORKER_LOG, incident.id),
            ("application.log", SourceType.APPLICATION_LOG, incident.id),
            ("deployment.json", SourceType.DEPLOYMENT, incident.id),
            ("alert.json", SourceType.ALERT, incident.id),
            ("runbook-payroll.md", SourceType.RUNBOOK, incident.id),
            ("architecture-payroll.md", SourceType.ARCHITECTURE_DOC, incident.id),
            ("historical-incident.md", SourceType.INCIDENT_REPORT, historical.id),
        ]

        for filename, source_type, inc_id in source_files:
            src_path = DEMO_DATA_DIR / filename
            if not src_path.exists():
                print(f"  WARNING: {filename} not found, skipping")
                continue

            # Copy file to uploads dir
            upload_dir = UPLOADS_DIR / str(inc_id)
            upload_dir.mkdir(parents=True, exist_ok=True)
            dest_path = upload_dir / filename

            content = src_path.read_text()
            dest_path.write_text(content)

            source = Source(
                incident_id=inc_id,
                filename=filename,
                source_type=source_type,
                file_path=str(dest_path),
                file_size=len(content.encode()),
                mime_type="text/plain" if filename.endswith((".log", ".md")) else "application/json",
                processed=True,
            )
            db.add(source)
            db.flush()

            # Parse log files into events
            if source_type in (SourceType.WORKER_LOG, SourceType.APPLICATION_LOG, SourceType.ALERT, SourceType.DEPLOYMENT):
                from app.services.log_parser import parse_log_content, store_events
                events = parse_log_content(content, source)
                if events:
                    store_events(db, events, inc_id, source.id)
                    print(f"  Parsed {len(events)} events from {filename}")

            print(f"  Added source: {filename} ({source_type.value})")

        # 5. Add a leading hypothesis
        hypothesis = Hypothesis(
            incident_id=incident.id,
            title="Worker started before database connection pool readiness",
            description="The mongo-connector service was deployed at 08:38:05, resetting all database connections. "
                       "The payroll worker job started at 08:41:02, only ~3 minutes after deployment. "
                       "The mongo-connector connection pool takes ~60 seconds to warm up after restart, "
                       "but during rolling updates existing connections are terminated immediately. "
                       "The worker did not wait for mongo-connector readiness before attempting database operations.",
            confidence_level="Medium-High",
            confidence_score=72,
            supporting_evidence='["Deployment at 08:38:05 (3 min before failure)", "Worker logs show connection timeout at 08:41:08", "Architecture doc confirms 60s warmup time", "Runbook identifies this as known failure mode"]',
            missing_evidence='["Database readiness probe logs", "mongo-connector metrics during window"]',
            is_leading=True,
            status="investigating",
        )
        db.add(hypothesis)
        db.flush()
        print(f"  Added hypothesis: {hypothesis.title}")

        db.commit()
        print("\nSeed complete! Login with: demo@incidentlens.dev / demo1234")

    except Exception as e:
        db.rollback()
        print(f"Error during seeding: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
