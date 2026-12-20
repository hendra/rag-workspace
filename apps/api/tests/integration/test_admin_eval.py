import io

import pytest


@pytest.mark.integration
def test_password_change_invitation_provider_eval_and_audit(client):
    # setup or login (session DB is shared across integration tests)
    r = client.get("/api/v1/auth/status")
    assert r.status_code == 200
    if r.json().get("setup_required"):
        r = client.post(
            "/api/v1/auth/setup",
            json={
                "email": "owner@example.com",
                "password": "password123",
                "name": "Owner",
                "workspace_name": "WS1",
            },
        )
        assert r.status_code == 200
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]
    ws = r.json()["workspace"]["id"]

    # password change
    r = client.post(
        "/api/v1/auth/password/change",
        json={"current_password": "password123", "new_password": "password456"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password456"}
    )
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]
    # change back so other tests (if any) remain stable
    r = client.post(
        "/api/v1/auth/password/change",
        json={"current_password": "password456", "new_password": "password123"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]

    # invitation create + accept
    invite_email = f"member-{ws[:8]}@example.com"
    r = client.post(
        f"/api/v1/auth/workspaces/{ws}/invitations",
        json={"email": invite_email, "role": "member"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    token = r.json()["token"]
    r = client.post(
        "/api/v1/auth/invitations/accept",
        json={"token": token, "name": "Member", "password": "password123"},
    )
    assert r.status_code == 200
    assert r.json()["user"]["email"] == invite_email

    # login back as owner
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]

    # provider config SSRF guard
    r = client.post(
        f"/api/v1/workspaces/{ws}/providers",
        json={
            "name": "openai_compatible",
            "kind": "generation",
            "config": {"base_url": "http://169.254.169.254/latest"},
            "secret": "x",
        },
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 400

    # valid mock provider config
    r = client.post(
        f"/api/v1/workspaces/{ws}/providers",
        json={"name": "mock", "kind": "generation", "config": {}, "secret": None},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200

    # create kb, upload doc, run eval
    r = client.post(
        f"/api/v1/workspaces/{ws}/knowledge-bases",
        json={"name": "KB Eval"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    kb_id = r.json()["id"]
    content = b"Acme uses PostgreSQL and pgvector. The retrieval mode is hybrid."
    files = {"file": ("doc.txt", io.BytesIO(content), "text/plain")}
    r = client.post(
        f"/api/v1/workspaces/{ws}/knowledge-bases/{kb_id}/documents",
        files=files,
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    doc_id = r.json()["id"]

    # dataset + case + run
    r = client.post(
        f"/api/v1/workspaces/{ws}/evaluations/datasets",
        json={"name": "ds"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    ds_id = r.json()["id"]
    r = client.post(
        f"/api/v1/workspaces/{ws}/evaluations/datasets/{ds_id}/cases",
        json={"question": "What database is used?", "expected_document_ids": [doc_id]},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    r = client.post(
        f"/api/v1/workspaces/{ws}/evaluations/runs",
        json={"dataset_id": ds_id, "knowledge_base_id": kb_id, "top_k": 5, "mode": "hybrid"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "succeeded"
    assert body["summary"]["cases"] == 1

    # audit logs visible
    r = client.get(f"/api/v1/workspaces/{ws}/audit-logs")
    assert r.status_code == 200
    actions = [a["action"] for a in r.json()]
    assert "auth.password_change" in actions
    assert "provider.upsert" in actions
