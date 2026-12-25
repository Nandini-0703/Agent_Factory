

from typing import Annotated, Any
from typing_extensions import TypedDict
from langgraph.graph import add_messages 


class ClarificationQuestion(TypedDict):
    id: str
    question: str
    context: str


class ClarificationAnswer(TypedDict):
    id: str
    answer: str


class ClarificationRound(TypedDict):
    request_id: str
    questions: list[ClarificationQuestion]
    answers: list[ClarificationAnswer]


class RequirementsOutput(TypedDict):
    goals: list[str]
    personas: list[str]
    functional_requirements: list[str]
    non_functional_requirements: list[str]
    constraints: list[str]
    out_of_scope: list[str]
    open_questions: list[str]


class WorkflowState(TypedDict):
    # --- Identity ---
    run_id: str
    project_id: str
    document_ids: list[str]

    # --- Document content loaded from disk ---
    raw_documents: Annotated[list[dict], "list of {doc_id, filename, content}"]

    # --- LLM conversation history ---
    messages: Annotated[list[Any], add_messages]

    # --- Reflection / self-critique ---
    draft_requirements: RequirementsOutput | None
    gaps_found: list[str]
    reflection_passed: bool

    # --- HITL clarification ---
    clarification_rounds: list[ClarificationRound]
    clarification_round_count: int
    max_clarification_rounds: int          # default 3, configurable
    pending_clarification_request_id: str | None

    # --- Approval gate ---
    approval_request_id: str | None
    approval_decision: str | None          # "approve" or "reject"
    approval_feedback: str | None

    # --- Final artifacts ---
    requirements_md_path: str | None
    requirements_json_path: str | None

    # --- Run control ---
    error_message: str | None
    status: str                            # mirrors RunStatus enum
