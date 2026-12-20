from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.ingestion.chunking import chunk_text
from app.ingestion.parsing import extract_text
from app.models.core import Chunk, Document, DocumentVersion, IngestionJob, KnowledgeBase
from app.providers.registry import embed_texts
from app.services.storage import read_file

logger = logging.getLogger(__name__)


async def ingest_document(db: AsyncSession, *, document_id: uuid.UUID) -> None:
    settings = get_settings()
    doc = (
        await db.execute(select(Document).where(Document.id == document_id))
    ).scalar_one_or_none()
    if not doc:
        return
    if doc.status == "ready":
        return
    kb = (
        await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == doc.knowledge_base_id))
    ).scalar_one()
    job = (
        (
            await db.execute(
                select(IngestionJob)
                .where(IngestionJob.document_id == doc.id)
                .order_by(IngestionJob.created_at.desc())
            )
        )
        .scalars()
        .first()
    )
    now = datetime.now(UTC)
    if job:
        job.status = "processing"
        job.stage = "parse"
        job.started_at = now
        job.attempt += 1
    doc.status = "processing"
    doc.failure_reason = None
    await db.flush()

    try:
        content = read_file(doc.storage_path)
        sections = extract_text(doc.filename, content)
        if job:
            job.stage = "chunk"
            await db.flush()

        # clear old chunks for idempotent reindex
        await db.execute(delete(Chunk).where(Chunk.document_id == doc.id))

        version = DocumentVersion(
            document_id=doc.id,
            version_number=1,
            parser_config={"type": "auto"},
            chunking_config=kb.chunking_config
            or {"strategy": "recursive", "chunk_size": 300, "overlap": 40},
            is_active=True,
        )
        db.add(version)
        await db.flush()

        strategy = (kb.chunking_config or {}).get("strategy", "recursive")
        chunk_size = int((kb.chunking_config or {}).get("chunk_size", 300))
        overlap = int((kb.chunking_config or {}).get("overlap", 40))

        all_chunks: list[Chunk] = []
        chunk_index = 0
        for section in sections:
            section_text = (section.get("text") or "").strip()
            if not section_text:
                continue
            pieces = chunk_text(
                section_text, strategy=strategy, chunk_size=chunk_size, overlap=overlap
            )
            for piece in pieces:
                c = Chunk(
                    workspace_id=doc.workspace_id,
                    knowledge_base_id=doc.knowledge_base_id,
                    document_id=doc.id,
                    document_version_id=version.id,
                    chunk_index=chunk_index,
                    text=piece["text"],
                    token_count=piece["token_count"],
                    page_number=section.get("page_number"),
                    section=section.get("section"),
                    metadata_json={"filename": doc.filename},
                    content_hash=piece["content_hash"],
                )
                all_chunks.append(c)
                chunk_index += 1

        if job:
            job.stage = "embed"
            await db.flush()

        if all_chunks:
            texts = [c.text for c in all_chunks]
            vectors = embed_texts(
                texts,
                provider=settings.default_embedding_provider,
                model=kb.embedding_model or settings.default_embedding_model,
                dimension=kb.embedding_dimension or settings.embedding_dimension,
            )
            for c, v in zip(all_chunks, vectors, strict=False):
                c.embedding = v
        for c in all_chunks:
            db.add(c)
        await db.flush()

        # set tsvector via SQL for postgres; skip silently if not supported
        if job:
            job.stage = "index"
            await db.flush()
        try:
            from sqlalchemy import text

            await db.execute(
                text(
                    "UPDATE chunks SET tsv = to_tsvector('english', coalesce(text,'')) "
                    "WHERE document_id = :doc_id"
                ),
                {"doc_id": str(doc.id)},
            )
        except Exception:
            logger.warning("tsv_update_failed", extra={"document_id": str(doc.id)})

        doc.status = "ready"
        if job:
            job.status = "succeeded"
            job.stage = "ready"
            job.finished_at = datetime.now(UTC)
        await db.commit()
    except Exception as e:
        logger.exception("ingestion_failed", extra={"document_id": str(doc.id)})
        await db.rollback()
        # reload doc/job in new tx
        doc2 = (
            await db.execute(select(Document).where(Document.id == document_id))
        ).scalar_one_or_none()
        job2 = (
            (
                await db.execute(
                    select(IngestionJob)
                    .where(IngestionJob.document_id == document_id)
                    .order_by(IngestionJob.created_at.desc())
                )
            )
            .scalars()
            .first()
        )
        if doc2:
            doc2.status = "failed"
            doc2.failure_reason = str(e)[:1000]
        if job2:
            job2.status = "failed"
            job2.stage = "failed"
            job2.error = str(e)[:2000]
            job2.finished_at = datetime.now(UTC)
        await db.commit()
        raise
