import io

import pytest

pytestmark = pytest.mark.integration


def test_workspace_isolation(client):
    # setup/login
    r = client.get("/api/v1/auth/status")
    if r.status_code == 200 and r.json().get("setup_required"):
        s = client.post(
            "/api/v1/auth/setup",
            json={
                "email": "owner@example.com",
                "password": "password123",
                "name": "Owner",
                "workspace_name": "W1",
            },
        )
        assert s.status_code == 200
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]
    w1 = r.json()["workspace"]["id"]

    # create second workspace
    r = client.post("/api/v1/auth/workspaces", json={"name": "W2"}, headers={"x-csrf-token": csrf})
    assert r.status_code == 200
    w2 = r.json()["id"]

    # create KB + doc in W1
    r = client.post(
        f"/api/v1/workspaces/{w1}/knowledge-bases",
        json={"name": "KB1"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    kb1 = r.json()["id"]
    files = {"file": ("secret.txt", io.BytesIO(b"Secret workspace one document."), "text/plain")}
    r = client.post(
        f"/api/v1/workspaces/{w1}/knowledge-bases/{kb1}/documents",
        files=files,
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200

    # W2 should not see W1 KB
    r = client.get(f"/api/v1/workspaces/{w2}/knowledge-bases")
    assert r.status_code == 200
    assert all(k["id"] != kb1 for k in r.json())

    # W2 cannot search W1 KB (wrong workspace scope)
    r = client.post(
        f"/api/v1/workspaces/{w2}/knowledge-bases/{kb1}/search",
        json={"query": "secret", "mode": "hybrid"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 404

    # W2 cannot list W1 docs
    r = client.get(f"/api/v1/workspaces/{w2}/knowledge-bases/{kb1}/documents")
    assert r.status_code == 404
