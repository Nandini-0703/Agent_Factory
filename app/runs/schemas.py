

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.runs.models import RunStatus, WorkflowType


class RunResponse(BaseModel):
    id: str
    project_id: str
    workflow_type: WorkflowType
    status: RunStatus
    current_node: Optional[str] = None
    clarification_rounds: int
    total_tokens_in: int
    total_tokens_out: int
    total_cost_usd: str
    last_error: Optional[str] = None
    artifact_md_path: Optional[str] = None
    artifact_json_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TriggerRequirementsRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=1, description="List of document IDs to process")
