import pytest


def _episode(client, auth, project_id, **kw):
    payload = {"episode_number": 1, "title": "第一集", **kw}
    return client.post(f"/api/v1/projects/{project_id}/episodes", json=payload, headers=auth["headers"])


def test_create_and_get_project(client, auth, project_id):
    r = client.get(f"/api/v1/projects/{project_id}", headers=auth["headers"])
    assert r.status_code == 200
    assert r.json()["data"]["name"] == "测试短剧"


def test_list_projects_visible_to_creator(client, auth, project_id):
    r = client.get("/api/v1/projects", headers=auth["headers"])
    assert r.json()["data"]["total"] == 1


def test_project_isolation(client, admin_headers, auth, project_id):
    # bob is a plain editor, not a member and lacks project:read -> cannot see it
    client.post(
        "/api/v1/users",
        json={"username": "bob", "email": "bob@b.com", "password": "x123456"},
        headers=admin_headers,
    )
    rb = client.post("/api/v1/auth/login", json={"username": "bob", "password": "x123456"})
    bob_h = {"Authorization": f"Bearer {rb.json()['data']['tokens']['access_token']}"}
    r2 = client.get("/api/v1/projects", headers=bob_h)
    assert r2.status_code == 200
    assert r2.json()["data"]["total"] == 0
    r3 = client.get(f"/api/v1/projects/{project_id}", headers=bob_h)
    assert r3.status_code == 403


def test_archive_and_restore(client, auth, project_id):
    r = client.post(f"/api/v1/projects/{project_id}/archive", headers=auth["headers"])
    assert r.json()["data"]["status"] == "archived"
    r2 = client.post(f"/api/v1/projects/{project_id}/archive", headers=auth["headers"])
    assert r2.status_code == 409
    r3 = client.post(f"/api/v1/projects/{project_id}/restore", headers=auth["headers"])
    assert r3.json()["data"]["status"] == "active"


def test_project_stats(client, auth, project_id):
    r = client.get(f"/api/v1/projects/{project_id}/stats", headers=auth["headers"])
    data = r.json()["data"]
    assert data["episodes"] == 0 and data["members"] == 1


def test_member_add_duplicate_rejected(client, auth, project_id):
    # alice is already the owner-member of her own project
    me = client.get("/api/v1/auth/me", headers=auth["headers"]).json()["data"]
    r = client.post(
        f"/api/v1/projects/{project_id}/members",
        json={"user_id": me["id"], "role": "viewer"},
        headers=auth["headers"],
    )
    assert r.status_code == 409
    assert r.json()["code"] == 4001


def test_member_list(client, admin_headers, auth, project_id):
    r = client.get(f"/api/v1/projects/{project_id}/members", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["data"]["total"] >= 1
