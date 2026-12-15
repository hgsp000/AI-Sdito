# DEVELOPMENT_PLAN.md — Phase 1 实施计划

## 决策基线

- D1: SQLite in-memory 单测 + Compose 交付,宿主 PG 验收
- R1: venv 放 /workspace/.venv(持久优先)
- 端口: API 8090;PG 5432(compose 网络)
- 代码落点: /workspace(后端就绪后迁 /mnt/ai_production/drama-studio,git 平移)

## 里程碑

### M1 骨架 + 模块 A(基础架构)
- [ ] pyproject.toml + .env.example + venv 创建安装依赖
- [ ] core/config.py (pydantic-settings)
- [ ] core/responses.py (ApiResponse + ErrorCodes)
- [ ] core/exceptions.py (AppError 体系 + 全局 handler)
- [ ] core/logging.py (request_id + 文件轮转)
- [ ] main.py (组装 + /health + /docs)
- [ ] 测试: test_health.py
- 验收: uvicorn 起服务,Swagger 可访问,health 200

### M2 模块 B(数据库)
- [ ] db/base.py (Base + TimestampMixin + SoftDeleteMixin)
- [ ] 14 模型表 (DATABASE_DESIGN §2)
- [ ] db/session.py (sync Engine, pool_pre_ping, SQLite/PG 双兼容)
- [ ] Alembic 初始化 + 初始 revision
- [ ] db/seed.py (admin/roles/permissions/demo)
- [ ] 测试: 建表/迁移/种子
- 验收: alembic upgrade head 在 SQLite 与 PG(compose)均通过

### M3 模块 C(用户系统)
- [ ] security.py (Argon2id + JWT access/refresh + jti)
- [ ] refresh_tokens 模型接入
- [ ] auth 端点 (register/login/logout/refresh/me)
- [ ] 登录失败限制 (5 败锁 15min)
- [ ] users 管理端点 + roles/permissions 端点
- [ ] deps: require_auth / require_permission
- [ ] 测试: 注册/登录/刷新/失效/锁定/RBAC/管理员管理
- 验收: 全链路 token 流程 + 权限 gate

### M4 模块 D+E(项目 + 短剧业务)
- [ ] projects CRUD + 归档/恢复/统计 + 成员管理
- [ ] episodes + scripts (upsert/version)
- [ ] characters + scenes + assets (关联过滤)
- [ ] 项目成员权限 gate (owner/admin/member/viewer)
- [ ] 跨用户隔离(普通用户只见自己项目)
- [ ] 测试: 项目全生命周期/成员/剧集/角色/场景/素材/隔离
- 验收: 17 项测试清单全绿

### M5 模块 F(系统管理)
- [ ] system/health 深度 + stats 统计
- [ ] operation_logs 中间件 + 查询端点
- [ ] system/config (DB 存储 + 白名单)
- [ ] services 探测 (comfyui/qwen, httpx 只读探测)
- [ ] 测试: test_system.py
- 验收: 统计准确,日志可查

### M6 部署准备
- [ ] Dockerfile (python:3.12-slim, 非 root, healthcheck)
- [ ] docker-compose.yml (backend + postgres:16 + volume)
- [ ] .env.example 全量
- [ ] README + 启动/停止/日志/备份恢复命令
- 验收: 宿主 compose up → Swagger → 种子数据

### M7 验收文档
- [ ] SECOND_PHASE_REPORT.md / TEST_REPORT.md / API_DOCUMENTATION.md / DEPLOYMENT_GUIDE.md
- [ ] DATABASE_DESIGN.md 终版核对
- [ ] git 提交历史整理(每模块一提交)

## 测试清单映射(任务书第四步 17 项)

| # | 测试项 | 文件 |
|---|--------|------|
| 1 | 数据库连接 | test_health / conftest |
| 2 | 数据库初始化 | test_db_init |
| 3 | 数据库迁移 | test_migrations (alembic 子进程) |
| 4 | 用户注册 | test_auth |
| 5 | 用户登录 | test_auth |
| 6 | Token 刷新 | test_auth |
| 7 | 用户权限 | test_rbac |
| 8 | 项目创建 | test_projects |
| 9 | 项目编辑 | test_projects |
| 10 | 项目删除 | test_projects |
| 11 | 项目列表 | test_projects |
| 12 | 项目成员管理 | test_project_members |
| 13 | 剧集管理 | test_episodes |
| 14 | 角色管理(人物) | test_characters |
| 15 | 场景管理 | test_scenes |
| 16 | API 异常处理 | test_exceptions |
| 17 | 跨用户数据隔离 | test_isolation |

## 风险登记

| 风险 | 缓解 |
|------|------|
| vda1 2.6G | venv+源码 <2G;df 监控;缓存走 /tmp 与 $HOME |
| SQLite vs PG JSONB | 统一用 sqlalchemy JSON 类型;测试不依赖 PG-only 语义 |
| UUID 默认值跨库 | 应用层 default=uuid4,不依赖 DB 端 gen_random_uuid |
| FK 环 (assets↔characters/scenes) | use_alter=True |
| 容器重建 | 代码/venv 在 /workspace 持久卷 |

## 暂停上报条件(任务书第六节)

- 需要宿主执行命令(起 PG 验收容器、挂载)
- 不可逆操作(删数据、覆盖服务)
- 重大架构冲突(发现既有实现冲突)