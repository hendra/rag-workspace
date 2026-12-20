from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.providers.mock import mock_embed, mock_generate


class ProviderError(Exception):
    pass


def embed_texts(
    texts: list[str],
    *,
    provider: str | None = None,
    model: str | None = None,
    dimension: int | None = None,
) -> list[list[float]]:
    settings = get_settings()
    provider = provider or settings.default_embedding_provider
    model = model or settings.default_embedding_model
    dimension = dimension or settings.embedding_dimension
    if provider == "mock":
        return [mock_embed(t, dimension=dimension) for t in texts]
    if provider == "ollama":
        # OpenAI-compatible-ish embeddings endpoint not assumed; use ollama embeddings API
        base = (settings.ollama_base_url or "http://localhost:11434").rstrip("/")
        out = []
        with httpx.Client(timeout=30.0) as client:
            for t in texts:
                r = client.post(f"{base}/api/embeddings", json={"model": model, "prompt": t})
                r.raise_for_status()
                out.append(r.json()["embedding"])
        return out
    if provider in {"openai_compatible", "ai_gateway"}:
        base = (settings.openai_compatible_base_url or settings.ai_gateway_base_url or "").rstrip(
            "/"
        )
        key = settings.openai_compatible_api_key or settings.ai_gateway_api_key
        if not base:
            raise ProviderError("OpenAI-compatible base URL not configured")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        with httpx.Client(timeout=30.0) as client:
            r = client.post(
                f"{base}/embeddings", headers=headers, json={"model": model, "input": texts}
            )
            r.raise_for_status()
            data = r.json()["data"]
            return [item["embedding"] for item in data]
    if provider == "gemini":
        # Minimal Gemini embedding REST call; requires API key.
        key = settings.gemini_api_key
        if not key:
            raise ProviderError("Gemini API key not configured")
        out = []
        with httpx.Client(timeout=30.0) as client:
            for t in texts:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent?key={key}"
                r = client.post(url, json={"content": {"parts": [{"text": t}]}})
                r.raise_for_status()
                out.append(r.json()["embedding"]["values"])
        return out
    raise ProviderError(f"Unsupported embedding provider: {provider}")


def generate_answer(
    question: str, contexts: list[dict], *, provider: str | None = None, model: str | None = None
) -> dict:
    settings = get_settings()
    provider = provider or settings.default_generation_provider
    model = model or settings.default_generation_model
    if provider == "mock":
        return mock_generate(question, contexts)
    if provider in {"openai_compatible", "ai_gateway", "ollama"}:
        if provider == "ollama":
            base = (settings.ollama_base_url or "http://localhost:11434").rstrip("/") + "/v1"
            key = None
        else:
            base = (
                settings.openai_compatible_base_url or settings.ai_gateway_base_url or ""
            ).rstrip("/")
            key = settings.openai_compatible_api_key or settings.ai_gateway_api_key
        if not base:
            raise ProviderError("Generation provider base URL not configured")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        prompt = _build_prompt(question, contexts)
        with httpx.Client(timeout=60.0) as client:
            r = client.post(
                f"{base}/chat/completions",
                headers=headers,
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                },
            )
            r.raise_for_status()
            answer = r.json()["choices"][0]["message"]["content"]
        return {"answer": answer, "citations": _citations_from_contexts(contexts)}
    if provider == "gemini":
        key = settings.gemini_api_key
        if not key:
            raise ProviderError("Gemini API key not configured")
        prompt = _build_prompt(question, contexts)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
            r.raise_for_status()
            answer = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        return {"answer": answer, "citations": _citations_from_contexts(contexts)}
    raise ProviderError(f"Unsupported generation provider: {provider}")


def _citations_from_contexts(contexts: list[dict]) -> list[dict]:
    citations = []
    for i, c in enumerate(contexts[:5], start=1):
        citations.append(
            {
                "citation_id": f"c{i}",
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "score": c.get("score"),
                "source_label": c.get("filename", "source"),
            }
        )
    return citations


def _build_prompt(question: str, contexts: list[dict]) -> str:
    ctx_lines = []
    for i, c in enumerate(contexts[:5], start=1):
        ctx_lines.append(f"[c{i}] (document={c.get('filename', '')})\n{c.get('text', '')}")
    ctx = "\n\n".join(ctx_lines) if ctx_lines else "(no context)"
    return (
        "You are a RAG assistant. Answer using only the provided context. "
        "If unsure, say so. Cite sources using [cN] markers that correspond to context blocks.\n\n"
        f"Context:\n{ctx}\n\nQuestion: {question}\nAnswer:"
    )
