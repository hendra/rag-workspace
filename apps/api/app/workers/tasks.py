import asyncio
import uuid

from app.core.db import SessionLocal
from app.ingestion.service import ingest_document
from app.workers.celery_app import celery_app


async def _run(document_id: str) -> None:
    async with SessionLocal() as db:
        await ingest_document(db, document_id=uuid.UUID(document_id))


@celery_app.task(name="ingest_document")
def ingest_document_task(document_id: str) -> dict:
    asyncio.run(_run(document_id))
    return {"status": "ok", "document_id": document_id}
