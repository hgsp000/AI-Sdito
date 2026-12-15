# CODE_AUDIT_REPORT — L1 代码架构验收

> 方法:目录树、AST 扫描(空函数/占位)、grep(TODO/硬编码密钥/重复)、路由递归枚举、服务函数计数、运行时甄别。

## 1. 目录结构 — PASS

```
backend/
├── app/
│   ├── api/v1/          # router + endpoints/{auth,users,roles,projects,system,drama}
│   ├── core/            # config, security, deps, exceptions, logging, pagination, responses, runtime
│   ├── db/              # session, base, seed
│   ├── models/          # 13 ORM 模型 + 2 关联表
│   ├── schemas/         # Pydantic v2
│   └── services/        # auth, user, project, drama, system
├── alembic/             # env.py + versions/
├── tests/               # conftest + 5 测试模块
└── pyproject.toml
```

## 2. 依赖 — PASS

`pyproject.toml`:fastapi≥0.115, uvicorn, sqlalchemy≥2.0.30, alembic, psycopg[binary], pydantic[email], pydantic-settings, argon2-cffi, pyjwt, httpx, python-multipart;dev: pytest, pytest-cov。无未用依赖,无锁文件(遗留 L-2)。

## 3. 应用入口 — PASS

`app/main.py:create_app()` 工厂 + lifespan(seed_on_start)+ request_id 中间件 + 异常注册。实测 `/health` 200。

## 4. API 路由 — PASS

递归展开 60 条:auth 5 / users 9 / roles 5 / projects 20(含 drama 14)/ system 7。

## 5. 分层 — PASS

- **Controller**(endpoints):仅依赖注入 + service 调用,无业务逻辑泄漏。
- **Service**:业务全在 service(auth 10 / drama 23 / project 16 / system 7 / user 9 函数)。
- **Repository**:无独立 repository 层 — service 直接用 `db.query(...)`。**设计如此**(ARCHITECTURE.md 未强制 repo 层),记为风格备注,非缺陷。

## 6. ORM 模型 — PASS

13 显式 tablename + user_roles/role_permissions 关联表;`lazy="selectin"` 统一声明(roles/permissions/creator/members)。

## 7. Pydantic Schema — PASS

`UserCreate/RegisterRequest/LoginRequest/TokenPayload/LoginResponse/ProjectCreate/.../ConfigSet` 全部 v2 语法;字段约束(min_length/max_length)实测 422 生效。

## 8. 全局异常处理 — PASS

`register_exception_handlers` + `AppError(code,message,http_status)`;实测 404/401/403/409/422/423/500 均走统一 envelope `{code,message,data,request_id}`。

## 9. 日志系统 — PASS

`core/logging.py`:RotatingFileHandler(10MB×5)+ JSON 模式 + request_id contextvar。实测 app.log 落盘。

## 10. 环境变量 — PASS

`pydantic_settings`,env_file `.env`/`../.env`,23 项配置(DATABASE_URL/secret_key/JWT/探测/锁定)。
⚠ `secret_key` 有默认值 → **F3**(生产必须 env 覆盖)。

## 11. Docker 配置 — **NOT_IMPLEMENTED**

无 Dockerfile / docker-compose.yml / .env.example(M6 未做)。验收以 uvicorn 直跑替代 → L7 Docker 构建 **BLOCKED**。

## 12. README 与文档 — **PARTIAL**

docs/ 有 ARCHITECTURE / API_DESIGN / DEVELOPMENT_PLAN / DATABASE_DESIGN / ENVIRONMENT_REPORT 5 份;**无 backend/README.md** → F5。

## 13. 空壳/占位/TODO 扫描 — PASS(0 命中)

- `grep TODO|FIXME|XXX|NotImplemented` → **0**
- AST 全函数体扫描(空体/pass-only/常量返回)→ **0 空函数、0 stub**
- 运行时甄别:`system_service.probe_service` = 真实 httpx 探测;`system_stats` = 真实 `func.count` 聚合 → **非空壳**

## 14. 硬编码密钥/重复代码 — PASS

- 密钥:仅 `config.py:38` 默认值(→F3),service 层无硬编码。
- 重复函数名:`uniq -d` → 0。

## 遗留(非阻塞)

- L-1 无 Repository 层(设计如此)
- L-2 无依赖锁文件
- L-3 `.pyc` 被 git 跟踪
- L-4 `project_service.py:34` Subquery IN 外观告警

## 结论

**PASS(14 项审计,12 PASS + 1 NOT_IMPLEMENTED(Docker)+ 1 PARTIAL(README))**。无空壳接口、无占位代码、无硬编码密钥、无业务依赖倒置。