from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.models import User
from app.schemas.schemas import (
    DashboardResponse,
    DashboardStats,
    RecentIncident,
)
from app.services.incident_service import get_dashboard_stats, get_recent_incidents

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResponse)
def dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = get_dashboard_stats(db)
    recent = get_recent_incidents(db)

    return DashboardResponse(
        stats=DashboardStats(**stats),
        recent_incidents=[
            RecentIncident(
                id=i.id,
                title=i.title,
                severity=i.severity.value,
                status=i.status.value,
                service_affected=i.service_affected,
                created_at=i.created_at,
            )
            for i in recent
        ],
    )
