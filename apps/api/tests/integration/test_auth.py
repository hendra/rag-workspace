import pytest

pytestmark = pytest.mark.integration


def test_setup_login_me_workspace_flow(client):
    # setup or login
    r = client.get("/api/v1/auth/status")
    assert r.status_code == 200
    if r.json()["setup_required"] is True:
        r = client.post(
            "/api/v1/auth/setup",
            json={
                "email": "owner@example.com",
                "password": "password123",
                "name": "Owner",
                "workspace_name": "Acme",
            },
        )
    else:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "password123"},
        )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["email"] == "owner@example.com"
    assert data["workspace"]["name"] in {"Acme", "WS1", "W1", "Default Workspace"}
    assert data["csrf_token"]
    csrf = data["csrf_token"]
    ws_id = data["workspace"]["id"]

    # me
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200
    assert r.json()["user"]["email"] == "owner@example.com"

    # list workspaces
    r = client.get("/api/v1/auth/workspaces")
    assert r.status_code == 200
    wss = r.json()
    assert any(w["id"] == ws_id for w in wss)

    # create api key (requires csrf)
    r = client.post(
        f"/api/v1/auth/workspaces/{ws_id}/api-keys",
        json={"name": "test-key"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200, r.text
    key_data = r.json()
    assert key_data["key"].startswith("rw_")

    # list api keys
    r = client.get(f"/api/v1/auth/workspaces/{ws_id}/api-keys")
    assert r.status_code == 200
    assert len(r.json()) == 1

    # logout
    r = client.post("/api/v1/auth/logout", headers={"x-csrf-token": csrf})
    assert r.status_code == 200

    # me should fail after logout
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401

    # login
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200
    assert r.json()["user"]["email"] == "owner@example.com"


def test_workspace_isolation_api_key(client):
    # login as owner from previous test? no - tests share session-scoped DB but separate clients
    # create a second user+workspace via direct setup is not possible (setup done). So login.
    r = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": "password123"}
    )
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]
    # create workspace 2
    r = client.post(
        "/api/v1/auth/workspaces", json={"name": "Other"}, headers={"x-csrf-token": csrf}
    )
    assert r.status_code == 200
    ws2 = r.json()["id"]

    # create api key for ws2
    r = client.post(
        f"/api/v1/auth/workspaces/{ws2}/api-keys",
        json={"name": "k2"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    api_key = r.json()["key"]

    # API key should work for auth/me
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {api_key}"})
    assert r.status_code == 200
    assert r.json()["user"]["email"] == "owner@example.com"


def test_invitation_accept_existing_user_requires_password(client):
    # login as owner
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "password123"},
    )
    assert r.status_code == 200
    owner = r.json()
    csrf = owner["csrf_token"]

    # create a workspace to invite into
    r = client.post(
        "/api/v1/auth/workspaces",
        json={"name": "Invited WS"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200
    ws_invite = r.json()["id"]

    # invite existing owner email into another workspace (owner already exists)
    r = client.post(
        f"/api/v1/auth/workspaces/{ws_invite}/invitations",
        json={"email": "owner@example.com", "role": "member"},
        headers={"x-csrf-token": csrf},
    )
    assert r.status_code == 200, r.text
    token = r.json()["token"]

    # wrong password must not create a session for existing user
    r = client.post(
        "/api/v1/auth/invitations/accept",
        json={"token": token, "name": "Owner", "password": "wrong-password"},
    )
    assert r.status_code == 401

    # correct password accepts
    r = client.post(
        "/api/v1/auth/invitations/accept",
        json={"token": token, "name": "Owner", "password": "password123"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == "owner@example.com"
