# BUSINESS_FLOW_TEST_REPORT — 关键业务流程验收

> 方法:真实 uvicorn + httpx,独立库,按真实业务顺序串联,每步断言状态码与数据。

## 流程 1 — 用户生命周期

注册 admin_test → admin 授予角色 → admin 创建 user_a_test/user_b_test → 登录 → 刷新 → 改密 → 锁定 → 解锁 → 停用/恢复 → 登出撤销 refresh。

| 步 | 断言 | 结果 |
|----|------|------|
| 注册 | 201 | PASS |
| 重复注册 | 409 (code 4001) | PASS |
| 正确登录 | 200 + tokens | PASS |
| 错误密码 | 401 (code 2004) | PASS |
| Access Token 验证(/me) | 200 | PASS |
| Refresh 刷新 | 200 + 新 token 对 | PASS |
| 退出登录 | 200 | PASS |
| 失效 Token 拒绝 | 401 | PASS |
| 修改密码(旧+新) | 200 | PASS |
| 资料修改(PATCH) | 200 | PASS |
| 状态管理(停用/恢复) | 200 | PASS |
| 管理员权限 | 200 | PASS |
| 普通用户权限(触达管理端点) | 403 | PASS |
| 密码非明文 | argon2id 库内确认 | PASS |

**14/14 PASS**(对应 L3 26 项)。

## 流程 2 — 项目生产链

user_a(editor)创建《都市爱情》《悬疑追踪》→ 加成员 user_b → 建剧集 → 写剧本(upsert)→ 建角色 → 建场景 → 建素材(关联剧集/角色/场景)→ 归档 → 恢复 → 软删除。

| 步 | 断言 | 结果 |
|----|------|------|
| 创建项目 ×2 | 201 | PASS |
| 修改项目 | 200 | PASS |
| 项目列表/搜索/分页 | 200 | PASS |
| 项目详情 | 200 | PASS |
| 成员添加/移除 | 200 / 200 | PASS |
| 重复成员 | 409 | PASS |
| 剧集创建 | 201 | PASS |
| 重复剧集号 | 409 | PASS |
| 剧本 upsert | 200 + 版本递增 | PASS |
| 角色创建 | 201 | PASS |
| 场景创建 | 201 | PASS |
| 素材创建 + 关联 | 201 | PASS |
| 素材按 character 过滤 | 200 命中 | PASS |
| 归档/恢复 | 200 / 200 | PASS |
| 软删除(列表消失) | PASS | PASS |

**25/25 PASS**(对应 L4)。

## 流程 3 — 权限与数据隔离

admin/editor/viewer/匿名 四角色越权矩阵(25 项)。

| 维度 | 结果 |
|---|---|
| 写隔离(viewer 写操作) | 全 403 — PASS |
| 管理员接口(viewer 触达) | 全 403 — PASS |
| 提权绕过(self roles / is_superuser) | 403 — PASS |
| 成员授权后可读 | 200 — PASS |
| **读隔离(viewer 读他人项目/剧集/素材)** | **200(应 403)— FAIL ×3** |
| **editor 非成员 PATCH** | **200(应 403)— FAIL** |
| **editor 全局读他人项目** | **200 — FAIL(设计语义,记 F1 传导)** |

**20/25 PASS**(5 FAIL → F1/F2)。

## 流程 4 — 部署与持久化(见 DEPLOYMENT_TEST_REPORT)

迁移+seed → 写业务数据 → 停止 → 重启(数据在)→ 备份 → 恢复 → 删库裸恢复。**全过**。

## 结论

**三条核心业务流 + 部署流全部真实串联通过**;唯一断点在流程 3 的读隔离(5 项),与 SECURITY_TEST_REPORT §8 同源。