import pytest


@pytest.fixture
def bob_headers(client, admin_headers):
    client.post(
        "/api/v1/users",
        json={"username": "bob", "email": "bob@example.com", "password": "secret123"},
        headers=admin_headers,
    )
    r = client.post("/api/v1/auth/login", json={"username": "bob", "password": "secret123"})
    return {"Authorization": f"Bearer {r.json()['data']['tokens']['access_token']}"}


def test_list_users_requires_permission(client, bob_headers):
    r = client.get("/api/v1/users", headers=bob_headers)
    assert r.status_code == 403


def test_list_users_admin(client, admin_headers, bob_headers):
    r = client.get("/api/v1/users", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["total"] == 2
    names = {u["username"] for u in data["items"]}
    assert names == {"admin", "bob"}


def test_create_user_duplicate(client, admin_headers):
    client.post("/api/v1/users", json={"username": "admin2", "email": "a2@b.com", "password": "secret123"}, headers=admin_headers)
    r = client.post("/api/v1/users", json={"username": "admin2", "email": "other@b.com", "password": "secret123"}, headers=admin_headers)
    assert r.status_code == 409


def test_update_user(client, admin_headers):
    r = client.post("/api/v1/users", json={"username": "bob", "email": "bob@b.com", "password": "secret123"}, headers=admin_headers)
    uid = r.json()["data"]["id"]
    r = client.patch(f"/api/v1/users/{uid}", json={"full_name": "Bob Lee"}, headers=admin_headers)
    assert r.json()["data"]["full_name"] == "Bob Lee"


def test_delete_user_soft(client, admin_headers):
    r = client.post("/api/v1/users", json={"username": "bob", "email": "bob@b.com", "password": "secret123"}, headers=admin_headers)
    uid = r.json()["data"]["id"]
    r = client.delete(f"/api/v1/users/{uid}", headers=admin_headers)
    assert r.json()["data"]["deleted"] is True
    r2 = client.get(f"/api/v1/users/{uid}", headers=admin_headers)
    assert r2.status_code == 404


def test_delete_self_rejected(client, admin_headers, bob_headers):
    me = client.get("/api/v1/auth/me", headers=bob_headers).json()["data"]
    r = client.delete(f"/api/v1/users/{me['id']}", headers=bob_headers)
    assert r.status_code in (403, 409)


def test_change_password(client, admin_headers, bob_headers):
    me = client.get("/api/v1/auth/me", headers=bob_headers).json()["data"]
    r = client.put(
        f"/api/v1/users/{me['id']}/password",
        json={"old_password": "secret123", "new_password": "newsecret1"},
        headers=admin_headers,
    )
    assert r.status_code == 200
    r2 = client.post("/api/v1/auth/login", json={"username": "bob", "password": "newsecret1"})
    assert r2.status_code == 200


def test_admin_reset_and_unlock(client, admin_headers, bob_headers):
    me = client.get("/api/v1/users?search=bob", headers=admin_headers).json()["data"]["items"][0]
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "bob", "password": "wrong"})
    r = client.post("/api/v1/auth/login", json={"username": "bob", "password": "secret123"})
    assert r.status_code == 423
    r = client.post(f"/api/v1/users/{me['id']}/unlock", headers=admin_headers)
    assert r.json()["data"]["username"] == "bob"
    r2 = client.post("/api/v1/auth/login", json={"username": "bob", "password": "secret123"})
    assert r2.status_code == 200


def test_assign_roles(client, admin_headers):
    r = client.post("/api/v1/users", json={"username": "bob", "email": "bob@b.com", "password": "secret123"}, headers=admin_headers)
    uid = r.json()["data"]["id"]
    roles = client.get("/api/v1/roles", headers=admin_headers).json()["data"]["items"]
    viewer = next(x for x in roles if x["name"] == "viewer")
    r = client.put(f"/api/v1/users/{uid}/roles", json={"role_ids": [viewer["id"]]}, headers=admin_headers)
    assert [x["name"] for x in r.json()["data"]["roles"]] == ["viewer"]


def test_roles_crud_and_permissions(client, admin_headers):
    r = client.post("/api/v1/roles", json={"name": "producer2", "description": "p"}, headers=admin_headers)
    assert r.status_code == 201
    rid = r.json()["data"]["id"]
    r = client.patch(f"/api/v1/roles/{rid}", json={"description": "updated"}, headers=admin_headers)
    assert r.json()["data"]["description"] == "updated"
    r = client.put(
        f"/api/v1/roles/{rid}/permissions",
        json={"permission_ids": []},
        headers=admin_headers,
    )
    assert r.status_code == 200
    r = client.delete(f"/api/v1/roles/{rid}", headers=admin_headers)
    assert r.json()["data"]["deleted"] is True


def test_delete_system_role(client, admin_headers):
    roles = client.get("/api/v1/roles", headers=admin_headers).json()["data"]["items"]
    admin_role = next(x for x in roles if x["name"] == "admin")
    r = client.delete(f"/api/v1/roles/{admin_role['id']}", headers=admin_headers)
    assert r.status_code == 409