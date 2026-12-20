def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "request_id" not in data or data is not None


def test_v1_root(client):
    r = client.get("/api/v1/")
    assert r.status_code == 200
    assert r.json()["version"] == "v1"
