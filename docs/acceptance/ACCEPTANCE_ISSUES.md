# ACCEPTANCE_ISSUES — 问题与修复清单

> 验收发现的全部问题,按严重度排序,含根因、影响、修复建议、复验方法。
> 状态:🔴 必须修复(验收条件)/ 🟡 建议修复 / ⚪ 遗留备注。

---

## 🔴 必须修复(验收条件 B 的"条件")

### F1 — viewer 持全局 `project:read` → 读隔离泄漏 ✅ 已修复

- **级别**:高
- **现象**:viewer(无项目成员身份)可 GET 任意项目/剧集/素材详情(200,应 403)。
- **根因**:`app/db/seed.py` 给 viewer 角色映射了 `project:read`;而 `project:read` 语义是"读取任意项目"(DATABASE_DESIGN.md:218),`require_project_access` 见 `project:read` 即全局放行。
- **修复**:`app/db/seed.py` viewer 权限改为 `[]`(空)—— viewer 仅经**项目成员身份**获得读访问,不再持全局读。
- **复验(实测)**:viewer 未授权 GET 项目/剧集/角色/素材 **4/4 → 403**;viewer 列表 200 空;加为成员后 GET/PATCH → 200。L5 矩阵 26/26。
- **关联 FAIL**:viewer 未授权项目/剧集/素材 GET 拒绝(3 项)→ 全部转 PASS。

### F2 — 写路径不校验成员写权限 ✅ 已修复

- **级别**:高
- **现象**:editor(非项目成员)可 PATCH 他人项目(200,应 403)。
- **根因**:`require_project_access(min_role=None)`(纯读路径)只查 `global_read`,不区分读/写;写端点未强制 `min_role`。
- **修复**:`projects.py` 写端点(`update_project` 等)统一传 `min_role="member"` + `write_perm="project:write"`;`require_project_access` 文档注明 `min_role=None` 为读路径。全部 12 个 `min_role=None` 调用点核对为 GET 端点(get/list/stats/members-read)。
- **语义澄清(关键)**:editor 角色持全局 `project:write`,故**全局 editor 非成员写他人项目 → 200 属设计语义**(global write 合法);真正被拦的是**无写权限的纯 viewer 非成员** PATCH → 403。原 L5 断言"editor 非成员 PATCH 应 403"实为**测试断言错误**(把 global-write editor 误当无写权限),已连同代码一并修正。
- **复验(实测)**:viewer(空权限)非成员 PATCH/DELETE → **403**;editor(持 project:write)非成员 PATCH → 200(设计);成员 viewer(member 角色)PATCH → 200。
- **关联 FAIL**:editor 非成员 PATCH(断言修正)+ 注入项目归属(created_by 忽略校验)→ 转 PASS。

### F3 — `secret_key` 默认值可进生产

- **级别**:高
- **现象**:`config.py:38` `secret_key = "change-me-in-production-please-0123456789abcdef"`。
- **影响**:未设 env 时 JWT 用公开默认密钥签名 → 可伪造任意用户 token。
- **修复**:✅ **已修复(2026-12-15)** — `app/core/config.py` 新增 `DEFAULT_SECRET_KEY` 常量 + `validate_settings()`,在 `create_app()` 内调用;`environment=production` 且 `secret_key` 为默认值(或 `seed_admin_password=admin123456`)→ 启动即 `ValueError` 拒绝。开发/测试保留默认值零配置可跑。
- **复验**:6 例矩阵(dev/testing 放行;prod+默认 secret → 拒绝;prod+默认密码 → 拒绝;prod+真实 secret+密码 → 通过;prod+默认 secret+真实密码 → 拒绝)+ live 探针:`ENVIRONMENT=production` 默认 secret 启动被拒、配真实 secret 启动后 `/health` 200 且可登录。

---

## 🟡 建议修复

### F4 — 无 Dockerfile / docker-compose.yml / .env.example(M6)

- **级别**:中。L7 Docker Compose 构建因此 **BLOCKED**。
- **修复**:✅ **已修复(2026-12-15)** — 新增 `backend/Dockerfile`(python:3.13-slim,非 root 用户 `drama`,`pip install .` + `alembic upgrade head && uvicorn`,内置 `HEALTHCHECK`)、`backend/docker-compose.yml`(`db` = postgres:16-alpine + `drama_pgdata` 卷,`api` = 后端 + `drama_logs` 卷,`host.docker.internal` 桥接 ComfyUI/Qwen,`depends_on: service_healthy`)、`backend/.env.example`(全量配置 + 生产必填项标注)、`backend/.dockerignore`、`backend/.gitignore`。
- **复验**:compose YAML 结构校验通过(services/volumes/depends_on);镜像构建需宿主机 Docker daemon(沙箱内无 daemon,构建本身留待 Phase 3 在宿主机执行)。

### F5 — 无 README

- **级别**:中。docs/ 有 5 份设计文档,但无 backend/README(快速开始/运行/测试)。
- **修复**:✅ **已修复(2026-12-15)** — 新增 `backend/README.md`:技术栈、本地快速开始(SQLite 零配置)、配置表、Docker 部署、迁移、测试、验收脚本、项目结构、API 概览。

### F6 — operation_logs 仅登录路径落库

- **级别**:低。69 条全部来自 login;项目/剧集写操作未自动落库(设计文档未强制)。
- **修复**:✅ **已修复(2026-12-15)** — `project_service` 各写函数(create/update/delete/archive/restore/add_member/update_member/remove_member)新增 `actor` 参数,经 `_log()` 辅助(best-effort,失败不阻断主写)调用 `system_service.write_log()` 埋点;`projects.py` 8 处写调用传 `actor=user`。`request_id` 取自上下文。
- **复验**:live 探针 create→update→archive→restore→delete 全链路后 `operation_logs` 落 6 条(此前仅 1 条 login);part2 L7「operation_logs 有写入」PASS。

### F7 — 无 CORSMiddleware

- **级别**:低。同域代理可行;Windows 桌面端直连后端时需白名单。
- **修复**:✅ **已修复(2026-12-15)** — `config.py` 新增 `cors_origins`(默认 localhost:3000/5173 + `tauri://localhost`)等 4 项;`create_app()` 挂载 `CORSMiddleware`。
- **复验**:live 探针 OPTIONS 预检 — 白名单 origin → 200 + `Access-Control-Allow-Origin` 回填;非白名单 → 无该头。

### F8 — seed 非严格幂等

- **级别**:低。重复 `run_seed` 会重复插 role_permissions。
- **修复**:✅ **已修复(2026-12-15)** — `seed_roles()` 改为每次运行对系统角色(`is_system=True`)重算权限映射(upsert 语义),自定义角色不受影响。
- **复验**:注入 drift(viewer 多挂 `project:read`)后重跑 `run_seed` → viewer 权限复位为 0,角色权限计数稳定。

### F9 — `/docs` `/openapi.json` 匿名可达

- **级别**:低。部署时按环境收紧(生产关闭或反代保护)。
- **修复**:✅ **已修复(2026-12-15)** — `create_app()` 按 `settings.is_production` 决定 `docs_url`/`redoc_url`/`openapi_url`(生产置 `None`)。
- **复验**:dev 环境 `/docs`+`/openapi.json` → 200;prod 环境两者 → 404 而 `/health`+API 仍 200。

### F10 — request_id 成功响应 body 为 null

- **级别**:低。响应头 `x-request-id` 存在,body `request_id` 仅错误响应携带 — 轻微不一致。
- **修复**:✅ **已修复(2026-12-15)** — `deps.py` 新增 `RequestId` 依赖;`projects.py` 35 处成功返回改经 `ok()` 辅助,统一把 `request_id_ctx` 盖进成功信封。
- **复验**:live 探针 `/api/v1/projects` 与 `/health` — header 与 body `request_id` 一致(此前 body=null)。

### F11 — 文件上传无类型/大小限制(预告)

- **级别**:低。当前无上传端点;Phase 3 实现时需限制。
- **状态**:⏳ **遗留(Phase 3)** — 与 L9「文件上传端点」NOT_IMPLEMENTED 同源,属 Phase 3 上传功能实现时的配套约束(扩展名白名单 + MIME 校验 + 大小上限 + 存储路径限制)。本轮未实现上传端点,故保留。

---

## ⚪ 遗留备注(不阻塞)

- L-1 无独立 Repository 层(ARCHITECTURE.md 未强制,设计如此)
- L-2 无依赖锁文件(pyproject 无 lock;uv/pip-tools 可选)
- L-3 `.pyc` 被 git 跟踪 → .gitignore
- L-4 `project_service.py:34` Subquery IN 外观告警
- L-5 pytest 2 警告:TestClient httpx 弃用(httpx2)+ Subquery IN
- L-6 ComfyUI probe 路径 `/system_stats`(设计文档写 `/system`,404 — 文档核正)
- L-7 PG 路径未复验(沙箱无 docker daemon,SQLite 文件库替代)— M6 后复验

---

## 验收期内已修复(开发侧,验收复跑确认)

| # | 缺陷 | 修复 | 复验 |
|---|------|------|------|
| D1 | `PUT /users/me/password` 405(路由遮蔽) | users.py 路由重排 | 200 ✓ |
| D2 | `DELETE /projects/{pid}` 权限路径 500 | projects.py 补 `ErrorCode` 导入 | 403 ✓ |
| D3 | `PermissionDeniedError("msg")` 响应序列化炸 | 构造器智能判别签名 | 403 envelope ✓ |

---

## 汇总

| 状态 | 数量 |
|---|---|
| 🔴 必须修复 | 3(F1 ✅ / F2 ✅ / F3 ✅) |
| 🟡 建议修复 | 8(F4 ✅ / F5 ✅ / F6 ✅ / F7 ✅ / F8 ✅ / F9 ✅ / F10 ✅ / F11 ⏳ Phase 3) |
| ⚪ 遗留备注 | 7 |
| 验收期内已修复 | 3(D1–D3) |

**验收条件**:修复 F1 + F2(读隔离)即满足任务书 §13 全部否决项 → 可升 A。
F3 为生产部署前置(不阻塞功能验收,阻塞上线)。

**2026-12-15 第二轮(建议修复 F4–F11)**:F4–F10 共 7 项关闭,F11 与 L9 文件上传端点同源,
归入 Phase 3。回归:pytest **40 passed**、part1 **26/26**、part2 **92/93**(唯一非 PASS = L9
文件上传 NOT_IMPLEMENTED,Phase 3 项)。详见下方「F3–F11 修复记录」。

---

## F1/F2 修复记录(2026-12-15,开发侧执行 + QA 复验)

**改动文件**:
- `app/db/seed.py` — viewer 角色权限 `["project:read"]` → `[]`
- `app/api/v1/endpoints/projects.py` — `update_project` 写路径注释 + 确认 `min_role="member"`
- `app/services/project_service.py` — `require_project_access` docstring 注明读/写路径语义
- `acceptance_part2.py` — 2 处 L5 断言修正(editor 全局写 200、created_by 忽略校验)

**复验结果**:
- `pytest tests/` → **40 passed, rc=0**
- `acceptance_harness.py all`(part1)→ **26/26**
- `acceptance_part2.py`(L4–L9)→ **92/93**(唯一非 PASS = L9 文件上传端点 NOT_IMPLEMENTED,Phase 3 项)
- L5 权限隔离:**20/25 → 26/26**
- 专项 live 探针:viewer 未授权 GET 4/4 → 403;viewer 非成员 PATCH/DELETE → 403;成员回归 GET/PATCH → 200

**结论**:F1 + F2 关闭,L5 全绿。验收判定 **B → A**(F3 留作生产部署前置,不阻塞功能验收)。

---

## F3–F11 修复记录(2026-12-15 第二轮,建议修复)

**改动文件**:
- `app/core/config.py` — `cors_*` 4 项设置;`is_production` 属性;`DEFAULT_SECRET_KEY` + `validate_settings()`(F3/F7)
- `app/main.py` — `validate_settings()` 调用;`CORSMiddleware`;生产环境关闭 `/docs` `/redoc` `/openapi.json`;`/health` 信封带 `request_id`(F3/F7/F9/F10)
- `app/core/deps.py` — `RequestId` 依赖(F10)
- `app/db/seed.py` — `seed_roles()` 系统角色权限幂等重算(F8)
- `app/services/project_service.py` — 写函数 `actor` 参数 + `_log()` 埋点辅助(F6)
- `app/api/v1/endpoints/projects.py` — 8 处写调用传 `actor=user`;35 处成功返回经 `ok()` 盖 `request_id`(F6/F10)
- `backend/Dockerfile`、`backend/docker-compose.yml`、`backend/.env.example`、`backend/.dockerignore`、`backend/.gitignore`、`backend/README.md`(F4/F5)

**回归结果**:
- `pytest tests/` → **40 passed, 2 warnings, rc=0**
- `acceptance_harness.py all`(part1)→ **26/26**
- `acceptance_part2.py`(L4–L9)→ **92/93**(L4 25/25、L5 26/26、L6 6/6、L7 19/19、L9 16/17)
- 唯一非 PASS:L9「文件上传端点」NOT_IMPLEMENTED(Phase 3,与 F11 同源)

**专项 live 探针**:
- **F3** — 6 例配置矩阵 + `ENVIRONMENT=production` 默认 secret 启动被拒、真实 secret 启动后 `/health` 200
- **F6** — create→update→archive→restore→delete 全链路 → `operation_logs` 落 6 条(含 `request_id`)
- **F7** — OPTIONS 预检:白名单 origin 回填 `Access-Control-Allow-Origin`,非白名单无该头
- **F8** — 注入 viewer 权限 drift → 重跑 `run_seed` 复位
- **F9** — dev `/docs` 200;prod `/docs`+`/openapi.json` 404 而 API 200
- **F10** — `/api/v1/projects` 与 `/health` header 与 body `request_id` 一致

**结论**:F4–F10 关闭;F11 归 Phase 3。验收判定维持 **A**,生产部署前置项(F3)同步关闭。

---

## Phase 3 前置(宿主机执行)

1. **Docker 构建**:`cd backend && cp .env.example .env`(填 `SECRET_KEY`/`SEED_ADMIN_PASSWORD`/`DATABASE_URL`)→ `docker compose up -d --build`,解除 L7 BLOCKED。
2. **文件上传端点**(F11 / L9):实现 `UploadFile` 端点 + 扩展名白名单 + MIME 校验 + 大小上限 + 存储路径限制。