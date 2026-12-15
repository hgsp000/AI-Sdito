import pytest


def test_register_and_login(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"username": "alice", "email": "alice@example.com", "password": "secret123"},
    )
    assert r.status_code == 201
    assert r.json()["data"]["username"] == "alice"

    r = client.post("/api/v1/auth/login", json={"username": "alice", "password": "secret123"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["tokens"]["token_type"] == "bearer"
    assert data["user"]["username"] == "alice"


def test_register_duplicate_username(client):
    client.post("/api/v1/auth/register", json={"username": "alice", "email": "a@b.com", "password": "secret123"})
    r = client.post("/api/v1/auth/register", json={"username": "alice", "email": "other@b.com", "password": "secret123"})
    assert r.status_code == 409
    assert r.json()["code"] == 4001


def test_login_bad_password(client):
    client.post("/api/v1/auth/register", json={"username": "alice", "email": "a@b.com", "password": "secret123"})
    r = client.post("/api/v1/auth/login", json={"username": "alice", "password": "wrong"})
    assert r.status_code == 401
    assert r.json()["code"] == 2004


def test_login_lockout(client):
    client.post("/api/v1/auth/register", json={"username": "alice", "email": "a@b.com", "password": "secret123"})
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "alice", "password": "wrong"})
    r = client.post("/api/v1/auth/login", json={"username": "alice", "password": "secret123"})
    assert r.status_code == 423
    assert r.json()["code"] == 2005


def test_me_and_permissions(client, auth):
    r = client.get("/api/v1/auth/me", headers=auth["headers"])
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["username"] == "alice"
    assert "project:create" in data["permissions"]
    assert "project:read" in data["permissions"]


def test_me_requires_token(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_refresh_rotation(client, auth):
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
    assert r.status_code == 200
    new_refresh = r.json()["data"]["refresh_token"]
    assert new_refresh != auth["refresh_token"]

    # old token is revoked (rotation)
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
    assert r2.status_code == 401

    # new token works
    r3 = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert r3.status_code == 200


def test_logout(client, auth):
    r = client.post("/api/v1/auth/logout", json={"refresh_token": auth["refresh_token"]})
    assert r.status_code == 200
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
    assert r2.status_code == 401


def test_first_user_is_superuser(client):
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123456"})
    assert r.status_code == 200
    assert r.json()["data"]["user"]["is_superuser"] is True