

import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, Enum as SAEnum, ForeignKey
from app.database import Base


class ParseStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    filename = Column(String, nullable=False)
    extension = Column(String, nullable=False)
    mime_type = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    content_hash = Column(String, nullable=False, unique=True, index=True)
    kind = Column(String, default="other")
    parse_status = Column(SAEnum(ParseStatus), default=ParseStatus.pending)
    section_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    error_message = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class DocumentSection(Base):
    __tablename__ = "document_sections"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String, ForeignKey("documents.id"), nullable=False)
    project_id = Column(String, nullable=False)
    section_index = Column(Integer, nullable=False)
    title = Column(String, nullable=True)
    page = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    content_preview = Column(String, nullable=True)
