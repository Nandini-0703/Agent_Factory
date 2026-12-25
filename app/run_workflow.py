
import asyncio
import uuid
import json
import argparse

from app.workflows.graph import build_graph, get_checkpointer
from langgraph.types import Command


# ─────────────────────────────────────────────────────────────────────────────
# TERMINAL HELPERS  (unchanged)
# ─────────────────────────────────────────────────────────────────────────────

def handle_clarification(interrupt_payload: dict) -> list[dict]:
    print("\n" + "="*60)
    print("🛑  CLARIFICATION NEEDED")
    print("="*60)

    questions = interrupt_payload["questions"]
    answers = []

    for q in questions:
        print(f"\n📌 Question: {q['question']}")
        print(f"   Context : {q['context']}")
        answer = input("   Your answer: ").strip()
        answers.append({"id": q["id"], "answer": answer})

    print("="*60 + "\n")
    return answers


def handle_approval(interrupt_payload: dict) -> dict:
    print("\n" + "="*60)
    print("🔍  APPROVAL GATE — FINAL REQUIREMENTS DRAFT")
    print("="*60)

    req = interrupt_payload["requirements"]
    print(json.dumps(req, indent=2))

    print("\n" + "="*60)
    while True:
        decision = input("Approve or Reject? [approve/reject]: ").strip().lower()
        if decision in ("approve", "reject"):
            break
        print("Please type 'approve' or 'reject'.")

    feedback = ""
    if decision == "reject":
        feedback = input("Feedback for revision: ").strip()

    print("="*60 + "\n")
    return {"decision": decision, "feedback": feedback}


# ─────────────────────────────────────────────────────────────────────────────
# MAIN RUNNER  (unchanged)
# ─────────────────────────────────────────────────────────────────────────────

async def run(project_id: str, document_ids: list[str]):
    run_id     = str(uuid.uuid4())
    thread_cfg = {"configurable": {"thread_id": run_id}}

    async with await get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)

        initial_state = {
            "run_id":                           run_id,
            "project_id":                       project_id,
            "document_ids":                     document_ids,
            "raw_documents":                    [],
            "messages":                         [],
            "draft_requirements":               None,
            "gaps_found":                       [],
            "reflection_passed":                False,
            "clarification_rounds":             [],
            "clarification_round_count":        0,
            "max_clarification_rounds":         3,
            "pending_clarification_request_id": None,
            "approval_request_id":              None,
            "approval_decision":                None,
            "approval_feedback":                None,
            "requirements_md_path":             None,
            "requirements_json_path":           None,
            "error_message":                    None,
            "status":                           "started",
        }

        print(f"\n🚀  Starting workflow | run_id: {run_id}\n")

        resume_value = None

        while True:
            events = graph.astream(
                initial_state if resume_value is None else Command(resume=resume_value),
                config=thread_cfg,
                stream_mode="updates",
            )

            async for event in events:
                for node_name in event:
                    print(f"  ✅  Node completed: {node_name}")

            state_snapshot = await graph.aget_state(thread_cfg)
            resume_value   = None

            if state_snapshot.next:
                interrupt_data = (
                    state_snapshot.tasks[0].interrupts[0].value
                    if state_snapshot.tasks and state_snapshot.tasks[0].interrupts
                    else None
                )

                if interrupt_data:
                    interrupt_type = interrupt_data.get("type")

                    if interrupt_type == "clarification":
                        resume_value = handle_clarification(interrupt_data)
                    elif interrupt_type == "approval":
                        resume_value = handle_approval(interrupt_data)

            if resume_value is None:
                break

        final  = await graph.aget_state(thread_cfg)
        values = final.values

        print("\n" + "="*60)
        print("🎉  WORKFLOW COMPLETE")
        print(f"   MD   → {values.get('requirements_md_path')}")
        print(f"   JSON → {values.get('requirements_json_path')}")
        print("="*60 + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# CLI ENTRY POINT  ← only this block changed
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the requirements-gathering workflow from the terminal."
    )
    parser.add_argument(
        "--project-id",
        required=True,
        help="UUID of the project to run the workflow against.",
    )
    parser.add_argument(
        "--document-ids",
        required=True,
        nargs="+",              # accepts one or more space-separated values
        help="One or more document UUIDs to process. Space-separated.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(run(
        project_id   = args.project_id,
        document_ids = args.document_ids,
    ))
