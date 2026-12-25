

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.workflows.state import WorkflowState
from app.workflows.nodes import (
    load_documents,
    extract_requirements,
    reflect_and_critique,
    request_clarification,
    approval_gate,
    generate_artifact,
)


# ─────────────────────────────────────────────────────────────────────────────
# CONDITIONAL EDGE FUNCTIONS
# These are pure routing functions — they read state and return the next node
# ─────────────────────────────────────────────────────────────────────────────

def route_after_reflection(state: WorkflowState) -> str:
    """
    After reflect_and_critique:
    - If reflection passed   → go straight to approval_gate
    - If gaps found AND rounds remaining → request_clarification
    - If gaps found BUT rounds exhausted → force approval_gate anyway
    """
    if state["reflection_passed"]:
        return "approval_gate"

    rounds_used = state.get("clarification_round_count", 0)
    max_rounds  = state.get("max_clarification_rounds", 3)

    if rounds_used < max_rounds:
        return "request_clarification"

    # Exhausted clarification budget — proceed with what we have
    return "approval_gate"


def route_after_approval(state: WorkflowState) -> str:
    """
    After approval_gate:
    - approved  → generate final artifact
    - rejected  → loop back to extract_requirements (with feedback in state)
    """
    if state.get("approval_decision") == "approve":
        return "generate_artifact"

    return "extract_requirements"


# ─────────────────────────────────────────────────────────────────────────────
# GRAPH BUILDER
# ─────────────────────────────────────────────────────────────────────────────

def build_graph(checkpointer: AsyncSqliteSaver) -> StateGraph:
    builder = StateGraph(WorkflowState)

    # ── Register nodes ────────────────────────────────────────────────────────
    builder.add_node("load_documents",       load_documents)
    builder.add_node("extract_requirements", extract_requirements)
    builder.add_node("reflect_and_critique", reflect_and_critique)
    builder.add_node("request_clarification",request_clarification)
    builder.add_node("approval_gate",        approval_gate)
    builder.add_node("generate_artifact",    generate_artifact)

    # ── Entry point ───────────────────────────────────────────────────────────
    builder.set_entry_point("load_documents")

    # ── Fixed edges ───────────────────────────────────────────────────────────
    builder.add_edge("load_documents",        "extract_requirements")
    builder.add_edge("extract_requirements",  "reflect_and_critique")
    builder.add_edge("request_clarification", "extract_requirements")  # re-extract after answers
    builder.add_edge("generate_artifact",     END)

    # ── Conditional edges ─────────────────────────────────────────────────────
    builder.add_conditional_edges(
        "reflect_and_critique",
        route_after_reflection,
        {
            "approval_gate":         "approval_gate",
            "request_clarification": "request_clarification",
        },
    )

    builder.add_conditional_edges(
        "approval_gate",
        route_after_approval,
        {
            "generate_artifact":     "generate_artifact",
            "extract_requirements":  "extract_requirements",
        },
    )

    return builder.compile(checkpointer=checkpointer)


# ─────────────────────────────────────────────────────────────────────────────
# CHECKPOINTER FACTORY
# Call this once at app startup and pass the instance to build_graph()
# ─────────────────────────────────────────────────────────────────────────────

async def get_checkpointer() -> AsyncSqliteSaver:
    return AsyncSqliteSaver.from_conn_string("checkpoints.db")
