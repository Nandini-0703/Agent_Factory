

import os
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_openai import ChatOpenAI
from langgraph.types import interrupt

from app.workflows.state import (
    WorkflowState,
    RequirementsOutput,
    ClarificationQuestion,
    ClarificationRound,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import AsyncSessionLocal
from app.documents.models import Document


# ── LLM singleton ────────────────────────────────────────────────────────────

def _get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model="gpt-4o",
        temperature=0.2,
        api_key=os.environ["OPENAI_API_KEY"],
    )


# ─────────────────────────────────────────────────────────────────────────────
# NODE 1 — load_documents
# Reads raw file content from disk for every document_id in state
# ─────────────────────────────────────────────────────────────────────────────

async def load_documents(state: WorkflowState) -> dict:
    raw_documents = []

    async with AsyncSessionLocal() as db:
        for doc_id in state["document_ids"]:
            result = await db.execute(
                select(Document).where(Document.id == doc_id)
            )
            doc = result.scalar_one_or_none()

            if not doc:
                raise ValueError(f"Document {doc_id} not found in database.")

            file_path = Path(doc.file_path)
            if not file_path.exists():
                raise FileNotFoundError(f"File not found on disk: {file_path}")

            content = file_path.read_text(encoding="utf-8", errors="ignore")

            raw_documents.append({
                "doc_id":   doc.id,
                "filename": doc.filename,
                "kind":     doc.kind,
                "content":  content,
            })

    return {
        "raw_documents": raw_documents,
        "status": "processing",
    }


# ─────────────────────────────────────────────────────────────────────────────
# NODE 2 — extract_requirements
# First LLM call — drafts structured requirements from raw document content
# ─────────────────────────────────────────────────────────────────────────────

_EXTRACT_SYSTEM = """
You are a senior business analyst. Your job is to extract structured software
requirements from the provided project documents.

Return ONLY valid JSON matching this schema:
{
  "goals": [],
  "personas": [],
  "functional_requirements": [],
  "non_functional_requirements": [],
  "constraints": [],
  "out_of_scope": [],
  "open_questions": []
}

Be precise. Do not invent requirements not implied by the documents.
Flag anything genuinely ambiguous in open_questions.
""".strip()


def extract_requirements(state: WorkflowState) -> dict:
    llm = _get_llm()

    # Build a single user message containing all document content
    docs_text = "\n\n---\n\n".join(
        f"### {d['filename']} (kind: {d['kind']})\n\n{d['content']}"
        for d in state["raw_documents"]
    )

    # Inject any prior clarification answers as context
    clarification_context = ""
    for rnd in state.get("clarification_rounds", []):
        for q, a in zip(rnd["questions"], rnd["answers"]):
            clarification_context += f"\nQ: {q['question']}\nA: {a['answer']}\n"

    user_content = f"{docs_text}"
    if clarification_context:
        user_content += f"\n\n### Clarifications provided by stakeholder:\n{clarification_context}"

    messages = [
        SystemMessage(content=_EXTRACT_SYSTEM),
        HumanMessage(content=user_content),
    ]

    response = llm.invoke(messages)

    # Parse JSON from LLM response
    raw_json = response.content.strip()
    if raw_json.startswith("```"):
        raw_json = raw_json.split("```")[1]
        if raw_json.startswith("json"):
            raw_json = raw_json[4:]

    draft: RequirementsOutput = json.loads(raw_json)

    return {
        "draft_requirements": draft,
        "messages": messages + [AIMessage(content=response.content)],
        "status": "processing",
    }


# ─────────────────────────────────────────────────────────────────────────────
# NODE 3 — reflect_and_critique
# Self-critique — LLM reviews its own draft and flags gaps
# ─────────────────────────────────────────────────────────────────────────────

_REFLECT_SYSTEM = """
You are a critical reviewer. You will receive a draft requirements document.

Your job:
1. Identify any gaps, ambiguities, or missing information.
2. Return a JSON object with two keys:
   - "gaps": list of specific gap descriptions (empty list if none)
   - "passed": true if requirements are solid enough to present, false if gaps are critical

Be strict. A passed=true means the document is stakeholder-ready.
""".strip()


def reflect_and_critique(state: WorkflowState) -> dict:
    llm = _get_llm()

    draft_str = json.dumps(state["draft_requirements"], indent=2)

    messages = [
        SystemMessage(content=_REFLECT_SYSTEM),
        HumanMessage(content=f"Review this requirements draft:\n\n{draft_str}"),
    ]

    response = llm.invoke(messages)

    raw_json = response.content.strip()
    if raw_json.startswith("```"):
        raw_json = raw_json.split("```")[1]
        if raw_json.startswith("json"):
            raw_json = raw_json[4:]

    result = json.loads(raw_json)

    return {
        "gaps_found":        result.get("gaps", []),
        "reflection_passed": result.get("passed", False),
        "messages":          [AIMessage(content=response.content)],
        "status":            "processing",
    }


# ─────────────────────────────────────────────────────────────────────────────
# NODE 4 — request_clarification
# HITL interrupt — converts gaps into questions, suspends for human answers
# ─────────────────────────────────────────────────────────────────────────────

_CLARIFY_SYSTEM = """
You are a business analyst. Convert the following list of requirement gaps into
clear, concise questions a stakeholder can answer.

Return ONLY a JSON array of objects:
[
  {"id": "<uuid>", "question": "<question text>", "context": "<why this matters>"}
]
""".strip()


def request_clarification(state: WorkflowState) -> dict:
    llm = _get_llm()

    gaps_str = "\n".join(f"- {g}" for g in state["gaps_found"])

    messages = [
        SystemMessage(content=_CLARIFY_SYSTEM),
        HumanMessage(content=f"Gaps to address:\n{gaps_str}"),
    ]

    response = llm.invoke(messages)

    raw_json = response.content.strip()
    if raw_json.startswith("```"):
        raw_json = raw_json.split("```")[1]
        if raw_json.startswith("json"):
            raw_json = raw_json[4:]

    questions: list[ClarificationQuestion] = json.loads(raw_json)

    request_id = str(uuid.uuid4())

    # ── INTERRUPT ── graph suspends here, WebSocket pushes questions to client
    answers = interrupt({
        "type":       "clarification",
        "request_id": request_id,
        "questions":  questions,
    })
    # Execution resumes here only after human submits answers

    new_round: ClarificationRound = {
        "request_id": request_id,
        "questions":  questions,
        "answers":    answers,
    }

    existing_rounds = state.get("clarification_rounds", [])

    return {
        "clarification_rounds":             existing_rounds + [new_round],
        "clarification_round_count":        state.get("clarification_round_count", 0) + 1,
        "pending_clarification_request_id": None,
        "messages":                         [AIMessage(content=response.content)],
        "status":                           "processing",
    }


# ─────────────────────────────────────────────────────────────────────────────
# NODE 5 — approval_gate
# HITL interrupt — presents final draft to stakeholder for approve / reject
# ─────────────────────────────────────────────────────────────────────────────

def approval_gate(state: WorkflowState) -> dict:
    request_id = str(uuid.uuid4())

    # ── INTERRUPT ── suspends until stakeholder approves or rejects
    decision = interrupt({
        "type":         "approval",
        "request_id":   request_id,
        "requirements": state["draft_requirements"],
    })
    # decision = {"decision": "approve" | "reject", "feedback": "..."}

    return {
        "approval_request_id": request_id,
        "approval_decision":   decision.get("decision"),
        "approval_feedback":   decision.get("feedback"),
        "status":              "processing",
    }


# ─────────────────────────────────────────────────────────────────────────────
# NODE 6 — generate_artifact
# Writes final requirements to disk as both .md and .json
# ─────────────────────────────────────────────────────────────────────────────

def generate_artifact(state: WorkflowState) -> dict:
    output_dir = Path("artifacts") / state["project_id"] / state["run_id"]
    output_dir.mkdir(parents=True, exist_ok=True)

    req = state["draft_requirements"]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    # ── Markdown ──────────────────────────────────────────────────────────────
    md_lines = [
        f"# Requirements Document",
        f"**Project:** {state['project_id']}  ",
        f"**Run:** {state['run_id']}  ",
        f"**Generated:** {timestamp}\n",
        "---\n",
        "## Goals",
        *[f"- {g}" for g in req["goals"]],
        "\n## Personas",
        *[f"- {p}" for p in req["personas"]],
        "\n## Functional Requirements",
        *[f"- {r}" for r in req["functional_requirements"]],
        "\n## Non-Functional Requirements",
        *[f"- {r}" for r in req["non_functional_requirements"]],
        "\n## Constraints",
        *[f"- {c}" for c in req["constraints"]],
        "\n## Out of Scope",
        *[f"- {o}" for o in req["out_of_scope"]],
    ]

    if req.get("open_questions"):
        md_lines += ["\n## Open Questions", *[f"- {q}" for q in req["open_questions"]]]

    md_path = output_dir / f"requirements_{timestamp}.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    # ── JSON ──────────────────────────────────────────────────────────────────
    json_path = output_dir / f"requirements_{timestamp}.json"
    json_path.write_text(json.dumps(req, indent=2), encoding="utf-8")

    return {
        "requirements_md_path":   str(md_path),
        "requirements_json_path": str(json_path),
        "status":                 "done",
    }
