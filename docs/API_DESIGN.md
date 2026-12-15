# API_DESIGN.md — API 接口设计

Base URL: `/api/v1`。统一响应 `{code, message, data, request_id}`。认证 `Authorization: Bearer <access>`。
分页参数 `page`(1+)/`page_size`(1-100, 默认20);列表响应 `data: {items, total, page, page_size}`。

## 1. Auth `/api/v1/auth`

| 方法 | 路径 | 说明 | 权限 | 成功 |
|------|------|------|------|------|
| POST | /auth/register | 注册(首个用户可自注册;后续需 user:manage 或开放策略见 §6) | 公开* | 201 UserRead |
| POST | /auth/login | 登录 → access+refresh | 公开 | 200 TokenPair+UserRead |
| POST | /auth/logout | refresh 失效(登出) | auth | 200 |
| POST | /auth/refresh | refresh 轮换 → 新 pair | 公开(body) | 200 TokenPair |
| GET | /auth/me | 当前用户+角色+权限 | auth | 200 MeRead |

*注册策略: `ALLOW_OPEN_REGISTRATION`(默认 true, 首个用户自动 superuser+admin 角色;后续注册者 editor)。

## 2. Users `/api/v1/users` (user:manage)

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /users | 列表(分页/search/status) |
| POST | /users | 管理员创建用户 |
| GET | /users/{id} | 详情(含角色) |
| PATCH | /users/{id} | 更新资料/is_active |
| DELETE | /users/{id} | 软删除 |
| PUT | /users/{id}/roles | 设置角色 |
| POST | /users/{id}/unlock | 解锁(清 failed_login/locked_until) |
| PUT | /users/me/password | 修改自己密码(需旧密码) |
| PUT | /users/{id}/password | 管理员重置(免旧密码) |

## 3. Roles & Permissions `/api/v1/roles` (role:manage / system:read)

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /roles | 列表(含权限) |
| POST | /roles | 创建角色 |
| PATCH | /roles/{id} | 改名/描述 |
| DELETE | /roles/{id} | 删除(is_system 保护) |
| PUT | /roles/{id}/permissions | 设置权限集 |
| GET | /permissions | 权限目录 |

## 4. Projects `/api/v1/projects`

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /projects | 列表: 成员可见全部? 否——普通用户仅自己参与的项目;project:read 见全部。search/status/分页 | auth+成员制 |
| POST | /projects | 创建(创建人自动 owner 成员) | project:create |
| GET | /projects/{pid} | 详情 | 成员 |
| PATCH | /projects/{pid} | 编辑 | project:write |
| DELETE | /projects/{pid} | 软删除 | project:delete 或 owner |
| POST | /projects/{pid}/archive | 归档 | project:write |
| POST | /projects/{pid}/restore | 恢复归档 | project:write |
| GET | /projects/{pid}/stats | 统计(剧集/角色/场景/素材计数) | 成员 |

## 5. Project Members `/api/v1/projects/{pid}/members`

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | .../members | 成员列表 | 成员 |
| POST | .../members | 添加成员 {user_id, role} | project:member/owner |
| PATCH | .../members/{mid} | 改角色 | project:member/owner |
| DELETE | .../members/{mid} | 移除(owner 保护) | project:member/owner |

## 6. Episodes & Scripts

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /projects/{pid}/episodes | 列表(分页/number 排序) |
| POST | /projects/{pid}/episodes | 创建(episode_number 项目内唯一) |
| GET | /episodes/{eid} | 详情(含 script) |
| PATCH | /episodes/{eid} | 编辑 |
| DELETE | /episodes/{eid} | 软删除 |
| GET | /episodes/{eid}/script | 取剧本 |
| PUT | /episodes/{eid}/script | 创建/更新剧本(upsert, version+1) |

## 7. Characters / Scenes / Assets

| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | /projects/{pid}/characters | 列表/创建 |
| GET/PATCH/DELETE | /characters/{cid} | 详情/编辑/软删 |
| GET/POST | /projects/{pid}/scenes | 列表/创建 |
| GET/PATCH/DELETE | /scenes/{sid} | 详情/编辑/软删 |
| GET/POST | /projects/{pid}/assets | 列表(按 episode/character/scene/type 过滤)/上传元数据注册 |
| GET/PATCH/DELETE | /assets/{aid} | 详情/编辑/软删 |

## 8. System `/api/v1/system`

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /system/health | 深度健康(DB ping + 版本 + uptime) | 公开(浅)/system:read(深) |
| GET | /system/stats | 用户数/项目数/项目状态分布/剧集素材计数 | system:read |
| GET | /system/operation-logs | 查询(actor/entity/action/时间范围/分页) | system:read |
| GET | /system/config | 基础配置(白名单项) | system:config |
| PUT | /system/config | 更新 | system:config |
| GET | /system/services/comfyui | ComfyUI 探测(base_url 配置) | system:read |
| GET | /system/services/qwen | Qwen 探测 | system:read |

## 9. 未来集成契约(本阶段仅声明,不实现调度)

- `POST /api/v1/projects/{pid}/assets/generate` — AI 生成任务提交(ComfyUI workflow / Qwen 剧本生成),返回 task 引用写 assets(external_ref)。
- `GET /api/v1/episodes/{eid}/script/generate` — Qwen 生成剧本草稿。
- `assets.generation_params` JSONB 存 workflow/参数快照;`source_type` 区分来源。

## 10. 错误响应示例

```json5
// 401 + code 2004
{ "code": 2004, "message": "Invalid credentials", "data": null, "request_id": "…" }
// 422 → 1001
{ "code": 1001, "message": "Validation error", "data": { "errors": [ {"loc": [...], "msg": "..."} ] }, "request_id": "…" }
// 409 + 4001
{ "code": 4001, "message": "Username already exists", "data": null, "request_id": "…" }
```

## 11. OpenAPI 约定

- tag 分组: auth/users/roles/projects/members/episodes/scripts/characters/scenes/assets/system。
- summary 中文可读;response_model 全量声明;`/docs` Swagger UI + `/redoc`。
- 安全方案: `BearerAuth` (HTTPBearer) 全局注册,公开端点显式豁免。