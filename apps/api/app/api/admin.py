from __future__ import annotations

import csv
import io
import math
import uuid
from datetime import UTC, datetime
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_auth_context, require_csrf
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import encrypt_secret
from app.models.core import (
    AuditLog,
    Document,
    EvaluationCase,
    EvaluationDataset,
    EvaluationResult,
    EvaluationRun,
    IngestionJob,
    KnowledgeBase,
    ProviderConfig,
)
from app.providers.registry import embed_texts, generate_answer

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}", tags=["admin"])


def _require_role(ctx: AuthContext, roles: set[str]) -> None:
    if ctx.membership.role not in roles:
        raise HTTPException(status_code=403, detail="Insufficient role")


@router.get("/audit-logs")
async def list_audit_logs(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    _require_role(ctx, {"owner", "admin"})
    from sqlalchemy import or_

    res = await db.execute(
        select(AuditLog)
        .where(
            or_(
                AuditLog.workspace_id == ctx.workspace.id,
                (AuditLog.workspace_id.is_(None)) & (AuditLog.actor_user_id == ctx.user.id),
            )
        )
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "id": str(a.id),
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "actor_user_id": str(a.actor_user_id) if a.actor_user_id else None,
            "metadata": a.metadata_json,
            "created_at": a.created_at.isoformat(),
        }
        for a in res.scalars().all()
    ]


class ProviderConfigIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: str = Field(default="generation")
    config: dict = Field(default_factory=dict)
    secret: str | None = None
    is_enabled: bool = True


def _validate_provider_base_url(config: dict) -> None:
    base = (config.get("base_url") or "").strip()
    if not base:
        return
    u = urlparse(base)
    if u.scheme not in {"http", "https"}:
        raise HTTPException(status_code=400, detail="Provider base_url must be http/https")
    host = (u.hostname or "").lower()
    blocked_hosts = {"169.254.169.254", "metadata.google.internal", "metadata"}
    if host in blocked_hosts or host.endswith(".internal"):
        raise HTTPException(status_code=400, detail="Provider base_url host not allowed")
    # Block link-local/metadata IP ranges; allow loopback for local dev/providers (e.g. Ollama).
    import ipaddress

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip:
        if ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise HTTPException(status_code=400, detail="Provider base_url host not allowed")
        # Private ranges allowed only for loopback; non-loopback private requires trusted deploy.
        if ip.is_private and not ip.is_loopback:
            raise HTTPException(status_code=400, detail="Provider base_url private IP not allowed")
    # Block obvious localhost-metadata aliases
    if host in {"0.0.0.0"}:  # noqa: S104 - explicit deny, not a bind
        raise HTTPException(status_code=400, detail="Provider base_url host not allowed")


@router.get("/providers")
async def list_providers(
    ctx: AuthContext = Depends(get_auth_context), db: AsyncSession = Depends(get_db)
) -> list[dict]:
    _require_role(ctx, {"owner", "admin"})
    res = await db.execute(
        select(ProviderConfig)
        .where(ProviderConfig.workspace_id == ctx.workspace.id)
        .order_by(ProviderConfig.created_at.desc())
    )
    return [
        {
            "id": str(p.id),
            "name": p.name,
            "kind": p.kind,
            "config": p.config_json,
            "has_secret": bool(p.encrypted_secret),
            "is_enabled": p.is_enabled,
        }
        for p in res.scalars().all()
    ]


@router.post("/providers")
async def upsert_provider(
    payload: ProviderConfigIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin"})
    _validate_provider_base_url(payload.config)
    existing = (
        await db.execute(
            select(ProviderConfig).where(
                ProviderConfig.workspace_id == ctx.workspace.id,
                ProviderConfig.name == payload.name,
                ProviderConfig.kind == payload.kind,
            )
        )
    ).scalar_one_or_none()
    settings = get_settings()
    enc_key = settings.credentials_encryption_key or settings.secret_key
    encrypted = encrypt_secret(payload.secret, enc_key) if payload.secret else None
    if existing:
        existing.config_json = payload.config
        existing.is_enabled = payload.is_enabled
        if payload.secret is not None:
            existing.encrypted_secret = encrypted
        obj = existing
    else:
        obj = ProviderConfig(
            workspace_id=ctx.workspace.id,
            name=payload.name,
            kind=payload.kind,
            config_json=payload.config,
            encrypted_secret=encrypted,
            is_enabled=payload.is_enabled,
        )
        db.add(obj)
    db.add(
        AuditLog(
            workspace_id=ctx.workspace.id,
            actor_user_id=ctx.user.id,
            action="provider.upsert",
            resource_type="provider_config",
            resource_id=payload.name,
            metadata_json={"kind": payload.kind},
        )
    )
    await db.commit()
    await db.refresh(obj)
    return {"id": str(obj.id), "name": obj.name, "kind": obj.kind, "is_enabled": obj.is_enabled}


@router.post("/providers/test")
async def test_provider(
    payload: ProviderConfigIn,
    ctx: AuthContext = Depends(get_auth_context),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin"})
    _validate_provider_base_url(payload.config)
    if payload.name == "mock" or payload.config.get("provider") == "mock":
        if payload.kind == "embedding":
            vec = embed_texts(["ping"], provider="mock", model="mock-embed", dimension=8)
            return {"status": "ok", "provider": "mock", "embedding_dimension": len(vec[0])}
        out = generate_answer(
            "ping",
            [{"chunk_id": "x", "document_id": "y", "filename": "f", "text": "ctx", "score": 1.0}],
            provider="mock",
            model="mock-chat",
        )
        return {"status": "ok", "provider": "mock", "answer_preview": out["answer"][:60]}
    base = (payload.config.get("base_url") or "").strip()
    if payload.name in {"openai_compatible", "ai_gateway"} and not base:
        raise HTTPException(status_code=400, detail="base_url required")
    return {
        "status": "validated",
        "provider": payload.name,
        "note": "Configuration validated; live connectivity not executed in this environment.",
    }


@router.get("/jobs")
async def list_jobs(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    res = await db.execute(
        select(IngestionJob)
        .where(IngestionJob.workspace_id == ctx.workspace.id)
        .order_by(IngestionJob.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "id": str(j.id),
            "document_id": str(j.document_id),
            "status": j.status,
            "stage": j.stage,
            "attempt": j.attempt,
            "error": j.error,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
        }
        for j in res.scalars().all()
    ]


@router.post("/documents/{document_id}/reindex")
async def reindex_document(
    document_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin", "member"})
    doc = (
        await db.execute(
            select(Document).where(
                Document.id == document_id, Document.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.status = "pending"
    doc.failure_reason = None
    job = IngestionJob(
        workspace_id=ctx.workspace.id, document_id=doc.id, status="queued", stage="queued"
    )
    db.add(job)
    await db.commit()
    from app.core.config import get_settings

    settings = get_settings()
    if settings.ingest_inline:
        from app.core.db import SessionLocal
        from app.ingestion.service import ingest_document

        async with SessionLocal() as s2:
            await ingest_document(s2, document_id=doc.id)
    else:
        from app.workers.tasks import ingest_document_task

        ingest_document_task.delay(str(doc.id))
    return {"status": "queued", "document_id": str(doc.id)}


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin"})
    job = (
        await db.execute(
            select(IngestionJob).where(
                IngestionJob.id == job_id, IngestionJob.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status in {"succeeded", "failed", "canceled"}:
        return {"status": job.status}
    job.status = "canceled"
    job.stage = "canceled"
    job.finished_at = datetime.now(UTC)
    doc = (
        await db.execute(select(Document).where(Document.id == job.document_id))
    ).scalar_one_or_none()
    if doc and doc.status == "processing":
        doc.status = "failed"
        doc.failure_reason = "Canceled by user"
    await db.commit()
    return {"status": "canceled"}


class DatasetIn(BaseModel):
    name: str
    description: str = ""


class CaseIn(BaseModel):
    question: str
    expected_answer: str = ""
    expected_document_ids: list[str] = Field(default_factory=list)
    expected_chunk_ids: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class RunIn(BaseModel):
    dataset_id: uuid.UUID
    knowledge_base_id: uuid.UUID
    top_k: int = 5
    mode: str = "hybrid"


@router.get("/evaluations/datasets")
async def list_datasets(
    ctx: AuthContext = Depends(get_auth_context), db: AsyncSession = Depends(get_db)
) -> list[dict]:
    res = await db.execute(
        select(EvaluationDataset)
        .where(EvaluationDataset.workspace_id == ctx.workspace.id)
        .order_by(EvaluationDataset.created_at.desc())
    )
    return [
        {"id": str(d.id), "name": d.name, "description": d.description} for d in res.scalars().all()
    ]


@router.post("/evaluations/datasets")
async def create_dataset(
    payload: DatasetIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin", "member"})
    d = EvaluationDataset(
        workspace_id=ctx.workspace.id, name=payload.name, description=payload.description
    )
    db.add(d)
    await db.commit()
    await db.refresh(d)
    return {"id": str(d.id), "name": d.name}


@router.get("/evaluations/datasets/{dataset_id}/cases")
async def list_cases(
    dataset_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    ds = (
        await db.execute(
            select(EvaluationDataset).where(
                EvaluationDataset.id == dataset_id,
                EvaluationDataset.workspace_id == ctx.workspace.id,
            )
        )
    ).scalar_one_or_none()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    res = await db.execute(
        select(EvaluationCase)
        .where(EvaluationCase.dataset_id == dataset_id)
        .order_by(EvaluationCase.created_at.asc())
    )
    return [
        {
            "id": str(c.id),
            "question": c.question,
            "expected_answer": c.expected_answer,
            "expected_document_ids": c.expected_document_ids,
            "expected_chunk_ids": c.expected_chunk_ids,
        }
        for c in res.scalars().all()
    ]


@router.post("/evaluations/datasets/{dataset_id}/cases")
async def create_case(
    dataset_id: uuid.UUID,
    payload: CaseIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin", "member"})
    ds = (
        await db.execute(
            select(EvaluationDataset).where(
                EvaluationDataset.id == dataset_id,
                EvaluationDataset.workspace_id == ctx.workspace.id,
            )
        )
    ).scalar_one_or_none()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    c = EvaluationCase(
        dataset_id=ds.id,
        question=payload.question,
        expected_answer=payload.expected_answer,
        expected_document_ids=payload.expected_document_ids,
        expected_chunk_ids=payload.expected_chunk_ids,
        tags=payload.tags,
    )
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return {"id": str(c.id)}


def _metrics(expected: list[str], retrieved: list[str], k: int) -> dict:
    exp = set(expected)
    ret = retrieved[:k]
    hits = [1 if r in exp else 0 for r in ret]
    precision = sum(hits) / k if k else 0.0
    recall = sum(hits) / len(exp) if exp else 0.0
    mrr = 0.0
    for i, r in enumerate(ret, start=1):
        if r in exp:
            mrr = 1.0 / i
            break
    dcg = sum((1.0 if r in exp else 0.0) / math.log2(i + 1) for i, r in enumerate(ret, start=1))
    ideal_hits = min(len(exp), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1)) if ideal_hits else 0.0
    ndcg = dcg / idcg if idcg else 0.0
    return {"precision@k": precision, "recall@k": recall, "mrr": mrr, "ndcg@k": ndcg}


@router.post("/evaluations/runs")
async def create_run(
    payload: RunIn,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    _require_role(ctx, {"owner", "admin", "member"})
    ds = (
        await db.execute(
            select(EvaluationDataset).where(
                EvaluationDataset.id == payload.dataset_id,
                EvaluationDataset.workspace_id == ctx.workspace.id,
            )
        )
    ).scalar_one_or_none()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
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
    run = EvaluationRun(
        workspace_id=ctx.workspace.id,
        dataset_id=ds.id,
        knowledge_base_id=kb.id,
        status="running",
        config_json={"top_k": payload.top_k, "mode": payload.mode},
        summary_json={},
        started_at=datetime.now(UTC),
    )
    db.add(run)
    await db.flush()
    cases = (
        (await db.execute(select(EvaluationCase).where(EvaluationCase.dataset_id == ds.id)))
        .scalars()
        .all()
    )
    from app.api.rag import _retrieve

    agg = {"precision@k": 0.0, "recall@k": 0.0, "mrr": 0.0, "ndcg@k": 0.0}
    n = 0
    for case in cases:
        hits = await _retrieve(
            db,
            workspace_id=ctx.workspace.id,
            kb_id=kb.id,
            query=case.question,
            top_k=payload.top_k,
            mode=payload.mode,
        )
        retrieved_doc_ids = [str(h["document_id"]) for h in hits]
        expected = case.expected_document_ids or []
        m = _metrics(expected, retrieved_doc_ids, payload.top_k)
        n += 1
        for k in agg:
            agg[k] += m[k]
        db.add(
            EvaluationResult(
                run_id=run.id,
                case_id=case.id,
                metrics_json=m,
                retrieved_json={"document_ids": retrieved_doc_ids},
                answer="",
                notes="retrieval-only deterministic eval",
            )
        )
    if n:
        for k in agg:
            agg[k] = agg[k] / n
    run.status = "succeeded"
    run.summary_json = {"cases": n, "metrics": agg, "mode": payload.mode, "top_k": payload.top_k}
    run.finished_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(run)
    return {"id": str(run.id), "status": run.status, "summary": run.summary_json}


@router.get("/evaluations/runs")
async def list_runs(
    ctx: AuthContext = Depends(get_auth_context), db: AsyncSession = Depends(get_db)
) -> list[dict]:
    res = await db.execute(
        select(EvaluationRun)
        .where(EvaluationRun.workspace_id == ctx.workspace.id)
        .order_by(EvaluationRun.created_at.desc())
    )
    return [
        {
            "id": str(r.id),
            "dataset_id": str(r.dataset_id),
            "status": r.status,
            "summary": r.summary_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in res.scalars().all()
    ]


@router.get("/evaluations/runs/{run_id}")
async def get_run(
    run_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    run = (
        await db.execute(
            select(EvaluationRun).where(
                EvaluationRun.id == run_id, EvaluationRun.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    results = (
        (await db.execute(select(EvaluationResult).where(EvaluationResult.run_id == run.id)))
        .scalars()
        .all()
    )
    return {
        "id": str(run.id),
        "status": run.status,
        "summary": run.summary_json,
        "results": [
            {"case_id": str(x.case_id), "metrics": x.metrics_json, "retrieved": x.retrieved_json}
            for x in results
        ],
    }


@router.get("/evaluations/runs/{run_id}/export")
async def export_run(
    run_id: uuid.UUID,
    format: str = "json",
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
):
    run = (
        await db.execute(
            select(EvaluationRun).where(
                EvaluationRun.id == run_id, EvaluationRun.workspace_id == ctx.workspace.id
            )
        )
    ).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    results = (
        (await db.execute(select(EvaluationResult).where(EvaluationResult.run_id == run.id)))
        .scalars()
        .all()
    )
    payload = {
        "run_id": str(run.id),
        "summary": run.summary_json,
        "results": [
            {"case_id": str(x.case_id), "metrics": x.metrics_json, "retrieved": x.retrieved_json}
            for x in results
        ],
    }
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["case_id", "precision@k", "recall@k", "mrr", "ndcg@k"])
        for r in payload["results"]:
            m = r["metrics"]
            w.writerow(
                [
                    r["case_id"],
                    m.get("precision@k"),
                    m.get("recall@k"),
                    m.get("mrr"),
                    m.get("ndcg@k"),
                ]
            )
        return PlainTextResponse(buf.getvalue(), media_type="text/csv")
    return payload
