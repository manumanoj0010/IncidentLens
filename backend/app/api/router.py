from fastapi import APIRouter

from app.api.assistant import router as assistant_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.hypotheses import router as hypotheses_router
from app.api.incidents import router as incidents_router
from app.api.reports import router as reports_router
from app.api.search import router as search_router
from app.api.sources import router as sources_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(incidents_router)
api_router.include_router(sources_router)
api_router.include_router(events_router)
api_router.include_router(assistant_router)
api_router.include_router(hypotheses_router)
api_router.include_router(reports_router)
api_router.include_router(search_router)
api_router.include_router(dashboard_router)

# Health is top-level, not under /api/v1
