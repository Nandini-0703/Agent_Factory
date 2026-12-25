

import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.documents.models import Document, DocumentSection, ParseStatus
from app.documents.filestore import filestore


ALLOWED_MIME_TYPES: dict[str, str] = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "text/markdown": "md",
    "text/plain": "txt",
}


def compute_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def infer_kind(filename: str) -> str:
    name = filename.lower()
    if "brd" in name:
        return "BRD"
    if "prd" in name:
        return "PRD"
    if "trd" in name:
        return "TRD"
    return "other"


async def create_document(
    project_id: str,
    filename: str,
    mime_type: str,
    data: bytes,
    db: AsyncSession,
) -> tuple[Document, bool]:
    ext = ALLOWED_MIME_TYPES[mime_type]
    content_hash = compute_hash(data)

    # Idempotency check — same hash + project = same document
    result = await db.execute(
        select(Document).where(
            Document.content_hash == content_hash,
            Document.project_id == project_id,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing, True

    document_id = str(uuid.uuid4())
    file_path = await filestore.save(project_id, document_id, ext, data)

    doc = Document(
        id=document_id,
        project_id=project_id,
        filename=filename,
        extension=ext,
        mime_type=mime_type,
        file_path=str(file_path),
        content_hash=content_hash,
        kind=infer_kind(filename),
        parse_status=ParseStatus.pending,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc, False


async def get_document(document_id: str, project_id: str, db: AsyncSession) -> Document | None:
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.project_id == project_id,
        )
    )
    return result.scalar_one_or_none()


async def get_sections(
    document_id: str, project_id: str, db: AsyncSession
) -> list[DocumentSection] | None:
    doc = await get_document(document_id, project_id, db)
    if not doc:
        return None
    result = await db.execute(
        select(DocumentSection)
        .where(DocumentSection.document_id == document_id)
        .order_by(DocumentSection.section_index)
    )
    return result.scalars().all()
