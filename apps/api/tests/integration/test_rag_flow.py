import io

import pytest

pytestmark = pytest.mark.integration


def _login(client):
    # self-contained: setup if needed
    r = client.get("/api/v1/auth/status")
    if r.status_code == 200 and r.json().get("setup_required"):
        s = client.post(
            "/api/v1/auth/setup",
            json={
                "email": "owner@example.com",
                "password": "password123",
                "name": "Owner",
                "workspace_name": "Acme",
            },
        )
        assert s.status_code == 200, s.text
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200, r.text
    data = r.json()
    csrf = data["csrf_token"]
    ws_id = data["workspace"]["id"]
    if not csrf:
        # login doesn't rotate csrf in our impl? it does create session
        csrf = data.get("csrf_token") or ""
    if not ws_id:
        # pick first workspace
        w = client.get("/api/v1/auth/workspaces")
        ws_id = w.json()[0]["id"]
    return csrf, ws_id


def test_upload_search_chat_flow(client):
    csrf, ws_id = _login(client)

    # create KB
    r = client.post(
        f"/api/v1/workspaces/{ws_id}/knowledge-bases",
        json={
            "name": "Docs",
            "description": "Test",
            "chunking_config": {"strategy": "recursive", "chunk_size": 80, "overlap": 10},
        },
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200, r.text
    kb_id = r.json()["id"]

    # upload document
    content = (
        b"RAG Workspace is a self-hosted document intelligence platform. "
        b"It uses PostgreSQL and pgvector for retrieval. "
        b"Citations are validated before responses are returned."
    )
    files = {"file": ("notes.txt", io.BytesIO(content), "text/plain")}
    r = client.post(
        f"/api/v1/workspaces/{ws_id}/knowledge-bases/{kb_id}/documents",
        files=files,
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200, r.text
    doc = r.json()
    assert doc["status"] == "ready"
    doc_id = doc["id"]

    # list documents
    r = client.get(f"/api/v1/workspaces/{ws_id}/knowledge-bases/{kb_id}/documents")
    assert r.status_code == 200
    docs = r.json()
    assert any(d["id"] == doc_id for d in docs)

    # search
    r = client.post(
        f"/api/v1/workspaces/{ws_id}/knowledge-bases/{kb_id}/search",
        json={"query": "What database does it use?", "top_k": 3, "mode": "hybrid"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200, r.text
    hits = r.json()
    assert len(hits) >= 1
    assert any("pgvector" in h["text"].lower() or "postgres" in h["text"].lower() for h in hits)

    # chat
    r = client.post(
        f"/api/v1/workspaces/{ws_id}/chat",
        json={
            "knowledge_base_id": kb_id,
            "question": "What database does RAG Workspace use?",
            "top_k": 3,
        },
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200, r.text
    chat = r.json()
    assert chat["answer"]
    assert isinstance(chat["citations"], list)
    # citations should reference retrieved chunks
    if chat["citations"]:
        assert all("chunk_id" in c for c in chat["citations"])

    # messages persisted
    r = client.get(f"/api/v1/workspaces/{ws_id}/conversations/{chat['conversation_id']}/messages")
    assert r.status_code == 200
    msgs = r.json()
    assert len(msgs) >= 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"
