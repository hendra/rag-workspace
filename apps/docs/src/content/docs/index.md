---
title: RAG Workspace
description: Self-hosted document intelligence platform.
---

RAG Workspace is a self-hosted document intelligence platform built with FastAPI, React/TypeScript, Postgres/pgvector, and Redis/Celery.

## What it includes

- Workspace-scoped auth (sessions + RBAC + hashed API keys)
- Document ingestion (PDF/DOCX/TXT/MD/CSV/HTML), chunking, embeddings, pgvector + FTS hybrid retrieval
- Cited RAG chat with SSE streaming and deterministic mock providers by default
- Evaluation runs (Precision@K, Recall@K, MRR, nDCG)
- Admin jobs/audit/health views
- Python SDK and Docker-based local deployment

## Default local mode

Local/dev defaults use deterministic mock AI providers. No paid API keys or large model downloads are required for verification.
