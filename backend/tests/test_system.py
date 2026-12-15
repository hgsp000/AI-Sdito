def test_deep_health(client):
    r = client.get("/api/v1/system/health")
    assert r.status_code == 200
    assert r.json()["data"]["database"] == "up"


def test_stats_requires_permission(client, auth):
    r = client.get("/api/v1/system/stats", headers=auth["headers"])
    assert r.status_code == 403


def test_stats_admin(client, admin_headers, project_id):
    r = client.get("/api/v1/system/stats", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["users_total"] == 2
    assert data["projects_total"] == 1


def test_operation_logs(client, admin_headers, auth, project_id):
    r = client.get("/api/v1/system/operation-logs", headers=admin_headers)
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    assert any(i["action"] == "login" for i in items)


def test_config_roundtrip(client, admin_headers):
    r = client.put("/api/v1/system/config/qwen", json={"value": {"model": "qwen3"}, "description": "x"}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["data"]["value"] == {"model": "qwen3"}
    r2 = client.get("/api/v1/system/config", headers=admin_headers)
    assert any(c["key"] == "qwen" for c in r2.json()["data"]["items"])


def test_service_probe_unknown(client, admin_headers):
    r = client.get("/api/v1/system/services/unknown", headers=admin_headers)
    assert r.status_code == 404