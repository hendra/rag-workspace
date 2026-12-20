from __future__ import annotations

from typing import Any

import httpx


class RAGWorkspaceClient:
    def __init__(self, base_url: str, api_key: str | None = None, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(base_url=self.base_url, headers=headers, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "RAGWorkspaceClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def health(self) -> dict[str, Any]:
        r = self._client.get("/healthz")
        r.raise_for_status()
        return r.json()

    def login(self, email: str, password: str) -> dict[str, Any]:
        r = self._client.post("/api/v1/auth/login", json={"email": email, "password": password})
        r.raise_for_status()
        return r.json()

    def list_knowledge_bases(self, workspace_id: str) -> list[dict[str, Any]]:
        r = self._client.get(f"/api/v1/workspaces/{workspace_id}/knowledge-bases")
        r.raise_for_status()
        return r.json()

    def create_knowledge_base(self, workspace_id: str, name: str, description: str = "") -> dict[str, Any]:
        r = self._client.post(
            f"/api/v1/workspaces/{workspace_id}/knowledge-bases",
            json={"name": name, "description": description},
        )
        r.raise_for_status()
        return r.json()

    def upload_document(self, workspace_id: str, kb_id: str, filename: str, content: bytes, content_type: str = "text/plain") -> dict[str, Any]:
        r = self._client.post(
            f"/api/v1/workspaces/{workspace_id}/knowledge-bases/{kb_id}/documents",
            files={"file": (filename, content, content_type)},
        )
        r.raise_for_status()
        return r.json()

    def search(self, workspace_id: str, kb_id: str, query: str, top_k: int = 5, mode: str = "hybrid") -> list[dict[str, Any]]:
        r = self._client.post(
            f"/api/v1/workspaces/{workspace_id}/knowledge-bases/{kb_id}/search",
            json={"query": query, "top_k": top_k, "mode": mode},
        )
        r.raise_for_status()
        return r.json()

    def chat(self, workspace_id: str, knowledge_base_id: str, question: str, top_k: int = 5) -> dict[str, Any]:
        r = self._client.post(
            f"/api/v1/workspaces/{workspace_id}/chat",
            json={"knowledge_base_id": knowledge_base_id, "question": question, "top_k": top_k},
        )
        r.raise_for_status()
        return r.json()
