# AGENTS.md — AI Short Drama Studio 仓库记忆

> 最后更新:2026-12-15 · Phase 1 进行中(M1–M5 代码完成,40 测试全绿)

## 项目概况

AI 真人短剧自动化生产平台后端。FastAPI + SQLAlchemy 2.x(sync)+ JWT + Argon2id,
SQLite/PostgreSQL 双兼容,统一响应 `{code, message, data, request_id}`。

- 宿主:`ubuntu@persistent-maxwell`,Ubuntu 24.04.3,NVIDIA L40 48GB
- 工作区:`/workspace`(持久卷),venv:`/workspace/.venv`
- 后端:`/workspace/backend`(包名 drama_studio_backend,已 editable 安装)
- 规划文档:`/workspace/docs/`(ARCHITECTURE / DATABASE_DESIGN / API_DESIGN / DEVELOPMENT_PLAN)
- Phase 0 审计:`/workspace/PHASE0_ENVIRONMENT_AUDIT.md`、`PHASE0_HOST_SUPPLEMENT.md`

## 常用命令

```bash
cd /workspace/backend
/workspace/.venv/bin/python -m pytest tests/ -q        # 跑测试(40 个)
/workspace/.venv/bin/python -m pytest tests/test_auth.py::test_login_lockout -q  # 单个
/workspace/.venv/bin/python -m uvicorn app.main:create_app --factory --port 8090  # 起服务
alembic upgrade head                                    # 迁移
```

## 模块完成度(对照 DEVELOPMENT_PLAN 里程碑)

| 里程碑 | 模块 | 状态 |
|---|---|---|
| M1 | A 基础架构(config/responses/exceptions/logging/pagination/main) | ✅ 代码+测试 |
| M2 | B 数据库(15 模型、session 双兼容、Alembic `7f00455c991a`、seed) | ✅ 代码+测试 |
| M3 | C 用户系统(auth/users/roles/permissions、锁定解锁、JWT 轮换) | ✅ 代码+测试 |
| M4 | D+E 项目+短剧业务(projects/members/episodes/scripts/characters/scenes/assets) | ✅ 代码+测试 |
| M5 | F 系统管理(health/stats/operation-logs/config/comfyui·qwen 探测) | ✅ 代码+测试 |
| M6 | 部署准备(Dockerfile、compose、.env.example、README) | ⬜ 未开始 |
| M7 | 验收文档(四类报告 + git 历史整理) | ⬜ 未开始 |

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
8. Alembic 初始 revision 为 `7f00455c991a`(旧的 `4ce466662679` 已删除替换)。

## Git 状态

- 分支上已有:`9f28425`(docs)+ `baab665`(M1/M2)。
- **M3–M5 + 测试修复未提交**(工作区:5 个 endpoints、5 个 services、5 个 schemas、
  conftest、5 个测试文件、session/exceptions 修复、新 alembic revision)。
- 提交时排除:`__pycache__/`、`*.egg-info/`、`backend/logs/`(建议加 .gitignore)。

## 已知遗留 / 下一步

- M6:Dockerfile(python:3.12-slim 非 root)+ docker-compose(backend + postgres:16)
  + .env.example + README。`DATABASE_URL` 默认 `postgresql+psycopg://drama:drama@localhost:5432/drama_studio`。
- M7:SECOND_PHASE_REPORT / TEST_REPORT / API_DOCUMENTATION / DEPLOYMENT_GUIDE,git 按模块整理提交。
- 小瑕疵:`project_service.py:34` SAWarning(`Subquery` 应显式 `select()`);
  `app/repositories/` 是空占位;ComfyUI/Qwen 探测端点未对真实服务做过端到端验证。
- 端口约定:API 8090;PG 5432(compose 网络)。
- 代码后续迁移目标:`/mnt/ai_production/drama-studio`(git 平移);
  `/ephemeral` **不得**用于长期数据。