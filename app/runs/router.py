

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.dependencies import get_current_user
from app.runs.models import Run, RunStatus, WorkflowType
from app.runs.schemas import RunResponse, TriggerRequirementsRequest
from app.projects.models import Project


router = APIRouter(
    prefix="/projects/{project_id}",
    tags=["Runs"]
)


async def get_project_or_404(
    project_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()

    #  FIXED: was project.user_id — correct field is project.owner_id
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    return project


@router.post(
    "/workflows/requirements",
    response_model=RunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger Requirements Gathering Workflow"
)
async def trigger_requirements_workflow(
    project_id: str,
    body: TriggerRequirementsRequest,
    project: Project = Depends(get_project_or_404),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Run).where(
            Run.project_id == project_id,
            Run.status.in_([RunStatus.PENDING, RunStatus.RUNNING, RunStatus.PAUSED])
        )
    )
    existing_run = result.scalar_one_or_none()

    if existing_run:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A run is already active for this project. Run ID: {existing_run.id}"
        )

    run_id = str(uuid.uuid4())

    new_run = Run(
        id=run_id,
        project_id=project_id,
        workflow_type=WorkflowType.REQUIREMENTS,
        status=RunStatus.PENDING,
        thread_id=run_id,
        document_ids=body.document_ids,
    )

    db.add(new_run)
    await db.commit()
    await db.refresh(new_run)

    return new_run


@router.get(
    "/runs/{run_id}",
    response_model=RunResponse,
    summary="Get Run Status"
)
async def get_run(
    project_id: str,
    run_id: str,
    project: Project = Depends(get_project_or_404),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Run).where(
            Run.id == run_id,
            Run.project_id == project_id
        )
    )
    run = result.scalar_one_or_none()

    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    return run


@router.get(
    "/runs",
    response_model=list[RunResponse],
    summary="List All Runs for a Project"
)
async def list_runs(
    project_id: str,
    project: Project = Depends(get_project_or_404),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Run).where(Run.project_id == project_id)
    )
    runs = result.scalars().all()
    return runs
