def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "ok"


def test_health_payload(client):
    r = client.get("/health")
    body = r.json()
    assert body["code"] == 0
    assert set(body["data"]) >= {"status", "version"}


def test_health_after_request_id(client):
    r1 = client.get("/health")
    r2 = client.get("/health")
    assert r1.json()["data"]["status"] == r2.json()["data"]["status"]