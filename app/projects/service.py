
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.projects.models import Project, ProjectStatus
from app.projects.schemas import ProjectCreate, ProjectPatch


async def create_project(data: ProjectCreate, owner_id: str, db: AsyncSession) -> Project:
    project = Project(
        id=str(uuid.uuid4()),
        name=data.name,
        status=ProjectStatus.draft,
        owner_id=owner_id,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


async def get_projects(owner_id: str, db: AsyncSession) -> list[Project]:
    result = await db.execute(
        select(Project).where(Project.owner_id == owner_id).order_by(Project.created_at.desc())
    )
    return result.scalars().all()


async def get_project(project_id: str, owner_id: str, db: AsyncSession) -> Project | None:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    return result.scalar_one_or_none()


async def patch_project(
    project_id: str, data: ProjectPatch, owner_id: str, db: AsyncSession
) -> Project | None:
    project = await get_project(project_id, owner_id, db)
    if not project:
        return None

    if data.name is not None:
        project.name = data.name
    if data.status is not None:
        project.status = data.status

    project.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(project)
    return project
