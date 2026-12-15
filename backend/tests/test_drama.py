def _episode(client, auth, project_id, **kw):
    payload = {"episode_number": 1, "title": "第一集", **kw}
    return client.post(f"/api/v1/projects/{project_id}/episodes", json=payload, headers=auth["headers"])


def test_episode_crud(client, auth, project_id):
    r = _episode(client, auth, project_id)
    assert r.status_code == 201
    eid = r.json()["data"]["id"]
    r = client.patch(f"/api/v1/episodes/{eid}", json={"status": "producing"}, headers=auth["headers"])
    assert r.json()["data"]["status"] == "producing"
    r = client.get(f"/api/v1/episodes/{eid}", headers=auth["headers"])
    assert r.json()["data"]["title"] == "第一集"
    r = client.delete(f"/api/v1/episodes/{eid}", headers=auth["headers"])
    assert r.json()["data"]["deleted"] is True


def test_episode_duplicate_number(client, auth, project_id):
    _episode(client, auth, project_id)
    r = _episode(client, auth, project_id)
    assert r.status_code == 409


def test_script_versioning(client, auth, project_id):
    eid = _episode(client, auth, project_id).json()["data"]["id"]
    r = client.put(f"/api/v1/episodes/{eid}/script", json={"content": "a b c"}, headers=auth["headers"])
    assert r.json()["data"]["version"] == 1 and r.json()["data"]["word_count"] == 3
    r = client.put(f"/api/v1/episodes/{eid}/script", json={"content": "a b c d e f"}, headers=auth["headers"])
    assert r.json()["data"]["version"] == 2 and r.json()["data"]["word_count"] == 6
    r = client.get(f"/api/v1/episodes/{eid}/script", headers=auth["headers"])
    assert r.json()["data"]["version"] == 2


def test_characters_scenes_assets(client, auth, project_id):
    r = client.post(f"/api/v1/projects/{project_id}/characters", json={"name": "林晚"}, headers=auth["headers"])
    assert r.status_code == 201
    cid = r.json()["data"]["id"]
    r = client.patch(f"/api/v1/characters/{cid}", json={"gender": "female"}, headers=auth["headers"])
    assert r.json()["data"]["gender"] == "female"

    r = client.post(f"/api/v1/projects/{project_id}/scenes", json={"name": "办公室"}, headers=auth["headers"])
    sid = r.json()["data"]["id"]
    r = client.delete(f"/api/v1/scenes/{sid}", headers=auth["headers"])
    assert r.json()["data"]["deleted"] is True

    r = client.post(
        f"/api/v1/projects/{project_id}/assets",
        json={"name": "海报.png", "asset_type": "image", "source_type": "upload"},
        headers=auth["headers"],
    )
    aid = r.json()["data"]["id"]
    r = client.get(f"/api/v1/projects/{project_id}/assets?asset_type=image", headers=auth["headers"])
    assert r.json()["data"]["total"] == 1
    r = client.delete(f"/api/v1/assets/{aid}", headers=auth["headers"])
    assert r.json()["data"]["deleted"] is True