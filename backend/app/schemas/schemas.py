import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ---------- Health ----------

class HealthResponse(BaseModel):
    status: str
    version: str
    database: str


# ---------- Incidents ----------

SeverityType = Literal["SEV-1", "SEV-2", "SEV-3", "SEV-4"]
IncidentStatusType = Literal["investigating", "identified", "monitoring", "resolved"]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    severity: SeverityType
    service_affected: str | None = Field(default=None, max_length=255)
    environment: str = Field(default="production", max_length=50)


class IncidentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    severity: SeverityType | None = None
    status: IncidentStatusType | None = None
    service_affected: str | None = Field(default=None, max_length=255)
    environment: str | None = Field(default=None, max_length=50)


class IncidentResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    severity: str
    status: str
    service_affected: str | None
    environment: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    source_count: int = 0
    event_count: int = 0

    model_config = {"from_attributes": True}


class IncidentListResponse(BaseModel):
    items: list[IncidentResponse]
    total: int
    page: int
    page_size: int


# ---------- Dashboard ----------

class DashboardStats(BaseModel):
    open_incidents: int
    investigating: int
    monitoring: int
    resolved_30d: int


class RecentIncident(BaseModel):
    id: uuid.UUID
    title: str
    severity: str
    status: str
    service_affected: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardResponse(BaseModel):
    stats: DashboardStats
    recent_incidents: list[RecentIncident]


# ---------- Sources ----------

SourceTypeStr = Literal[
    "application_log", "worker_log", "alert", "deployment",
    "runbook", "architecture_doc", "incident_report",
]


class SourceResponse(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    filename: str
    source_type: str
    file_size: int
    mime_type: str | None
    processed: bool
    chunk_count: int = 0
    embedded_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class SourceListResponse(BaseModel):
    items: list[SourceResponse]
    total: int
