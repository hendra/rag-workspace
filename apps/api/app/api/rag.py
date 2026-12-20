from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_auth_context, require_csrf
from app.core.config import get_settings
from app.core.db import get_db
from app.ingestion.service import ingest_document
from app.models.core import (
    AuditLog,
    Conversation,
    Document,
    IngestionJob,
    KnowledgeBase,
    Message,
)
from app.providers.registry import embed_texts, generate_answer
from app.services.storage import save_upload

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}", tags=["rag"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".html", ".htm"}


class KBCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    chunking_config: dict = Field(
        default_factory=lambda: {"strategy": "recursive", "chunk_size": 300, "overlap": 40}
    )


class KBOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    embedding_model: str
    embedding_dimension: int


class DocOut(BaseModel):
    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    filename: str
    status: str
    size_bytes: int
    content_type: str
    failure_reason: str | None = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    mode: str = Field(default="hybrid")  # vector|keyword|hybrid


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    text: str
    score: float
    page_number: int | None = None
    section: str | None = None


class ChatRequest(BaseModel):
    knowledge_base_id: uuid.UUID
    question: str = Field(min_length=1)
    conversation_id: uuid.UUID | None = None
    top_k: int = Field(default=5, ge=1, le=10)


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    answer: str
    citations: list[dict]
    retrieval: dict


@router.post("/knowledge-bases", response_model=KBOut)
async def create_kb(
    payload: KBCreate,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> KBOut:
    settings = get_settings()
    if ctx.membership.role not in {"owner", "admin", "member"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    kb = KnowledgeBase(
        workspace_id=ctx.workspace.id,
        name=payload.name,
        description=payload.description,
        embedding_model=settings.default_embedding_model,
        embedding_dimension=settings.embedding_dimension,
        chunking_config=payload.chunking_config,
        retrieval_config={"top_k": 5, "mode": "hybrid"},
    )
    db.add(kb)
    db.add(
        AuditLog(
            workspace_id=ctx.workspace.id,
            actor_user_id=ctx.user.id,
            action="kb.create",
            resource_type="knowledge_base",
            resource_id=payload.name,
            metadata_json={},
        )
    )
    await db.commit()
    await db.refresh(kb)
    return KBOut(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        embedding_model=kb.embedding_model,
        embedding_dimension=kb.embedding_dimension,
    )


@router.get("/knowledge-bases", response_model=list[KBOut])
async def list_kbs(
    ctx: AuthContext = Depends(get_auth_context), db: AsyncSession = Depends(get_db)
) -> list[KBOut]:
    res = await db.execute(
        select(KnowledgeBase)
        .where(KnowledgeBase.workspace_id == ctx.workspace.id)
        .order_by(KnowledgeBase.created_at.desc())
    )
    return [
        KBOut(
            id=k.id,
            name=k.name,
            description=k.description,
            embedding_model=k.embedding_model,
            embedding_dimension=k.embedding_dimension,
        )
        for k in res.scalars().all()
    ]


@router.post("/knowledge-bases/{kb_id}/documents", response_model=DocOut)
async def upload_document(
    kb_id: uuid.UUID,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> DocOut:
    settings = get_settings()
    if ctx.membership.role not in {"owner", "admin", "member"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    kb = (
        await db.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    filename = file.filename or "upload.bin"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")
    content = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="File too large")
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    rel, sha, size = save_upload(
        workspace_id=str(ctx.workspace.id), filename=filename, content=content
    )

    # dedupe by kb+sha
    existing = (
        await db.execute(
            select(Document).where(Document.knowledge_base_id == kb.id, Document.sha256 == sha)
        )
    ).scalar_one_or_none()
    if existing:
        return DocOut(
            id=existing.id,
            knowledge_base_id=existing.knowledge_base_id,
            filename=existing.filename,
            status=existing.status,
            size_bytes=existing.size_bytes,
            content_type=existing.content_type,
            failure_reason=existing.failure_reason,
        )

    doc = Document(
        workspace_id=ctx.workspace.id,
        knowledge_base_id=kb.id,
        filename=filename,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=size,
        sha256=sha,
        storage_path=rel,
        status="pending",
        source_type="upload",
        metadata_json={},
    )
    db.add(doc)
    await db.flush()
    job = IngestionJob(
        workspace_id=ctx.workspace.id, document_id=doc.id, status="queued", stage="queued"
    )
    db.add(job)
    db.add(
        AuditLog(
            workspace_id=ctx.workspace.id,
            actor_user_id=ctx.user.id,
            action="document.upload",
            resource_type="document",
            resource_id=str(doc.id),
            metadata_json={"filename": filename, "sha256": sha},
        )
    )
    await db.commit()
    await db.refresh(doc)

    # inline ingest for deterministic local/test mode
    if settings.ingest_inline:
        from app.core.db import SessionLocal

        doc_id = doc.id
        async with SessionLocal() as session2:
            await ingest_document(session2, document_id=doc_id)
        res = await db.execute(
            select(Document).execution_options(populate_existing=True).where(Document.id == doc_id)
        )
        doc = res.scalar_one()
    else:
        from app.workers.tasks import ingest_document_task

        ingest_document_task.delay(str(doc.id))

    return DocOut(
        id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        filename=doc.filename,
        status=doc.status,
        size_bytes=doc.size_bytes,
        content_type=doc.content_type,
        failure_reason=doc.failure_reason,
    )


@router.get("/knowledge-bases/{kb_id}/documents", response_model=list[DocOut])
async def list_documents(
    kb_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> list[DocOut]:
    kb = (
        await db.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    res = await db.execute(
        select(Document)
        .where(Document.knowledge_base_id == kb_id, Document.workspace_id == ctx.workspace.id)
        .order_by(Document.created_at.desc())
    )
    return [
        DocOut(
            id=d.id,
            knowledge_base_id=d.knowledge_base_id,
            filename=d.filename,
            status=d.status,
            size_bytes=d.size_bytes,
            content_type=d.content_type,
            failure_reason=d.failure_reason,
        )
        for d in res.scalars().all()
    ]


@router.post("/knowledge-bases/{kb_id}/search", response_model=list[SearchHit])
async def search_kb(
    kb_id: uuid.UUID,
    payload: SearchRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> list[SearchHit]:
    kb = (
        await db.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    hits = await _retrieve(
        db,
        workspace_id=ctx.workspace.id,
        kb_id=kb_id,
        query=payload.query,
        top_k=payload.top_k,
        mode=payload.mode,
    )
    return [SearchHit(**h) for h in hits]


async def _retrieve(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    kb_id: uuid.UUID,
    query: str,
    top_k: int,
    mode: str,
) -> list[dict]:
    settings = get_settings()
    # vector search
    vec_hits: list[dict] = []
    if mode in {"vector", "hybrid"}:
        qvec = embed_texts(
            [query],
            provider=settings.default_embedding_provider,
            model=settings.default_embedding_model,
            dimension=settings.embedding_dimension,
        )[0]
        # cosine distance operator <=> (pgvector)
        q = text(
            """
            SELECT c.id, c.document_id, c.text, c.page_number, c.section, d.filename,
                   1 - (c.embedding <=> (:qvec)::vector) AS score
            FROM chunks c JOIN documents d ON d.id = c.document_id
            WHERE c.workspace_id = :ws AND c.knowledge_base_id = :kb AND c.embedding IS NOT NULL
            ORDER BY c.embedding <=> (:qvec)::vector
            LIMIT :limit
            """
        )
        rows = (
            (
                await db.execute(
                    q,
                    {
                        "qvec": str(qvec),
                        "ws": str(workspace_id),
                        "kb": str(kb_id),
                        "limit": max(top_k, 10),
                    },
                )
            )
            .mappings()
            .all()
        )
        for r in rows:
            vec_hits.append(
                {
                    "chunk_id": r["id"],
                    "document_id": r["document_id"],
                    "filename": r["filename"],
                    "text": r["text"],
                    "page_number": r["page_number"],
                    "section": r["section"],
                    "score": float(r["score"] or 0.0),
                }
            )

    # keyword search
    kw_hits: list[dict] = []
    if mode in {"keyword", "hybrid"}:
        q = text(
            """
            SELECT c.id, c.document_id, c.text, c.page_number, c.section, d.filename,
                   ts_rank_cd(c.tsv, plainto_tsquery('english', :query)) AS score
            FROM chunks c JOIN documents d ON d.id = c.document_id
            WHERE c.workspace_id = :ws AND c.knowledge_base_id = :kb
              AND c.tsv @@ plainto_tsquery('english', :query)
            ORDER BY score DESC
            LIMIT :limit
            """
        )
        rows = (
            (
                await db.execute(
                    q,
                    {
                        "query": query,
                        "ws": str(workspace_id),
                        "kb": str(kb_id),
                        "limit": max(top_k, 10),
                    },
                )
            )
            .mappings()
            .all()
        )
        for r in rows:
            kw_hits.append(
                {
                    "chunk_id": r["id"],
                    "document_id": r["document_id"],
                    "filename": r["filename"],
                    "text": r["text"],
                    "page_number": r["page_number"],
                    "section": r["section"],
                    "score": float(r["score"] or 0.0),
                }
            )

    if mode == "vector":
        merged = vec_hits
    elif mode == "keyword":
        merged = kw_hits
    else:
        # RRF fusion
        scores: dict[str, dict] = {}

        def add(hits: list[dict]):
            for rank, h in enumerate(hits, start=1):
                key = str(h["chunk_id"])
                if key not in scores:
                    scores[key] = {**h, "score": 0.0}
                scores[key]["score"] += 1.0 / (60 + rank)

        add(vec_hits)
        add(kw_hits)
        merged = sorted(scores.values(), key=lambda x: x["score"], reverse=True)

    # dedupe by chunk_id keep order
    seen = set()
    out = []
    for h in merged:
        cid = str(h["chunk_id"])
        if cid in seen:
            continue
        seen.add(cid)
        out.append(h)
        if len(out) >= top_k:
            break
    return out


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> ChatResponse:
    settings = get_settings()
    if ctx.membership.role not in {"owner", "admin", "member", "viewer"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    kb = (
        await db.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == payload.knowledge_base_id,
                KnowledgeBase.workspace_id == ctx.workspace.id,
            )
        )
    ).scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    # conversation
    conv = None
    if payload.conversation_id:
        conv = (
            await db.execute(
                select(Conversation).where(
                    Conversation.id == payload.conversation_id,
                    Conversation.workspace_id == ctx.workspace.id,
                )
            )
        ).scalar_one_or_none()
    if conv is None:
        conv = Conversation(
            workspace_id=ctx.workspace.id,
            knowledge_base_id=kb.id,
            title=payload.question[:80],
            created_by=ctx.user.id,
        )
        db.add(conv)
        await db.flush()

    hits = await _retrieve(
        db,
        workspace_id=ctx.workspace.id,
        kb_id=kb.id,
        query=payload.question,
        top_k=payload.top_k,
        mode="hybrid",
    )

    contexts = [
        {
            "chunk_id": str(h["chunk_id"]),
            "document_id": str(h["document_id"]),
            "filename": h["filename"],
            "text": h["text"],
            "score": h["score"],
        }
        for h in hits
    ]
    gen = generate_answer(
        payload.question,
        contexts,
        provider=settings.default_generation_provider,
        model=settings.default_generation_model,
    )

    # persist user message
    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.question,
        citations_json=[],
        retrieval_json={"top_k": payload.top_k},
    )
    db.add(user_msg)
    # validate citations refer to retrieved chunks
    retrieved_ids = {c["chunk_id"] for c in contexts}
    valid_citations = [c for c in gen.get("citations", []) if c.get("chunk_id") in retrieved_ids]
    answer = gen.get("answer", "")

    asst_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        citations_json=valid_citations,
        retrieval_json={
            "hits": [
                {
                    "chunk_id": str(h["chunk_id"]),
                    "score": h["score"],
                    "document_id": str(h["document_id"]),
                }
                for h in hits
            ]
        },
        model=settings.default_generation_model,
        provider=settings.default_generation_provider,
        latency_ms=0,
        token_usage_json={},
    )
    db.add(asst_msg)
    db.add(
        AuditLog(
            workspace_id=ctx.workspace.id,
            actor_user_id=ctx.user.id,
            action="chat.answer",
            resource_type="conversation",
            resource_id=str(conv.id),
            metadata_json={"kb_id": str(kb.id)},
        )
    )
    await db.commit()
    await db.refresh(asst_msg)

    return ChatResponse(
        conversation_id=conv.id,
        message_id=asst_msg.id,
        answer=answer,
        citations=valid_citations,
        retrieval={"mode": "hybrid", "top_k": payload.top_k, "hits": len(hits)},
    )


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(
    conversation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    res = await db.execute(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at.asc())
    )
    return [
        {
            "id": str(m.id),
            "role": m.role,
            "content": m.content,
            "citations": m.citations_json,
            "created_at": m.created_at.isoformat(),
        }
        for m in res.scalars().all()
    ]


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
):
    settings = get_settings()
    kb = (
        await db.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == payload.knowledge_base_id,
                KnowledgeBase.workspace_id == ctx.workspace.id,
            )
        )
    ).scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    hits = await _retrieve(
        db,
        workspace_id=ctx.workspace.id,
        kb_id=kb.id,
        query=payload.question,
        top_k=payload.top_k,
        mode="hybrid",
    )
    contexts = [
        {
            "chunk_id": str(h["chunk_id"]),
            "document_id": str(h["document_id"]),
            "filename": h["filename"],
            "text": h["text"],
            "score": h["score"],
        }
        for h in hits
    ]
    gen = generate_answer(
        payload.question,
        contexts,
        provider=settings.default_generation_provider,
        model=settings.default_generation_model,
    )
    answer = gen.get("answer", "")

    async def _gen():
        # simple SSE stream (deterministic mock)
        for i in range(0, len(answer), 40):
            chunk = answer[i : i + 40]
            yield f"data: {chunk}\n\n"
        import json as _json

        yield "data: " + _json.dumps({"done": True, "citations": gen.get("citations", [])}) + "\n\n"

    return StreamingResponse(_gen(), media_type="text/event-stream")


@router.get("/conversations")
async def list_conversations(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    res = await db.execute(
        select(Conversation)
        .where(Conversation.workspace_id == ctx.workspace.id)
        .order_by(Conversation.created_at.desc())
        .limit(100)
    )
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "knowledge_base_id": str(c.knowledge_base_id) if c.knowledge_base_id else None,
            "created_at": c.created_at.isoformat(),
        }
        for c in res.scalars().all()
    ]


class FeedbackIn(BaseModel):
    feedback: str | None = Field(default=None)


@router.post("/messages/{message_id}/feedback")
async def message_feedback(
    message_id: uuid.UUID,
    payload: FeedbackIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    msg = (
        await db.execute(
            select(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Message.id == message_id, Conversation.workspace_id == ctx.workspace.id)
        )
    ).scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    if payload.feedback not in {None, "up", "down"}:
        raise HTTPException(status_code=400, detail="feedback must be up/down/null")
    msg.feedback = payload.feedback
    await db.commit()
    return {"status": "ok"}


@router.get("/conversations/{conversation_id}/export")
async def export_conversation(
    conversation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conv.id)
                .order_by(Message.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "conversation": {"id": str(conv.id), "title": conv.title},
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "citations": m.citations_json,
                "feedback": m.feedback,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }
