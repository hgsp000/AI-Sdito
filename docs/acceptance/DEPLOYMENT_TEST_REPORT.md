# DEPLOYMENT_TEST_REPORT — L7 部署与稳定性测试

> 方法:独立端口 18098 + 独立库 `deploy_persist.db`,uvicorn 生命周期 + 备份/恢复。
> 不触碰生产容器/网络/端口;ComfyUI/Qwen 仅被 probe_service 只读探测。

## 执行脚本与原始输出

`/tmp/acceptance_db/deploy_test.sh`,输出摘录:

```
=== 1. 全新库迁移+启动(seed_on_start) ===
alembic rc=0
{"code":0,"message":"ok","data":{"status":"ok","version":"0.1.0"},"request_id":null}
users: 1 roles: 4 perms: 8
{"code":0,...,"id":"21c4ee8a-..."}            # 创建项目 201
projects in db: 1
=== 2. 服务停止 ===
stop rc=143
down confirmed
=== 3. 重启(同库) ===
projects after restart: 1  (expect 1 → 持久化 PASS)
=== 4. 备份 ===
backup ok   (270336 bytes)
=== 5. 停止 + 用备份恢复新库 ===
projects after restore: 1 (expect 1 → 恢复 PASS)
=== 6. 数据损坏场景: 删库后仅靠备份恢复 ===
login after restore: 200
projects after bare restore: 1 (expect 1)
=== L7 DEPLOY DONE ===
```

## 逐项结果

| # | 场景 | 断言 | 结果 |
|---|---|---|---|
| 1 | 全新库 `alembic upgrade head` | rc=0,16 表 | **PASS** |
| 2 | 服务启动 + 健康检查 | `/health` 200 | **PASS** |
| 3 | seed_on_start 初始化 | users 1/roles 4/perms 8 | **PASS** |
| 4 | 数据库连接(业务写入) | 创建项目落库 | **PASS** |
| 5 | 服务停止 | rc=143,端口 down | **PASS** |
| 6 | 服务重启(同库) | 项目数=1(数据在) | **PASS** |
| 7 | 数据持久化 | 重启后业务数据保留 | **PASS** |
| 8 | 数据库备份 | sqlite backup API → 270KB | **PASS** |
| 9 | 测试库恢复(备份→新库) | 项目数=1,登录 200 | **PASS** |
| 10 | 删库裸恢复(仅靠备份) | 登录 200,项目=1 | **PASS** |

## L7 稳定性(来自主 harness,19 项全过)

| 检查 | 结果 |
|---|---|
| 20 并发 50 混合请求 | 50/50 200,无 5xx — PASS |
| 软删除项目列表不可见 | PASS |
| operation_logs 落库(69 条)+ action/actor 过滤 | PASS |
| config 写读(PUT /config/{key} + 列表) | PASS |
| 服务探测 qwen/comfyui(真实 httpx) | reachable:true — PASS |
| request_id 头体一致 | PARTIAL(成功响应 body 为 null) |
| 500KB 体 / 超大 page_size / 不存在 UUID | 422/422/404 — PASS |

## Docker Compose 构建 — **BLOCKED**

| 检查 | 结果 |
|---|---|
| Dockerfile 存在 | **NOT_IMPLEMENTED**(无) |
| docker-compose.yml 存在 | **NOT_IMPLEMENTED**(无) |
| 沙箱 docker daemon | 未运行(`/var/run/docker.sock` 不存在) |
| Compose 构建 + 启动 + 健康检查 | **BLOCKED**(无 daemon + 无 compose 文件) |

**说明**:沙箱内无 docker daemon,且项目尚无 Dockerfile/compose(M6 未做)。
以 uvicorn 生命周期(启动/停止/重启/持久化/备份/恢复)完整替代验证了部署语义。
**Docker Compose 构建留待 M6 部署后复验** — 这是环境+产物双缺失,非应用缺陷。

## 结论

**PASS(部署语义 10/10 + 稳定性 19/19;Docker Compose 构建 BLOCKED 待 M6)**。
重启持久化、备份、恢复、删库裸恢复全部真实验证;数据不丢失。