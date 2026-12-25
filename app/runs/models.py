

import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import (
    Column, String, DateTime,
    Enum, JSON, Integer, Text, ForeignKey
)

from app.database import Base


class RunStatus(str, PyEnum):
    PENDING   = "pending"
    RUNNING   = "running"
    PAUSED    = "paused"
    COMPLETED = "completed"
    FAILED    = "failed"


class WorkflowType(str, PyEnum):
    REQUIREMENTS = "requirements"
    PLANNING     = "planning"
    CODEGEN      = "codegen"


class Run(Base):
    __tablename__ = "runs"

    id            = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id    = Column(String, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_type = Column(Enum(WorkflowType), nullable=False)
    status        = Column(Enum(RunStatus), nullable=False, default=RunStatus.PENDING)
    thread_id     = Column(String, nullable=False)
    document_ids  = Column(JSON, nullable=False, default=list)
    current_node  = Column(String, nullable=True)

    pending_hitl_request = Column(JSON, nullable=True)
    clarification_rounds = Column(Integer, nullable=False, default=0)

    artifact_md_path   = Column(String, nullable=True)
    artifact_json_path = Column(String, nullable=True)

    total_tokens_in  = Column(Integer, nullable=False, default=0)
    total_tokens_out = Column(Integer, nullable=False, default=0)
    total_cost_usd   = Column(String, nullable=False, default="0.0")

    last_error       = Column(Text, nullable=True)
    idempotency_key  = Column(String, nullable=True, unique=True, index=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))


class RunEvent(Base):
    __tablename__ = "run_events"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    run_id     = Column(String, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String, nullable=False, index=True)
    event_type = Column(String, nullable=False)
    payload    = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
