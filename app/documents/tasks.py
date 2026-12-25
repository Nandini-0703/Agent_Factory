

from pathlib import Path
from datetime import datetime, timezone

from sqlalchemy.future import select

from app.database import async_session_factory
from app.documents.models import Document, DocumentSection, ParseStatus
from app.documents.parser import parse_document
from app.documents.embedder import upsert_chunks


async def run_parse_job(document_id: str):
    async with async_session_factory() as db:
        result = await db.execute(select(Document).where(Document.id == document_id))
        doc = result.scalar_one_or_none()
        if not doc:
            return

        # Mark as processing
        doc.parse_status = ParseStatus.processing
        doc.updated_at = datetime.now(timezone.utc)
        await db.commit()

        try:
            sections = parse_document(Path(doc.file_path), doc.extension)
            total_chunks = 0

            for section in sections:
                section_id = f"{document_id}_sec_{section.index}"

                db_section = DocumentSection(
                    id=section_id,
                    document_id=document_id,
                    project_id=doc.project_id,
                    section_index=section.index,
                    title=section.title,
                    page=section.page,
                    chunk_count=len(section.chunks),
                    content_preview=section.chunks[0][:200] if section.chunks else None,
                )
                db.add(db_section)

                upsert_chunks(
                    project_id=doc.project_id,
                    document_id=document_id,
                    section_id=section_id,
                    section_title=section.title,
                    page=section.page,
                    kind=doc.kind,
                    chunks=section.chunks,
                )

                total_chunks += len(section.chunks)

            doc.section_count = len(sections)
            doc.chunk_count = total_chunks
            doc.parse_status = ParseStatus.done
            doc.updated_at = datetime.now(timezone.utc)
            await db.commit()

        except Exception as e:
            doc.parse_status = ParseStatus.failed
            doc.error_message = str(e)
            doc.updated_at = datetime.now(timezone.utc)
            await db.commit()
            raise
