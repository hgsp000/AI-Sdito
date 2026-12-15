# 01 — L3 用户系统验收(26 项)

真实 uvicorn + httpx,独立库 `qa_acceptance.db`。账号:admin(seeded)/ admin_test / user_a_test(editor) / user_b_test(editor) / user_c_test(viewer)。

| 检查项 | 期望 | 实际 | 结果 | 备注 |
|---|---|---|---|---|
| 注册 admin_test | 200/201 | 201 | PASS |  |
| 重复注册拒绝 | 409 | 409 | PASS | {"code":4001,"message":"Username already exists","request_id":"1fdec2b9071a448dbbcfd3bfaffaa86d"} |
| 管理员授予 admin 角色 | 200 | 200 | PASS |  |
| admin 创建 user_a_test | 200/201 | 201 | PASS |  |
| admin 创建 user_b_test | 200/201 | 201 | PASS |  |
| 正确登录 user_a/b | 200/200 | 200/200 | PASS |  |
| 错误密码 401 | 401 | 401 | PASS | {"code":2004,"message":"Invalid credentials","request_id":"bb3f1c2f62164fc8bd829ba8ac8a3773"} |
| Access Token 验证 (/me) | 200 | 200 | PASS |  |
| Refresh Token 刷新 | 200 + new token | 200 new=True | PASS |  |
| 旧 Refresh 重用拒绝(轮换) | 400/401 | 401 | PASS | {"code":2003,"message":"Refresh token revoked or expired","request_id":"764e5f60c68442ea81c4b7fbc872 |
| 退出登录 | 200 | 200 | PASS |  |
| 登出后 refresh 失效 | 400/401 | 401 | PASS |  |
| 伪造 Token 拒绝 | 401 | 401 | PASS |  |
| 密码非明文(Argon2id) | $argon2id$... | $argon2id$v=19$m=65536,t=3,p=4 | PASS |  |
| 修改自己的密码 | 200 | 200 | PASS | {"code":0,"message":"ok","data":{"updated":true},"request_id":null} |
| 新密码登录 | 200 | 200 | PASS |  |
| 用户资料修改 | 200 full_name | 200 | PASS |  |
| 管理员停用用户 | 200 | 200 | PASS |  |
| 停用后拒绝登录 | 401/403/423 | 403 | PASS | {"code":2006,"message":"User account is inactive","request_id":"43f56cc8d8404489a53b8cab5ed5ca6f"} |
| 管理员恢复用户 | 200 | 200 | PASS |  |
| 恢复后登录 | 200 | 200 | PASS |  |
| admin 可见用户列表 | 200 | 200 | PASS |  |
| 普通用户被拒 | 403 | 403 | PASS |  |
| 5 败锁定 423 | 423 | 423 | PASS |  |
| 管理员解锁 | 200 | 200 | PASS |  |
| 解锁后登录 | 200 | 200 | PASS |  |

要点:
- 注册→角色授予→创建用户→登录→刷新→登出→锁定→解锁→改密→停用/恢复 全链路真实通过。
- Argon2id 哈希(m=65536,t=3,p=4),密码非明文,库内直查确认。
- 5 败锁定 423、管理员解锁、登出后 refresh 失效(轮换+撤销)全部验证。
- 修改自身密码曾 403 → 根因路由遮蔽(见 README 缺陷 #1),修复后 200。
