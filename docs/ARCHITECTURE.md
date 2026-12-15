# ARCHITECTURE.md — AI Short Drama Studio 后端架构

## 1. 总览

```
┌─────────────────┐   ┌──────────────────┐
│ Windows 桌面端  │   │ Web 浏览器管理端  │   (后续阶段)
└────────┬────────┘   └────────┬─────────┘
         └──────────┬──────────┘
              REST /api/v1  (JWT Bearer)
                   │
        ┌──────────▼──────────┐
        │  FastAPI Backend    │  ← 本阶段交付
        │  (router→service→   │
        │   repository→ORM)   │
        └───┬─────────────┬───┘
            │             │
   ┌────────▼───┐  ┌──────▼──────────────┐
   │ PostgreSQL │  │ 外部服务 (只读集成)  │
   │  (13+表)   │  │ ComfyUI :8188       │
   │  Alembic   │  │ Qwen llama :8082    │
   └────────────┘  │ (未来: 任务调度器)   │
                   └─────────────────────┘
```

- **本阶段范围**: 模块 A(基础架构)、B(数据库)、C(用户系统)、D(项目管理)、E(短剧业务)、F(系统管理)。
- **AI 生成调度/ComfyUI 集成**: 只预留扩展字段与接口契约(见 §7),不实现调度系统。

## 2. 技术栈

| 层 | 选型 | 版本策略 |
|----|------|----------|
| 语言 | Python | 3.13(沙箱)/ 3.12(compose 镜像) |
| Web | FastAPI + Uvicorn | 最新 stable |
| ORM | SQLAlchemy 2.x (async 可选, 本阶段 sync Engine+Session, 降低测试复杂度) | ≥2.0 |
| 迁移 | Alembic | ≥1.13 |
| Schema | Pydantic v2 | ≥2.7 |
| DB | PostgreSQL 16 (prod/compose) + SQLite (单测, D1 决策) | — |
| 认证 | JWT (python-jose 或 pyjwt) + Argon2id (argon2-cffi) | — |
| 测试 | Pytest + httpx TestClient + pytest-cov | — |
| 部署 | Dockerfile + docker-compose.yml | — |
| 配置 | pydantic-settings, 全环境变量 (.env) | — |

## 3. 目录结构

```
/workspace/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI 入口, 组装 router/中间件/异常
│   │   ├── core/
│   │   │   ├── config.py            # pydantic-settings Settings
│   │   │   ├── security.py          # Argon2id hash/verify, JWT encode/decode
│   │   │   ├── responses.py         # ApiResponse 统一响应 + 错误码
│   │   │   ├── exceptions.py        # 业务异常 + 全局 handler
│   │   │   ├── logging.py           # 结构化日志配置
│   │   │   ├── pagination.py        # 分页参数/结果
│   │   │   └── deps.py              # 公共依赖 (db session, current_user, permission)
│   │   ├── db/
│   │   │   ├── base.py              # DeclarativeBase + Mixins (timestamps/soft-delete)
│   │   │   ├── session.py           # Engine + SessionLocal + pool
│   │   │   └── seed.py              # 开发种子数据 (admin/roles/permissions/demo)
│   │   ├── models/                  # SQLAlchemy ORM (与 Schema 分离)
│   │   │   ├── user.py  role.py  permission.py
│   │   │   ├── project.py  episode.py  script.py
│   │   │   ├── character.py  scene.py  asset.py
│   │   │   └── operation_log.py
│   │   ├── schemas/                 # Pydantic API Schema (Create/Update/Read/...)
│   │   ├── repositories/            # 数据访问层
│   │   ├── services/                # 业务逻辑层
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py        # v1 汇总
│   │   │       └── endpoints/
│   │   │           ├── auth.py  users.py  roles.py
│   │   │           ├── projects.py  project_members.py
│   │   │           ├── episodes.py  scripts.py
│   │   │           ├── characters.py  scenes.py  assets.py
│   │   │           └── system.py
│   │   └── middleware/
│   │       └── operation_log.py     # 写操作 → operation_logs
│   ├── alembic/                     # 迁移 (env.py + versions/)
│   ├── alembic.ini
│   ├── tests/
│   │   ├── conftest.py              # SQLite in-memory + app fixture + client
│   │   ├── test_health.py
│   │   ├── test_auth.py  test_users.py  test_rbac.py
│   │   ├── test_projects.py  test_project_members.py
│   │   ├── test_episodes.py  test_characters.py  test_scenes.py
│   │   ├── test_system.py
│   │   └── test_isolation.py        # 跨用户数据隔离
│   ├── pyproject.toml
│   ├── .env.example
│   ├── Dockerfile
│   └── README.md
├── docker-compose.yml               # backend + postgres (+ adminer 可选)
├── docs/                            # 设计与验收文档
└── PHASE0_*.md
```

## 4. 分层规范

```
Endpoint (thin)  →  Service (业务规则/权限判定)  →  Repository (查询组装)  →  ORM
     ↓ Schema in/out (Pydantic)         ↓ ORM 实例不外泄, repo 返回 ORM,
     ↓ ApiResponse[T] 包装              service 转 Read Schema
```

- Endpoint: 路由、依赖注入、权限声明、响应包装;不含业务分支。
- Service: 业务规则(软删除、归档状态机、跨用户隔离、登录失败限制)。
- Repository: SQLAlchemy query 组装;唯一接触 session 的层。
- Models vs Schemas 严格分离:`orm_mode`/`from_attributes` 转换。

## 5. 统一响应与错误码

```json
{ "code": 0, "message": "ok", "data": { ... }, "request_id": "..." }
```

错误码分段(数字,`ErrorDetail` 附带 http_status):

| 段 | 含义 | 例 |
|----|------|-----|
| 0 | 成功 | 0 |
| 1xxx | 通用/校验 | 1001 校验失败, 1002 未找到, 1003 分页参数 |
| 2xxx | 认证 | 2001 未认证, 2002 token 过期, 2003 刷新失效, 2004 凭据错误, 2005 账号锁定 |
| 3xxx | 权限 | 3001 无权限, 3002 项目成员权限不足 |
| 4xxx | 业务 | 4001 重名, 4002 非法状态转换, 4003 归档/恢复冲突 |
| 5xxx | 系统 | 5001 内部错误, 5002 DB 不可用 |

全局异常 handler: `AppError`(业务基类)→ JSON;`RequestValidationError`→1001;`IntegrityError`→1002/4001;兜底 5001 + request_id 日志关联。

## 6. 认证与权限体系

- **Argon2id**: argon2-cffi PasswordHasher(默认参数即 Argon2id)。
- **JWT**: Access(30min) + Refresh(7d, 可轮换,存 hash 于 `refresh_tokens` 支撑失效机制);claims: sub, type, jti, exp。
- **防暴力破解**: `users.failed_login_count` + `locked_until`;连续 5 败锁 15 分钟,成功登录清零。
- **RBAC**: users ↔ user_roles ↔ roles ↔ role_permissions ↔ permissions(`project:create`、`user:manage` 等资源:动作格式)。
  - 全局权限: 系统管理、用户管理。
  - 项目权限: `project:read/write/member/admin` 经 project_members.role 字段(owner/admin/member/viewer)+ 项目级校验,双层:全局 permission gate + 项目成员 gate。
- **依赖**: `require_auth`(JWT) / `require_permission("user:manage")` / `require_project_member(pid, "write")`。

## 7. 未来 ComfyUI / AI 集成预留

- `assets` 表: `source_type`(upload/comfy/qwen/manual)、`workflow_id`、`workflow_node_id`、`generation_params(JSONB)`、`external_ref` —— 记录生成来源与参数。
- `episodes`/`scripts`/`characters`/`scenes`: `metadata JSONB` 扩展位。
- 接口契约(后续阶段实现,本阶段在 API_DESIGN 中声明): `POST /api/v1/projects/{pid}/assets/generate`、`GET /api/v1/system/services/comfyui`(健康探测)、`GET /api/v1/system/services/qwen`。
- 配置预留: `COMFYUI_BASE_URL=http://host.docker.internal:8188`、`QWEN_BASE_URL=http://host.docker.internal:8082`、`QWEN_MODEL_ID=...`(进 Settings,本阶段仅健康检查引用)。

## 8. 前端调用规范

- Base: `/api/v1`;Auth: `Authorization: Bearer <access>`;401+2002 → 用 refresh token 调 `/auth/refresh` 重试一次。
- 列表统一: `?page=1&page_size=20&search=&ordering=`;响应 `data.items` + `data.total/page/page_size`。
- 软删除: DELETE → 204/`code:0`;列表默认排除 deleted_at 非空;`?include_deleted=true` 管理员可见。
- Swagger: `/docs`(JWT 通过 authorize 按钮);ReDoc `/redoc`;OpenAPI `/api/v1/openapi.json`。

## 9. 日志

- stdlib logging + 结构化 formatter(JSON 可选);middleware 注入 request_id(contextvar)。
- 文件 handler → `logs/app.log`(rotation 10MB×5);操作日志(业务审计)→ operation_logs 表,由中间件对写方法(POST/PUT/PATCH/DELETE)记录。

## 10. 测试策略 (D1)

- 单测: SQLite in-memory(`StaticPool`),全 17 项业务测试;JSONB 用 SQLAlchemy 的 JSON 类型兼容(测试内以 JSON 文本兼容 SQLite)。
- PG 方言: Compose 验收;`DATABASE_URL` 前缀切换;模型层避免 PG-only 特性(索引/JSONB 经类型抽象)。
- 覆盖: 每模块完成即测;最终 pytest 全量 + coverage 报告进 TEST_REPORT.md。