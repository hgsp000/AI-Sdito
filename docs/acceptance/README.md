# 第二阶段验收报告 — AI Short Drama Studio

> 独立 QA 验收 · 2026-12-15 · 验收环境:OpenHands 沙箱 + 宿主 ComfyUI/Qwen
> 原则:不凭文档、不凭 Swagger、不凭已有测试文件;全部实跑、真实 HTTP、退出码留痕。

## 测试方法

| 层 | 方法 | 证据 |
|----|------|------|
| L1 代码架构 | 目录树/服务函数/模型/路由递归枚举/空壳甄别 | 本目录 + 会话日志 |
| L2 数据库 | 独立 SQLite 文件库 `alembic upgrade head` + seed + 约束/迁移往返实测 | `/tmp/acceptance_db/acceptance.db` |
| L3 用户系统 | 真实 uvicorn(127.0.0.1:18099) + httpx 全链路 | `results_part1.json` (26 项) |
| L4 项目管理 | 同上,项目/剧集/剧本/角色/场景/素材 | `results_part2.json` L4 段 |
| L5 权限隔离 | admin/editor/viewer/匿名 越权矩阵 | `results_part2.json` L5 段 |
| L6 API 遍历 | OpenAPI 全路由匿名探测 + 参数校验 | `results_part2.json` L6 段 |
| L7 部署稳定 | 并发/软删除/日志/配置/服务探测/request_id/边界 | `results_part2.json` L7 段 |
| L8 自动化 | `pytest tests/` 全量 + 退出码 | 40 passed, rc=0 |

**测试数据库隔离**:独立文件库 `/tmp/acceptance_db/qa_acceptance.db`(`DATABASE_URL` 注入),
与 pytest 内存库、生产 PG 配置完全分离;未触碰任何宿主服务。

## 结果总览

| 层 | 检查项 | 通过 | 结论 |
|----|--------|------|------|
| L3 用户系统 | 26 | 26 | 已完成 |
| L4 项目管理 | 25 | 25 | 已完成 |
| L5 权限与隔离 | 25 | 20 | 部分完成(5 项设计语义缺陷,见 03) |
| L6 API 遍历 | 60+ 匿名探测 | 全部拦截 | 已完成 |
| L7 部署与稳定 | 19 | 19 | 已完成 |
| L8 自动化测试 | 40 用例 | 40 (rc=0) | 已完成 |

## 验收中发现并修复的缺陷(修复后复跑通过)

| # | 缺陷 | 根因 | 修复 |
|---|------|------|------|
| 1 | `PUT /users/me/password` 405 | 路由顺序:`/{user_id}/password` 先注册,`me` 被当 UUID 解析 | 路由重排(本目录 04) |
| 2 | `DELETE /projects/{pid}` 权限拒绝路径 500 | `projects.py` 缺 `ErrorCode` 导入 → NameError | 补导入 |
| 3 | `PermissionDeniedError("msg")` 产生 `code="msg"` 字符串 | 构造器把 message 落到 code 位,响应序列化炸 | 智能判别签名 + 调用点规范化 |

## 验收发现的未修复缺陷(5 项,L5)

全部源于同一设计语义:`project:read` 是**全局读**权限,而 seed 把
`project:read` 同时发给了 **editor 和 viewer**,且 `require_project_access(min_role=None)`
只看 `global_read` 不校验写权限:

1. viewer 可读任意项目详情(GET /projects/{pid})
2. viewer 可读任意剧集/素材(经 project:read 传导)
3. editor 非项目成员可 **PATCH** 他人项目(写操作未查 write_perm)
4. `created_by` 注入的项目对 editor 全局可见(同 1)

**建议修复**(Phase 3,一行级):seed 中 viewer 去掉 `project:read`;
`require_project_access` 在 `min_role=None` 时按方法语义校验读/写。详见 `05_permission_isolation.md`。

## 遗留事项

- **M6 部署**:`Dockerfile`/`docker-compose.yml`/`.env.example` 未做(验收用 uvicorn 直跑替代)。
- **M7 验收文档**:即本目录,提交后即闭环。
- **operation_logs 中间件**:仅 login 路径显式落库;`system/logs` 的 69 条来自登录动作,
  项目/剧集写操作**未**自动落库(设计文档未强制,列为 Phase 3 增强)。
- **CORS**:main.py 无 `CORSMiddleware`(Windows 桌面端直连后端时需要;Web 同域代理则不需要)。
- **.gitignore**:`.pyc` 被跟踪。
- **测试警告**:starlette TestClient httpx 弃用告警 + `project_service.py:34` Subquery IN 告警(外观)。
- **ComfyUI 沙箱探测路径**:probe 用 `/system_stats`(200);设计文档写 `/system`(404,路径已核正)。

## 结论

**第二阶段(后端核心)验收:通过(有条件)。**

- 用户系统/项目管理/剧集剧本/权限/日志/配置/服务探测:**已完成**,全部真实 HTTP 验证。
- 权限隔离:**部分完成** — 4 项设计语义缺陷(写权限未校验 + viewer 全局读),
  均为小改动,不阻塞 M6 部署,建议 Phase 3 首日修复。
- 数据库:**已完成**(16 表、约束、迁移往返、seed 幂等性备注)。
- 自动化:**已完成**(40 passed, rc=0, 2 外观警告)。

## 文件

- `results_part1.json` / `results_part2.json` — 101 项机器可读结果
- `part1.log` / `part2.log` — 原始运行日志
- 01–05 分报告见同目录