import asyncio
import json
import time
import uuid

from sqlalchemy import text

from app.core.db import SessionLocal, engine
from app.ingestion.service import ingest_document
from app.models.core import Document, IngestionJob, KnowledgeBase, Workspace
from app.providers.registry import embed_texts, generate_answer
from app.services.storage import save_upload


async def main() -> None:
    results = {}
    # DB ping
    t0 = time.perf_counter()
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    results["db_ping_ms"] = round((time.perf_counter() - t0) * 1000, 2)

    # embedding benchmark (mock)
    texts = [f"RAG workspace benchmark sentence {i}" for i in range(20)]
    t0 = time.perf_counter()
    vecs = embed_texts(texts)
    results["embed_20_texts_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    results["embedding_dimension"] = len(vecs[0])

    # ingestion + retrieval smoke
    async with SessionLocal() as db:
        ws = Workspace(name="Bench", slug=f"bench-{uuid.uuid4().hex[:8]}")
        db.add(ws)
        await db.flush()
        kb = KnowledgeBase(
            workspace_id=ws.id,
            name="BenchKB",
            description="",
            embedding_model="mock-embed",
            embedding_dimension=384,
            chunking_config={"strategy": "recursive", "chunk_size": 80, "overlap": 10},
            retrieval_config={},
        )
        db.add(kb)
        await db.flush()
        content = (
            b"PostgreSQL with pgvector stores embeddings. "
            b"Hybrid search combines vector and keyword ranking. "
            b"Citations map answers to chunks."
        )
        rel, sha, size = save_upload(workspace_id=str(ws.id), filename="bench.txt", content=content)
        doc = Document(
            workspace_id=ws.id,
            knowledge_base_id=kb.id,
            filename="bench.txt",
            content_type="text/plain",
            size_bytes=size,
            sha256=sha,
            storage_path=rel,
            status="pending",
        )
        db.add(doc)
        await db.flush()
        db.add(
            IngestionJob(workspace_id=ws.id, document_id=doc.id, status="queued", stage="queued")
        )
        await db.commit()
        doc_id = doc.id
        kb_id = kb.id
        ws_id = ws.id

    t0 = time.perf_counter()
    async with SessionLocal() as db:
        await ingest_document(db, document_id=doc_id)
    results["ingest_small_doc_ms"] = round((time.perf_counter() - t0) * 1000, 2)

    # retrieval
    from app.api.rag import _retrieve

    async with SessionLocal() as db:
        t0 = time.perf_counter()
        hits = await _retrieve(
            db,
            workspace_id=ws_id,
            kb_id=kb_id,
            query="How does hybrid search work?",
            top_k=3,
            mode="hybrid",
        )
        results["hybrid_search_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        results["hits"] = len(hits)

    # generation (mock)
    t0 = time.perf_counter()
    ans = generate_answer(
        "How does hybrid search work?",
        [
            {
                "chunk_id": "1",
                "document_id": "1",
                "filename": "bench.txt",
                "text": "Hybrid search combines vector and keyword ranking.",
                "score": 1.0,
            }
        ],
    )
    results["mock_generate_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    results["answer_has_citations"] = bool(ans.get("citations"))

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
