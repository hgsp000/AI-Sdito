"""Phase-2 QA acceptance harness (read-only against the app).

Boots the REAL app via create_app() against a DEDICATED SQLite file DB
(/tmp/acceptance_db/qa_acceptance.db), seeds it, and drives L3-L6 checks
through a real HTTP stack (uvicorn on 127.0.0.1:18099) using httpx.

Nothing touches production services; the harness DB is a separate file.
"""

import json
import os
import shutil
import subprocess
import sys
import time
import uuid

DB_PATH = "/tmp/acceptance_db/qa_acceptance.db"
DB_URL = f"sqlite:///{DB_PATH}"
PORT = 18099
BASE = f"http://127.0.0.1:{PORT}"

results: list[dict] = []


def record(level: str, name: str, status: str, expected, actual, note=""):
    results.append({
        "level": level, "name": name, "status": status,
        "expected": str(expected), "actual": str(actual), "note": note,
    })
    mark = {"PASS": "+", "FAIL": "!", "PARTIAL": "~", "BLOCKED": "?", "NOT_IMPLEMENTED": "-"}[status]
    print(f"[{mark}] [{level}] {name}: expected={expected} actual={actual} {note}")


def prep_db():
    os.makedirs("/tmp/acceptance_db", exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    os.environ["DATABASE_URL"] = DB_URL  # in-process engine reads this at import
    env = dict(os.environ, DATABASE_URL=DB_URL)
    r = subprocess.run(
        ["/workspace/.venv/bin/python", "-m", "alembic", "upgrade", "head"],
        cwd="/workspace/backend", capture_output=True, text=True, env=env,
    )
    assert r.returncode == 0, r.stderr
    from sqlalchemy.orm import Session
    import app.models  # noqa
    from app.db.base import Base
    from app.db.session import engine, SessionLocal
    from app.db.seed import run_seed
    Base.metadata.create_all(engine)
    s = SessionLocal()
    run_seed(s)
    s.close()
    print("DB ready:", DB_PATH)


def start_server():
    env = dict(
        os.environ,
        DATABASE_URL=DB_URL,
        SEED_ON_START="false",
        LOG_JSON="true",
        LOG_LEVEL="INFO",
        QWEN_BASE_URL="http://172.17.0.1:8082",
        COMFYUI_BASE_URL="http://172.17.0.1:8188",
    )
    proc = subprocess.Popen(
        ["/workspace/.venv/bin/python", "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"],
        cwd="/workspace/backend", env=env,
        stdout=open("/tmp/acceptance_db/uvicorn.out", "w"),
        stderr=subprocess.STDOUT,
    )
    import httpx
    for _ in range(50):
        try:
            r = httpx.get(f"{BASE}/health", timeout=1)
            if r.status_code == 200:
                print("server up, pid", proc.pid)
                return proc
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("server did not start; see /tmp/acceptance_db/uvicorn.out")



def login(client, username, password):
    r = client.post(f"{BASE}/api/v1/auth/login", json={"username": username, "password": password})
    return r


def hdr(token):
    return {"Authorization": f"Bearer {token}"}


def main():
    import httpx
    client = httpx.Client(timeout=10)
    proc = start_server()

    try:
        # ============ L3 用户系统 ============
        # 3.1 注册 admin_test (first user is superuser only if none; admin is seeded,
        # so open registration must apply -> allow_open_registration default True)
        r = client.post(f"{BASE}/api/v1/auth/register", json={
            "username": "admin_test", "email": "admin_test@example-qa.com", "password": "Qa#pass123"})
        record("L3", "注册 admin_test", "PASS" if r.status_code in (200, 201) else "FAIL",
               "200/201", r.status_code)
        r = client.post(f"{BASE}/api/v1/auth/register", json={
            "username": "admin_test", "email": "dup_user@example-qa.com", "password": "Qa#pass123"})
        record("L3", "重复注册拒绝", "PASS" if r.status_code == 409 else "FAIL",
               409, r.status_code, r.text[:120])

        # promote admin_test to admin via DB? -> use seed admin's token to grant role
        r = login(client, "admin", "admin123456")
        admin_token = r.json()["data"]["tokens"]["access_token"]
        atoken_h = hdr(admin_token)

        me = client.get(f"{BASE}/api/v1/auth/me", headers=atoken_h).json()["data"]
        admin_id = me["id"]

        # grant admin_test the admin role
        r_admin = login(client, "admin_test", "Qa#pass123")
        at2 = r_admin.json()["data"]["tokens"]["access_token"]
        at2_h = hdr(at2)
        me2 = client.get(f"{BASE}/api/v1/auth/me", headers=at2_h).json()["data"]
        admin_test_id = me2["id"]
        roles = client.get(f"{BASE}/api/v1/roles", headers=atoken_h).json()["data"]["items"]
        admin_role = next(x for x in roles if x["name"] == "admin")
        r = client.put(f"{BASE}/api/v1/users/{admin_test_id}/roles",
                       json={"role_ids": [admin_role["id"]]}, headers=atoken_h)
        record("L3", "管理员授予 admin 角色", "PASS" if r.status_code == 200 else "FAIL",
               200, r.status_code)
        # re-login to refresh roles
        r = login(client, "admin_test", "Qa#pass123")
        at2_h = hdr(r.json()["data"]["tokens"]["access_token"])

        # 3.2 user_a_test (editor), user_b_test (viewer)
        for uname, email in [("user_a_test", "a_user@example-qa.com"), ("user_b_test", "b_user@example-qa.com")]:
            r = client.post(f"{BASE}/api/v1/users", json={
                "username": uname, "email": email, "password": "Qa#pass123"},
                headers=at2_h)
            record("L3", f"admin 创建 {uname}", "PASS" if r.status_code in (200, 201) else "FAIL",
                   "200/201", r.status_code)

        ra = login(client, "user_a_test", "Qa#pass123")
        a_h = hdr(ra.json()["data"]["tokens"]["access_token"])
        rb = login(client, "user_b_test", "Qa#pass123")
        b_h = hdr(rb.json()["data"]["tokens"]["access_token"])
        record("L3", "正确登录 user_a/b", "PASS" if ra.status_code == 200 and rb.status_code == 200 else "FAIL",
               "200/200", f"{ra.status_code}/{rb.status_code}")

        # 3.3 错误密码
        r = login(client, "user_a_test", "wrong")
        record("L3", "错误密码 401", "PASS" if r.status_code == 401 else "FAIL",
               401, r.status_code, r.text[:100])

        # 3.4 Access token 验证
        r = client.get(f"{BASE}/api/v1/auth/me", headers=a_h)
        record("L3", "Access Token 验证 (/me)", "PASS" if r.status_code == 200 else "FAIL",
               200, r.status_code)

        # 3.5 Refresh 流程
        refresh_tok = ra.json()["data"]["tokens"]["refresh_token"]
        r = client.post(f"{BASE}/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
        d = r.json().get("data", {}) or {}
        newtok = d.get("access_token") or d.get("tokens", {}).get("access_token")
        record("L3", "Refresh Token 刷新", "PASS" if r.status_code == 200 and newtok else "FAIL",
               "200 + new token", f"{r.status_code} new={bool(newtok)}")
        # 3.6 旧 refresh 重用应失效(轮换)
        r = client.post(f"{BASE}/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
        record("L3", "旧 Refresh 重用拒绝(轮换)", "PASS" if r.status_code in (400, 401) else "FAIL",
               "400/401", r.status_code, r.text[:100])

        # 3.7 退出登录
        r2 = login(client, "user_a_test", "Qa#pass123")
        a_h = hdr(r2.json()["data"]["tokens"]["access_token"])
        a_refresh = r2.json()["data"]["tokens"]["refresh_token"]
        r = client.post(f"{BASE}/api/v1/auth/logout", json={"refresh_token": a_refresh})
        record("L3", "退出登录", "PASS" if r.status_code == 200 else "FAIL", 200, r.status_code)
        r = client.post(f"{BASE}/api/v1/auth/refresh", json={"refresh_token": a_refresh})
        record("L3", "登出后 refresh 失效", "PASS" if r.status_code in (400, 401) else "FAIL",
               "400/401", r.status_code)

        # 3.8 失效 token 拒绝
        r = client.get(f"{BASE}/api/v1/auth/me", headers=hdr("garbage.token.here"))
        record("L3", "伪造 Token 拒绝", "PASS" if r.status_code == 401 else "FAIL",
               401, r.status_code)

        # 3.9 密码哈希非明文
        import sqlite3
        con = sqlite3.connect(DB_PATH)
        row = con.execute("SELECT hashed_password FROM users WHERE username='user_a_test'").fetchone()
        hp = row[0] if row else ""
        record("L3", "密码非明文(Argon2id)", "PASS" if hp.startswith("$argon2id$") and "Qa#pass123" not in hp else "FAIL",
               "$argon2id$...", hp[:30])
        con.close()

        # 3.10 修改密码(自己) + 管理员改密
        r = client.put(f"{BASE}/api/v1/users/me/password",
                       json={"old_password": "Qa#pass123", "new_password": "Qa#pass1234"}, headers=a_h)
        record("L3", "修改自己的密码", "PASS" if r.status_code == 200 else "FAIL",
               200, r.status_code, r.text[:100])
        r = login(client, "user_a_test", "Qa#pass1234")
        record("L3", "新密码登录", "PASS" if r.status_code == 200 else "FAIL",
               200, r.status_code)
        a_h = hdr(r.json()["data"]["tokens"]["access_token"])

        # 3.11 资料修改
        me = client.get(f"{BASE}/api/v1/auth/me", headers=a_h).json()["data"]
        r = client.patch(f"{BASE}/api/v1/users/{me['id']}", json={"full_name": "User A QA"}, headers=at2_h)
        record("L3", "用户资料修改", "PASS" if r.status_code == 200 and r.json()["data"].get("full_name") == "User A QA" else "FAIL",
               "200 full_name", r.status_code)

        # 3.12 用户状态管理
        r = client.patch(f"{BASE}/api/v1/users/{me['id']}", json={"is_active": False}, headers=at2_h)
        record("L3", "管理员停用用户", "PASS" if r.status_code == 200 else "FAIL",
               200, r.status_code)
        r = login(client, "user_a_test", "Qa#pass1234")
        record("L3", "停用后拒绝登录", "PASS" if r.status_code in (400, 401, 403, 423) else "FAIL",
               "401/403/423", r.status_code, r.text[:100])
        # reactivate
        r = client.patch(f"{BASE}/api/v1/users/{me['id']}", json={"is_active": True}, headers=at2_h)
        record("L3", "管理员恢复用户", "PASS" if r.status_code == 200 else "FAIL", 200, r.status_code)
        r = login(client, "user_a_test", "Qa#pass1234")
        a_h = hdr(r.json()["data"]["tokens"]["access_token"])
        record("L3", "恢复后登录", "PASS" if r.status_code == 200 else "FAIL", 200, r.status_code)

        # 3.13 权限:admin vs 普通
        r_admin = client.get(f"{BASE}/api/v1/users", headers=at2_h)
        r_viewer = client.get(f"{BASE}/api/v1/users", headers=b_h)
        record("L3", "admin 可见用户列表", "PASS" if r_admin.status_code == 200 else "FAIL",
               200, r_admin.status_code)
        record("L3", "普通用户被拒", "PASS" if r_viewer.status_code == 403 else "FAIL",
               403, r_viewer.status_code)

        # 登录锁定(5 败)
        for _ in range(5):
            client.post(f"{BASE}/api/v1/auth/login", json={"username": "user_b_test", "password": "bad"})
        r = login(client, "user_b_test", "Qa#pass123")
        record("L3", "5 败锁定 423", "PASS" if r.status_code == 423 else "FAIL",
               423, r.status_code)
        me_b = client.get(f"{BASE}/api/v1/users?search=user_b", headers=at2_h).json()["data"]["items"][0]
        r = client.post(f"{BASE}/api/v1/users/{me_b['id']}/unlock", headers=at2_h)
        record("L3", "管理员解锁", "PASS" if r.status_code == 200 else "FAIL", 200, r.status_code)
        r = login(client, "user_b_test", "Qa#pass123")
        record("L3", "解锁后登录", "PASS" if r.status_code == 200 else "FAIL", 200, r.status_code)
        b_h = hdr(r.json()["data"]["tokens"]["access_token"])
        b_me = client.get(f"{BASE}/api/v1/auth/me", headers=b_h).json()["data"]
        user_b_id = b_me["id"]

        with open("/tmp/acceptance_db/results_part1.json", "w") as f:
            json.dump({"results": results, "ids": {"a_h": a_h, "b_h": b_h,
                       "at2_h": at2_h, "admin_token": admin_token,
                       "user_b_id": user_b_id}}, f)
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    print("\nPART1 done:", sum(1 for r in results if r["status"] == "PASS"), "/", len(results))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "prep"):
        prep_db()
    if mode in ("all", "l3"):
        main()