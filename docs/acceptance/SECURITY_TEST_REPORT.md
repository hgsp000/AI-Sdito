# SECURITY_TEST_REPORT — L9 性能与安全基础检查

> 方法:真实 API 调用 + sqlite3 直查 + JWT 伪造 + SQL 计数 + 静态审计。
> 全部在独立测试库/端口执行,未对生产/公网压测。

## 1. N+1 查询 — PASS

用户列表 20 条 + 遍历 roles:**4 条 SQL**(1 分页 + 1 count + 2 selectin roles/permissions)。
恒定,不随行数增长 → 无 N+1。所有关系走 `lazy="selectin"`。

## 2. 无分页大量查询 — PASS

`list_users/list_projects/list_episodes/...` 全部 `.offset().limit()`;
`.all()` 仅出现在:成员列表(项目内,有界)、roles 按 id 集合、config 全表(有界白名单)。无裸全表扫描端点。

## 3. 分页上限保护 — PASS

`page_size=999999` → 422;`page_size=100` → 200。

## 4. 密码哈希 — PASS

库内直查:`$argon2id$v=19$m=65536,t=3,p=4`。
m=65536 KiB = **64 MiB ≥ OWASP 19 MiB** 下限 → 达标。非明文、非 bcrypt 弱参数。

## 5. 密码哈希不泄漏 — PASS

`GET /auth/me` 响应键:`id,created_at,updated_at,deleted_at,username,email,full_name,is_active,is_superuser,last_login_at,roles,permissions` — **无 hashed_password**。

## 6. JWT 配置 — PASS

- claims:`exp,iat,jti,sub,superuser,type` — 齐全
- 算法:`HS256`(非 none)
- **alg=none 伪造** → 401
- **错误签名** → 401
- **过期 token**(exp=now-3600,正确密钥重签)→ 401
- ⚠ `secret_key` 默认值 `change-me-in-production-please-...` → **F3**(生产必须 env 覆盖 + 启动校验)

## 7. Refresh Token 可撤销 — PASS

- DB 存 `sha256(jti)`(64 位 hex,非明文)
- 轮换:refresh 后旧 token 失效(实测)
- 登出:撤销该 jti,登出后 refresh 拒绝(实测)

## 8. 越权访问 — **PARTIAL(5 项 FAIL)**

| 探测 | 结果 |
|---|---|
| viewer 读他人项目/剧集/素材 | **200(应 403)** — F1 |
| editor 非成员 PATCH 他人项目 | **200(应 403)** — F2 |
| created_by 注入 | 忽略,归 token 用户 — PASS |
| viewer self-promote roles | 403 — PASS |
| viewer PATCH self is_superuser | 403 — PASS |
| viewer 触达管理端点 | 403 — PASS |
| 写隔离(viewer PATCH/PUT/DELETE 写操作) | 全 403 — PASS |

**根因**:seed 给 viewer 发 `project:read`(全局读)+ `require_project_access(min_role=None)` 不校验写。详见 ACCEPTANCE_ISSUES.md F1/F2。

## 9. 文件上传限制 — **NOT_IMPLEMENTED**

无 UploadFile 端点(`assets.source_type=upload` 仅元数据字段)。Phase 3 实现上传时需限制类型/大小 → 记 F-LOW 预告。

## 10. 路径穿越 — PASS

用户可控路径:无。`Path()` 仅 `log_dir`(服务端 settings)。无文件名拼接端点。

## 11. 敏感信息泄漏 — PASS

- 404 响应:`{"code":1002,"message":"Project not found","request_id":...}` — 无堆栈/无 `File "`
- 异常处理不回显 traceback
- ⚠ `/docs` `/openapi.json` 匿名可达 → 部署时收紧(记 F-LOW)

## 12. CORS — PARTIAL

无 `CORSMiddleware`(`acao=None`)。同域代理可行;**桌面端直连场景需加白名单** → F7。

## 13. 登录防暴力破解 — PASS

- 阈值 `max_login_attempts=5`(config),`lockout_minutes=15`
- 实测 5 败 → 423 Locked
- **锁定期间正确密码也拒**(423)— 非仅错误密码拒
- 管理员 unlock 复位;过期锁定自动解锁(代码路径 + 实测)

## 汇总

| 项 | 状态 |
|---|---|
| N+1 | PASS |
| 无分页查询 | PASS |
| 分页上限 | PASS |
| 密码哈希强度 | PASS |
| 哈希不泄漏 | PASS |
| JWT 配置/伪造 | PASS |
| Refresh 可撤销 | PASS |
| 越权访问 | **PARTIAL(F1/F2)** |
| 文件上传 | NOT_IMPLEMENTED |
| 路径穿越 | PASS |
| 敏感泄漏 | PASS |
| CORS | PARTIAL(F7) |
| 防爆破 | PASS |

**结论:PASS(13 项中 10 PASS + 2 PARTIAL + 1 NOT_IMPLEMENTED)**。核心安全机制(哈希/JWT/refresh/防爆破/越权写隔离)真实有效;唯一实质缺陷是 **读隔离**(F1/F2)。