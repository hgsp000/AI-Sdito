# AGENTS.md — AI Short Drama Studio 仓库记忆

> 最后更新:2026-12-15 · **Phase 2 验收通过(判定 A)** · M1–M6 完成,F1–F10 修复关闭,40 测试全绿
> · 已推送 GitHub `hgsp000/AI-Sdito` 分支 `feat/phase2-acceptance-f4-f11`

## 项目概况

AI 真人短剧自动化生产平台后端。FastAPI + SQLAlchemy 2.x(sync)+ JWT + Argon2id,
SQLite/PostgreSQL 双兼容,统一响应 `{code, message, data, request_id}`。

- 宿主:`ubuntu@persistent-maxwell`,Ubuntu 24.04.3,NVIDIA L40 48GB
- 工作区:`/workspace`(持久卷),venv:`/workspace/.venv`(Python 3.13)
- 后端:`/workspace/backend`(包名 drama_studio_backend,已 editable 安装)
- 规划文档:`/workspace/docs/`(ARCHITECTURE / DATABASE_DESIGN / API_DESIGN / DEVELOPMENT_PLAN)
- 验收文档:`/workspace/docs/acceptance/`(ACCEPTANCE_ISSUES / PHASE2_ACCEPTANCE_REPORT)
- Phase 0 审计:`/workspace/PHASE0_ENVIRONMENT_AUDIT.md`、`PHASE0_HOST_SUPPLEMENT.md`
- 外部服务:ComfyUI `:8188`、Qwen llama-server `:8082`(经 `host.docker.internal` 桥接)

## 常用命令

```bash
cd /workspace/backend
/workspace/.venv/bin/python -m pytest tests/ -q                    # 40 个测试
/workspace/.venv/bin/python -m pytest tests/test_auth.py::test_login_lockout -q
/workspace/.venv/bin/python -m uvicorn app.main:create_app --factory --port 8090
/workspace/.venv/bin/python -m alembic upgrade head                # 迁移
/workspace/.venv/bin/python acceptance_harness.py all             # part1 验收(26 项)
/workspace/.venv/bin/python acceptance_part2.py                   # part2 验收(93 项)

# 起服务做 live 探针(独立库,避免污染)
DATABASE_URL="sqlite:////tmp/acceptance_db/x.db" SEED_ON_START=true \
  nohup /workspace/.venv/bin/python -m uvicorn app.main:app --port 18097 --log-level warning &
```

## 模块完成度(对照 DEVELOPMENT_PLAN 里程碑)

| 里程碑 | 模块 | 状态 |
|---|---|---|
| M1 | A 基础架构(config/responses/exceptions/logging/pagination/main) | ✅ |
| M2 | B 数据库(16 模型、session 双兼容、Alembic `7f00455c991a`、seed) | ✅ |
| M3 | C 用户系统(auth/users/roles/permissions、锁定解锁、JWT 轮换) | ✅ |
| M4 | D+E 项目+短剧业务(projects/members/episodes/scripts/characters/scenes/assets) | ✅ |
| M5 | F 系统管理(health/stats/operation-logs/config/comfyui·qwen 探测) | ✅ |
| M6 | 部署准备(Dockerfile、compose、.env.example、.dockerignore、.gitignore、README) | ✅ |
| M7 | 验收文档(判定 A)+ 验收脚本(part1/part2) | ✅ |

测试分布:test_health(3) test_auth(9) test_users(11) test_projects(7) test_drama(4) test_system(6) = **40 passed**。

## 测试架构(重要,勿改回)

- `tests/conftest.py`:autouse fixture `_bind_test_db` 把 `app.db.session.SessionLocal/engine`
  重绑到**内存 SQLite**(StaticPool + `check_same_thread=False`),测试后恢复。
  曾经用 FastAPI `dependency_overrides[get_session]`,会破坏跨请求会话状态 —— 已弃用。
- `client` fixture 跑 `run_seed(s, demo=False)` 后返回 `TestClient(create_app())`。
- `admin_headers` 登录种子账号 `admin/admin123456`;`auth` fixture 创建 alice(editor 角色)。
- 注意:alice(editor)**没有** `user:manage`,创建用户必须走 `admin_headers`。
- 种子自带 admin/editor/producer/viewer 角色 + 权限目录;测试建角色别用 `producer`(会 409)。

## 关键设计决策 / 踩过的坑

1. **`get_session()`(app/db/session.py)**:成功 commit;**`AppError` 也 commit**
   (业务错误 = 成功请求,失败登录计数等必须保留);其他异常 rollback。
   `raise` 必须在 `except` 块内,否则 FastAPI 报 `Response not awaited`。
2. **锁定时区坑**:SQLite 返回 naive datetime,`_utcnow()` 是 tz-aware,
   直接比较抛 `TypeError`。`locked_until` 比较统一走 `_naive()`;过期锁自动清除。
3. **异常签名**:`PermissionDeniedError(code, message)` 与 `AuthenticationError`
   同形(code 在前),调用方会传 `ErrorCode.PROJECT_ACCESS_DENIED`。
4. **episode 状态枚举**:`EPISODE_STATUSES = draft/writing/producing/review/done`
   (没有 `in_production`)。
5. **错误码约定**:`ErrorCode` 在 `app/core/responses.py`。
   1001 VALIDATION / 1002 NOT_FOUND / 1004 ALREADY_EXISTS(→409) /
   2004 INVALID_CREDENTIALS(→401) / 2005 ACCOUNT_LOCKED(→423) / 4001 同 ALREADY_EXISTS 语义。
6. **路由拆分**:`projects.router` 挂 `/projects/{pid}/...`;`projects.drama_router`
   挂顶层(`/episodes/{eid}` 等 12 条),两者都在 `router.py` include。
7. **软删除**:所有业务表带 `deleted_at`;查询需 `.filter(deleted_at.is_(None))`。
8. **Alembic** 初始 revision `7f00455c991a`(旧的 `4ce466662679` 已删);
   `operation_logs.id` 用 `BigInteger().with_variant(sa.Integer(), "sqlite")` 兼容 SQLite 自增。
9. **权限读写隔离(F1/F2)**:viewer 角色权限为 `[]`(仅经项目成员身份获读);
   `require_project_access(min_role=...)` 区分读/写路径 —— 写端点必须传 `min_role`,
   否则全局 `project:read` 用户可 PATCH 非成员项目。
10. **生产启动校验(F3)**:`config.py::validate_settings()` 在 `create_app()` 内调用;
    `environment=production` 且 `SECRET_KEY` 为默认值(或 `SEED_ADMIN_PASSWORD=admin123456`)
    → `ValueError` 拒绝启动。开发/测试保留默认值零配置可跑。
11. **成功响应 request_id(F10)**:`projects.py` 的成功返回统一经模块级 `ok()` 辅助
    (读 `request_id_ctx`),不要直接 `return ApiResponse(...)` 否则 body.request_id 为 null。
12. **操作日志埋点(F6)**:`project_service` 写函数带 `actor` 参数,经 `_log()`
    (best-effort,失败 rollback + 记日志,不阻断主写)调 `system_service.write_log()`。

## 验收体系

- `acceptance_harness.py`(part1,L3/L4 用户+项目,26 项)+ `acceptance_part2.py`(L4–L9,93 项)。
- 结果 JSON:`/tmp/acceptance_db/results_part1.json`、`results_part2.json`。
- 运行配置:`DATABASE_URL=sqlite:////tmp/acceptance_db/qa_acceptance.db`、`PORT=18099`、
  `SEED_ON_START=false`、`LOG_LEVEL=WARNING`。
- 最新结果:part1 **26/26**、part2 **92/93**(L4 25/25、L5 26/26、L6 6/6、L7 19/19、L9 16/17)。
  唯一非 PASS = L9 文件上传端点 NOT_IMPLEMENTED(Phase 3,与 F11 同源)。
- 沙箱限制:无 docker daemon → L7 Docker Compose 构建标 BLOCKED,以 uvicorn 生命周期替代。

## F1–F11 修复状态(详见 docs/acceptance/ACCEPTANCE_ISSUES.md)

| 项 | 内容 | 状态 |
|---|---|---|
| F1 | viewer 角色权限 `[]` | ✅ |
| F2 | 读/写路径 `min_role` 隔离 | ✅ |
| F3 | 生产默认 secret/密码启动校验 | ✅ |
| F4 | Dockerfile / compose / .env.example | ✅ |
| F5 | backend/README.md | ✅ |
| F6 | operation_logs 写操作埋点 | ✅ |
| F7 | CORSMiddleware 白名单 | ✅ |
| F8 | seed 系统角色权限幂等重算 | ✅ |
| F9 | 生产关闭 /docs /openapi.json | ✅ |
| F10 | request_id 成功响应头体一致 | ✅ |
| F11 | 文件上传类型/大小限制 | ⏳ Phase 3(与 L9 同源) |

## Docker 部署

- `backend/Dockerfile`:python:3.13-slim,非 root 用户 `drama`,`pip install .` +
  `alembic upgrade head && uvicorn`,`HEALTHCHECK` 打 `/health`,端口 8090。
- `backend/docker-compose.yml`:`db`(postgres:16-alpine,卷 `drama_pgdata`,宿主 5433)+
  `api`(卷 `drama_logs`,`depends_on: service_healthy`,`extra_hosts: host.docker.internal`)。
- 部署:`cp .env.example .env` → 填 `SECRET_KEY`(`openssl rand -hex 32`)/
  `SEED_ADMIN_PASSWORD`/`DATABASE_URL` → `docker compose up -d --build`。
- 沙箱内无 docker daemon,镜像构建需在宿主机执行。

## Git 状态与远程推送

- **远端**:`origin = ssh://git@github.com/hgsp000/AI-Sdito.git`(GitHub `hgsp000/AI-Sdito`)
- **当前分支**:`feat/phase2-acceptance-f4-f11`(已推送,tracking origin);
  本地 `master` 同指 `41db3ed`,**未推送**(默认分支不推)。
- 远端分支:
  - `main` = `930f6e5` Initial commit(建仓初始,**与本地历史无共同祖先** —
    将来开 PR 属 unrelated histories,网页端可合或先 rebase)
  - `feat/phase2-acceptance-f4-f11` = `41db3ed`(4 commits,未开 PR)
- 本地提交栈:
  - `9f28425` docs: Phase 0 audit + 设计文档
  - `baab665` feat(M1,M2): skeleton + core + 16 模型 + alembic + seed
  - `3220a2b` feat(M2-M6): endpoints + F1–F11 修复 + Docker + 验收文档
  - `41db3ed` docs(AGENTS): refresh repo memory for Phase 2 acceptance
- `__pycache__` 已取消 git 跟踪(34 个 `.pyc`),`backend/.gitignore` 覆盖
  `__pycache__/`、`.env`、`logs/`、`*.db`、`data/`。
- 提交约定:git user `openhands` / `openhands@all-hands.dev`,
  消息尾 `Co-Authored-By: openhands <openhands@all-hands.dev>`。

### SSH 推送方式(重要 — sandbox 无 ssh 二进制)

Sandbox 只有 git 2.47.3 + libssh2,**没有 `ssh`/`ssh-keygen`**,`git push` 走
SSH remote 会报 `ssh: not found`。推送用 **pygit2(libssh2)纯 Python 通道**:

- 私钥:`/var/openhands/.openhands/.ssh/id_ed25519_drama`(持久卷,ed25519,
  已登记为仓库 Deploy key 且 Allow write access);配套 `.pub` 同目录。
- 依赖:`pip install pygit2`(已装;`cryptography`/`paramiko` 亦可用)。
- 推送代码模式:
  ```python
  import pygit2
  repo = pygit2.Repository("/workspace/.git")
  remote = repo.remotes["origin"]
  class Cb(pygit2.RemoteCallbacks):
      def credentials(self, url, username_from_url, allowed_types):
          return pygit2.Keypair("git", PRIV + ".pub", PRIV, None)
      def certificate_check(self, cert, host, valid):
          return True
  remote.push([f"{oid}:refs/heads/<branch>"], callbacks=Cb())
  ```
- 坑位备忘:
  - `Remote.connect()` 返回 `None`(不是连接对象);`connect` 仅建链,推送用
    `remote.push(specs, callbacks=Cb())` 一步完成。
  - direction 常量在 `pygit2.ffi.C.GIT_DIRECTION_PUSH`(=1),`pygit2` 顶层无。
  - `Keypair(username, pubkey, privkey, passphrase)` — **pubkey 在前**;
    只给 privkey 会报 `invalid argument: 'privatekey'`。
  - `sideband_progress` 回调参数已是 `str`(不是 bytes),调 `.decode()` 会炸。
  - `list_heads(callbacks=Cb())` 返回 `RemoteHead` 对象(用 `.name`/`.oid`),不可 unpack。
- 换 key / 重新授权:生成新对后把**新公钥**贴到仓库 Deploy keys(旧的失效需删)。

## 已知遗留 / 下一步

- **F11 / L9 文件上传端点**(Phase 3):`UploadFile` 端点 + 扩展名白名单 + MIME 校验 +
  大小上限 + 存储路径限制。
- **宿主机 Docker 构建**:解除 L7 BLOCKED,跑通 compose + 反代(Nginx/Caddy)。
- 小瑕疵:`project_service.py:37` SAWarning(`Subquery` 应显式 `select()`);
  `app/repositories/` 是空占位;ComfyUI/Qwen 探测端点未对真实服务做过端到端验证。
- 端口约定:API 8090;PG 5432(compose 网络)/ 5433(宿主映射);探针临时端口 18096–18099。
- 代码后续迁移目标:`/mnt/ai_production/drama-studio`(git 平移);
  `/ephemeral` 不可用于长期项目/OpenHands 数据。