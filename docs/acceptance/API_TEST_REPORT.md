# API_TEST_REPORT — L6 API 遍历 + L8 自动化测试

> 方法:OpenAPI 全路由枚举 + 真实 uvicorn(127.0.0.1:18099)+ httpx;pytest 全量实跑取退出码。

## L6 — API 接口遍历

### 路由清单(60 条)

auth 5 / users 9 / roles 5 / projects 20(含 drama_router 14)/ system 7。

### 自动化遍历结果

对 OpenAPI 全路由做匿名 + 各角色探测:

| 检查 | 结果 |
|---|---|
| HTTP 方法/路径枚举 | PASS(60 条全部展开) |
| 身份认证(匿名 401) | PASS — 除 `/api/v1/system/health`(设计公开)外全部 401 |
| 权限验证(无权限角色 403) | PASS — viewer 触达管理端点 403(user:manage/role:manage/system:read/system:config) |
| 参数验证(422) | PASS — 缺必填 name、超长 name(200 字符)、非法 email、短密码(<6)、超长 page_size |
| 响应格式 | PASS — 统一 envelope `{code,message,data,request_id}` |
| 状态码 | PASS — 200/201/401/403/404/409/422/423 实测分布正确 |
| 异常处理 | PASS — 404 不泄漏堆栈(`{"code":1002,"message":"Project not found","request_id":...}`) |

### 边界探测

- 500KB 请求体 → 422(体大小/字段校验保护)
- `page_size=999999` → 422(分页上限)
- 不存在 UUID → 404
- 未知子路径 → 404

## L8 — 自动化测试

```
$ /workspace/.venv/bin/python -m pytest tests/
40 passed, 2 warnings in 22.69s
退出码 rc = 0
```

| 指标 | 值 |
|---|---|
| 总测试数 | **40** |
| 通过 | **40** |
| 失败 | **0** |
| 跳过 | **0** |
| 退出码 | **0** |
| 警告 | 2(外观:TestClient httpx 弃用;project_service.py:34 Subquery IN) |

**分布**:auth 9 / drama 4 / health 3 / projects 7 / system 6 / users 11。

**无跳过计通过**:skipped=0,40 项全部真实执行。

**修复后复跑 3 次均 40 passed**(路由重排、ErrorCode 导入、异常签名各触发一次回归)。

## 集成测试覆盖(真实 API,非 mock)

- 注册→角色授予→创建用户→登录→刷新→登出→锁定→解锁→改密→停用/恢复(L3,26 项)
- 项目 CRUD/成员/归档/软删 + 剧集/剧本/角色/场景/素材(L4,25 项)
- 权限矩阵 admin/editor/viewer/匿名(L5,25 项)
- 越权参数绕过:created_by 注入(忽略,归 token 用户)、self-promote roles 403、self is_superuser 403
- 并发:20 线程 50 混合请求 50/50 200

## 结论

**PASS** — 60 路由遍历全拦截、参数校验生效、响应格式统一;pytest 40/40 rc=0 无跳过。
遗留:request_id 在成功响应 body 为 null(仅错误响应携带)— 轻微不一致(PARTIAL)。