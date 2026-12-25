

from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.documents.models import ParseStatus


class DocumentOut(BaseModel):
    id: str
    project_id: str
    filename: str
    mime_type: str
    kind: str
    parse_status: ParseStatus
    section_count: int
    chunk_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    parse_status: ParseStatus
    already_existed: bool = False


class SectionOut(BaseModel):
    id: str
    section_index: int
    title: Optional[str]
    page: int
    chunk_count: int
    content_preview: Optional[str]

    class Config:
        from_attributes = True
