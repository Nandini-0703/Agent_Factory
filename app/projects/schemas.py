

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from app.projects.models import ProjectStatus


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class ProjectPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    status: Optional[ProjectStatus] = None


class ProjectOut(BaseModel):
    id: str
    name: str
    status: ProjectStatus
    owner_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
