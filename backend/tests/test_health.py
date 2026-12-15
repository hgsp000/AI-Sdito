def test_shallow_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "ok"
    assert "version" in body["data"]


def test_request_id_header(client):
    r = client.get("/health")
    assert "x-request-id" in r.headers
    r2 = client.get("/health", headers={"x-request-id": "my-rid-123"})
    assert r2.headers["x-request-id"] == "my-rid-123"


def test_openapi_and_docs(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert spec["info"]["title"]
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_404_shape(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404