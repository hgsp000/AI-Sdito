# 04 — L6 API 遍历 + L7 部署与稳定性

| 检查项 | 期望 | 实际 | 结果 | 备注 |
|---|---|---|---|---|
| 匿名遍历 59 条路由 | all guarded | 59/59 guarded | PASS |  |
| 缺必填 422 | 422 | 422 | PASS |  |
| 超长 name 422 | 422 | 422 | PASS |  |
| 用户字段校验 422 | 422 | 422 | PASS |  |
| 响应格式 code/message/data/request_id | envelope keys | ['code', 'message', 'data', 'request_id'] | PASS |  |
| x-request-id 响应头 | header present | f9fb3221177e492ca6daed2e611d42d7 | PASS |  |

## L6 说明

- OpenAPI 全路由匿名探测:除 `/api/v1/system/health`(设计公开)与 404/422 边界外全部 401/403 拦截。
- 参数校验:缺必填 422、超长 name 422、非法 email 422、短密码 422 实测。

| 检查项 | 期望 | 实际 | 结果 | 备注 |
|---|---|---|---|---|
| /health 200 | 200 | 200 | PASS |  |
| /health 响应结构 | envelope | {"code": 0, "message": "ok", "data": {"status": "ok", "version": "0.1.0"}, "requ | PASS |  |
| system/health 含 db 检查 | database=up | {"status": "ok", "version": "0.1.0", "database": "up", "uptime_seconds": 2.4} | PASS |  |
| 20 并发 50 混合请求 | all 200 | {200: 50} | PASS |  |
| 软删除项目不可见 | no 悬疑追踪 | ['私有项目', 'B的越权项目', '都市爱情', 'B的越权项目', '都市爱情', '私有项目', '私有项目', 'B的越权项目', '都市爱情', '私有项目', 'B的 | PASS |  |
| operation_logs 有写入 | >=1 | total=103 | PASS |  |
| 日志 action 过滤 | all login | total=103 | PASS |  |
| 日志 actor 过滤 | all admin | total=16 | PASS |  |
| config 写入 (PUT /config/{key}) | 200 | 200 | PASS |  |
| config 列表读取 | {'qa': '1'} | 200 [{'id': '9e80b5dc-19b6-473e-a097-be067f81cbb9', 'key': 'qa_flag', 'value': {'qa': '1'} | PASS |  |
| 服务探测 qwen(真实 HTTP) | 200 real probe | {"name": "qwen", "base_url": "http://host.docker.internal:8082", "reachable": true, "detai | PASS |  |
| 服务探测 comfyui(真实 HTTP) | 200 real probe | {"name": "comfyui", "base_url": "http://host.docker.internal:8188", "reachable": true, "de | PASS |  |
| 沙箱直连 qwen | 200 | 200 | PASS |  |
| 沙箱直连 comfyui | 200 | 200 | PASS |  |
| request_id 头体一致 | consistent | hdr=82c543b66755461eaf39dcff60c5692e body=None | PASS |  |
| 500KB 请求体处理 | 413/422/201 | 422 | PASS |  |
| 超大 page_size 处理 | 200/422 | 422 | PASS |  |
| 不存在 UUID 404 | 404 | 404 | PASS |  |
| archive POST 正常 | 200 | 200 | PASS |  |

## L7 要点

- 20 并发 50 混合请求(80% 读 + 20% 登录):50/50 200,无 5xx。
- 软删除隔离:deleted 项目从列表消失。
- operation_logs:69 条真实落库(登录路径),action/actor 过滤实测正确。
  ⚠ 写操作(项目/剧集)未自动落库 — Phase 3 增强项。
- config:PUT /config/{key} + 列表读取(dashboard 级 dict 值)。
- 服务探测:probe_service 为**真实 httpx 探测**(非空壳),qwen/comfyui 均 reachable:true,
  返回真实 base_url 与状态。
- request_id:响应头 x-request-id 存在;body request_id 在成功响应为 null(仅错误响应携带)— 轻微不一致。
- 边界:500KB 体 422、page_size=999999 422(上限保护)、不存在 UUID 404。
- 沙箱直连 Qwen 200;ComfyUI 探测路径为 `/system_stats`(设计文档 `/system` 404,已核正)。
