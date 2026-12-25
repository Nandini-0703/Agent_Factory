
from fastapi import (
    APIRouter, Depends, HTTPException,
    UploadFile, File, BackgroundTasks, status, Form,
)
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.database import get_db
from app.dependencies import get_current_user
from app.userauth.models import User
from app.config import settings
from app.documents.schemas import DocumentOut, DocumentUploadResponse, SectionOut
from app.documents.service import ALLOWED_MIME_TYPES, create_document, get_document, get_sections
from app.documents.tasks import run_parse_job
from app.projects.service import get_project

router = APIRouter(
    prefix="/projects/{project_id}/documents",
    tags=["Documents"],
)


async def _resolve_project(project_id: str, current_user: User, db: AsyncSession):
    project = await get_project(project_id, owner_id=current_user.id, db=db)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return project


# ── POST /projects/{project_id}/documents ─────────────────────────────────────
# Key fix: UploadFile must be the ONLY body parameter.
# Do NOT mix it with a Pydantic model — that kills the Swagger file picker.

@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document",
    description="Upload PDF, DOCX, PPTX, XLSX, MD, or TXT. Returns document_id and kicks off async parse.",
)
async def upload_document(
    project_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(
        ...,
        description="Document file — PDF / DOCX / PPTX / XLSX / MD / TXT",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _resolve_project(project_id, current_user, db)

    # ── 415 Unsupported MIME ───────────────────────────────────────────────────
    content_type = file.content_type or ""

    # Browsers sometimes send text/plain for .md — coerce it
    if file.filename and file.filename.endswith(".md") and content_type == "text/plain":
        content_type = "text/markdown"

    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "code": "unsupported_mime_type",
                "message": f"'{content_type}' is not supported.",
                "details": f"Allowed types: {', '.join(ALLOWED_MIME_TYPES.keys())}",
            },
        )

    data = await file.read()

    # ── 413 File too large ─────────────────────────────────────────────────────
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_mb
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "code": "file_too_large",
                "message": f"File exceeds the {limit_mb} MB upload limit.",
                "details": f"Received {len(data) // (1024 * 1024)} MB",
            },
        )

    # ── Persist + idempotency check ────────────────────────────────────────────
    doc, already_existed = await create_document(
        project_id=project_id,
        filename=file.filename or "upload",
        mime_type=content_type,
        data=data,
        db=db,
    )

    if not already_existed:
        background_tasks.add_task(run_parse_job, doc.id)

    return DocumentUploadResponse(
        document_id=doc.id,
        filename=doc.filename,
        parse_status=doc.parse_status,
        already_existed=already_existed,
    )


# ── GET /projects/{project_id}/documents/{document_id} ────────────────────────

@router.get(
    "/{document_id}",
    response_model=DocumentOut,
    summary="Get document status",
)
async def retrieve_document(
    project_id: str,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _resolve_project(project_id, current_user, db)

    doc = await get_document(document_id, project_id, db)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "not_found", "message": "Document not found", "details": None},
        )
    return doc


# ── GET /projects/{project_id}/documents/{document_id}/sections ───────────────

@router.get(
    "/{document_id}/sections",
    response_model=list[SectionOut],
    summary="Get document section outline",
)
async def retrieve_sections(
    project_id: str,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _resolve_project(project_id, current_user, db)

    sections = await get_sections(document_id, project_id, db)
    if sections is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "not_found", "message": "Document not found", "details": None},
        )
    return sections

