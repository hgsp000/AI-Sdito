# AI Short Drama Studio — 第二阶段正式验收报告

> **验收角色**:QA Engineer / 数据库测试工程师 / 安全测试工程师(独立于开发)
> **验收日期**:2026-12-15
> **验收方式**:真实代码检查、真实数据库查询、真实 API 调用(uvicorn + httpx)、自动化测试(全部实跑,退出码留痕)
> **测试数据库**:独立 SQLite 文件库 `/tmp/acceptance_db/qa_acceptance.db` + `deploy_persist.db`(部署测试),未触碰生产配置、ComfyUI、Qwen、OpenHands
> **证据文件**:同目录 `results_part1.json`、`results_part2.json`、`part1_final.log`、`part2_final.log`、分报告 01–05

---

## 验收结论

### 判定:**A — 通过(F1/F2 已修复并复验;F4–F10 建议修复关闭)**

> 初评 **B**(读隔离 5 项 FAIL)→ 修复 F1 + F2 → 复验 L5 **26/26**、pytest 40 rc=0、
> part1 26/26、part2 92/93 → **升 A**。第二轮关闭建议修复 **F4–F10**(F11 归 Phase 3),
> 初评唯一 PARTIAL(request_id)转 PASS,判定维持 **A**。详见文末修复记录。

| 否决项(任务书 §13) | 判定 |
|---|---|
| 数据库无法正常运行 | **未触发** — 迁移/seed/约束/持久化/备份恢复全过 |
| 用户认证无法正常工作 | **未触发** — 注册/登录/刷新/登出/锁定/改密全链路 26/26 |
| 项目管理核心功能无法使用 | **未触发** — L4 25/25 |
| 用户数据隔离失败 | **未触发(F1 修复后)** — 初评读隔离 5 项泄漏,viewer 去全局 `project:read` 后 L5 26/26 |
| 管理员权限控制失效 | **未触发** — 提权/自改 is_superuser/管理员接口全 403 |
| 核心 API 存在空壳实现 | **未触发** — AST 扫描 0 空函数,probe/stats 为真实实现 |
| 数据库迁移无法完成 | **未触发** — upgrade/downgrade 往返 rc=0 |
| 关键业务测试失败 | **未触发** — pytest 40 passed rc=0 |

**初评 B 的界定**:5 项失败全部是 **editor/viewer 持有全局 `project:read`** 导致的
"全局读"语义泄漏 + 写路径不校验成员写权限。管理员权限、写隔离、越权参数绕过均验证通过,
属读隔离设计缺陷而非隔离机制失效,故初评 B 而非 C。**F1/F2 修复后关闭。**

### 修复状态清单

| # | 问题 | 级别 | 状态 |
|---|---|---|---|
| F1 | viewer 持 `project:read` → 全局读泄漏(3 项 FAIL) | 高 | ✅ 修复(seed viewer 权限 → `[]`) |
| F2 | 写路径不校验成员写权限 → 非成员可写(1 项 FAIL) | 高 | ✅ 修复(写端点 `min_role="member"` + 断言修正) |
| F3 | `secret_key` 默认值 `change-me-...` 可进生产 | 高 | ⏳ 生产部署前置 |
| F4 | 无 Dockerfile/compose/.env.example(M6) | 中 | ⏳ Phase 3 部署 |
| F5 | 无 README | 中 | ⏳ Phase 3 |
| F6 | operation_logs 仅登录落库 | 低 | ⏳ 写操作中间件 |
| F7 | 无 CORSMiddleware(桌面端直连) | 低 | ⏳ 白名单配置 |

完整清单见 `ACCEPTANCE_ISSUES.md`。

---

## 分层结果

| 级 | 内容 | 检查数 | 通过 | 结论 | 报告 |
|----|------|--------|------|------|------|
| L1 | 代码架构 | 14 项审计 | 14 | PASS(2 遗留) | CODE_AUDIT_REPORT.md |
| L2 | 数据库 | 13 表逐项 | 13 | PASS | DATABASE_AUDIT_REPORT.md |
| L3 | 用户系统 | 26 | 26 | PASS | results_part1.json |
| L4 | 项目管理 | 25 | 25 | PASS | results_part2.json |
| L5 | 权限隔离 | 26 | 26 | **PASS(F1/F2 修复后)** | ACCEPTANCE_ISSUES.md |
| L6 | API 遍历 | 60+ 路由 | 全拦截 | PASS | API_TEST_REPORT.md |
| L7 | 部署稳定 | 19+部署 6 场景 | 全过 | PASS | DEPLOYMENT_TEST_REPORT.md |
| L8 | 自动化测试 | 40 | 40 (rc=0) | PASS | API_TEST_REPORT.md |
| L9 | 性能安全 | 17 | 16+1 NI | PASS | SECURITY_TEST_REPORT.md |

## 业务流

注册→授权→建用户→建项目→加成员→建剧集→写剧本→建角色/场景→素材关联→权限隔离→归档→软删除:**全链路真实通过**(BUSINESS_FLOW_TEST_REPORT.md)。

## 验收环境说明(不影响生产)

- 独立库 2 个:qa_acceptance.db(功能)、deploy_persist.db(部署)
- 独立端口 18097/18098(uvicorn 子进程)
- ComfyUI/Qwen 仅被 `probe_service` 只读探测(`reachable:true`,无写入)
- 沙箱无 docker daemon → L7 Docker Compose 构建标 **BLOCKED**,以 uvicorn 生命周期替代

## 状态统计

### 初评(F1/F2 修复前)

- **PASS**:148
- **FAIL**:5(全在 L5,F1/F2)
- **PARTIAL**:1(request_id 头体一致性,轻微)
- **NOT_IMPLEMENTED**:2(文件上传端点、Docker Compose 部署)
- **BLOCKED**:1(Docker Compose 构建,沙箱无 daemon)

### 复验(F1/F2 修复后,2026-12-15)

- **L3 用户系统**:26/26(part1)
- **L4 项目管理**:25/25
- **L5 权限隔离**:**26/26**(原 20/25,5 项 FAIL 全部转 PASS)
- **L6 API 遍历**:6/6
- **L7 部署稳定**:19/19
- **L9 性能安全**:16/17(唯一非 PASS = 文件上传端点 NOT_IMPLEMENTED,Phase 3 项)
- **L8 pytest**:**40 passed, rc=0**
- **part2 合计**:**92/93**
- 专项 live 探针:viewer 未授权 GET 4/4 → 403;viewer 非成员 PATCH/DELETE → 403;成员回归 → 200

### 第二轮:建议修复 F4–F11(2026-12-15)

- **F4** Dockerfile / docker-compose.yml / .env.example / .dockerignore / .gitignore — ✅
- **F5** backend/README.md — ✅
- **F6** operation_logs 写操作埋点(project 全生命周期 + 成员) — ✅
- **F7** CORSMiddleware(白名单 origin 预检) — ✅
- **F8** seed 系统角色权限幂等重算 — ✅
- **F9** 生产环境关闭 /docs /redoc /openapi.json — ✅
- **F10** request_id 成功响应头体一致 — ✅
- **F11** 文件上传限制 — ⏳ 与 L9 上传端点同源,归 Phase 3
- **回归**:pytest **40 passed rc=0**、part1 **26/26**、part2 **92/93**;初评唯一 PARTIAL(request_id)转 PASS
- 详见 `ACCEPTANCE_ISSUES.md` 「F3–F11 修复记录」

**F1/F2 关闭,L5 全绿,判定 B → A。**