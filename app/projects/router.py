

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.projects.schemas import ProjectCreate, ProjectPatch, ProjectOut
from app.projects.service import create_project, get_projects, get_project, patch_project
from app.dependencies import get_current_user
from app.userauth.models import User

router = APIRouter(prefix="/projects", tags=["Projects"])


# ── POST /projects ─────────────────────────────────────────────────────────────

@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create(
    data: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await create_project(data, owner_id=current_user.id, db=db)


# ── GET /projects ──────────────────────────────────────────────────────────────

@router.get("", response_model=list[ProjectOut])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_projects(owner_id=current_user.id, db=db)


# ── GET /projects/{project_id} ─────────────────────────────────────────────────

@router.get("/{project_id}", response_model=ProjectOut)
async def retrieve_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await get_project(project_id, owner_id=current_user.id, db=db)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


# ── PATCH /projects/{project_id} ───────────────────────────────────────────────

@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: str,
    data: ProjectPatch,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await patch_project(project_id, data, owner_id=current_user.id, db=db)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project
