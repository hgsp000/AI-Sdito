# AI Short Drama Studio — Phase 1 第一步:环境检查报告

- 检查时间: 2026-12-15 (UTC)
- 执行平台: OpenHands agent 沙箱容器 (Debian 13, 容器 IP 172.17.0.3, 宿主网关 172.17.0.1)
- 前置依据: `PHASE0_ENVIRONMENT_AUDIT.md`、`PHASE0_HOST_SUPPLEMENT.md` + 本轮实测
- 决策记录: **D1 = 沙箱内 SQLite 单测 + Docker Compose 交付、宿主 PG 验收**;**R1 = venv 放 /workspace(持久优先)**

## 1. 工作区与代码现状

| 项 | 实测 | 标记 |
|----|------|------|
| 工作目录 | `/workspace` | PASS |
| 已有项目代码 | 无(仅 .git + 2 份 Phase 0 报告) | PASS |
| 前后端目录结构 | 无 → 本阶段新建 backend(前端不在本阶段范围) | PASS |
| Git 仓库 | 空仓库,master,0 commits,无 remote;仓库级 user 已配置 | PASS |
| 已有数据 | 无 | PASS |

## 2. Docker / 数据库现状

| 项 | 实测 | 标记 |
|----|------|------|
| 宿主容器 | 2× agent-server 沙箱 + open-webui(Phase 0 确认) | PASS |
| PostgreSQL 容器 | 不存在 | PASS |
| 宿主 172.17.0.1:5432 | closed → 无现有 PG,无撞库风险 | PASS |
| 容器内 127.0.0.1:5432 | free | PASS |
| 沙箱内 docker.sock | 无 → 沙箱不能起容器(Compose 由宿主验收,D1 既定) | PASS |

## 3. 端口规划

| 端口 | 占用 | 用途决定 |
|------|------|----------|
| 容器 8000 | agent-server | 避开 |
| 容器 8001 | code-server | 避开 |
| 宿主 8000/3001/8080/8082/8188 | Ingress/前端/WebUI/Qwen/ComfyUI | 避开 |
| **8090** | free(容器内实测) | **后端 API 端口**(dev + Compose 发布) |
| 5432 | free | PG(Compose 内,可只发布到 compose 网络) |

## 4. 工具链

| 工具 | 版本 | 验证 |
|------|------|------|
| Python | 3.13.15 | PASS |
| pip / venv | 26.2.2 / OK | 实测创建 venv+装包 PASS |
| uv | 0.13.7 | 实测装包导入 PASS |
| gcc / make | 存在 | 编译保底 PASS |
| Node | v24.22.3 | (前端阶段用) |
| PyPI 连通 | fastapi/argon2-cffi/psycopg wheel 实测下载成功 | PASS |
| Git 身份 | 仓库级 openhands <openhands@all-hands.dev> | PASS |

## 5. 可写目录

| 路径 | 状态 | 用途 |
|------|------|------|
| /workspace | WRITABLE(vda1, 剩 2.6G ⚠️) | **源码 + venv(R1)** |
| /tmp, /var/tmp | WRITABLE(overlay 279G) | pytest 缓存、临时产物 |
| /opt, /srv, /mnt, /home/ubuntu | 只读 | 不可用 |
| $HOME=/var/openhands/.openhands | WRITABLE | pip/uv 缓存 |

R1 影响: venv ~500M-1G 落 /workspace,剩余空间从 2.6G → ~1.6G,够用但开发期监控 `df -h /workspace`。

## 6. 外部 AI 服务(任务书第二节实测)

| 服务 | 任务书声明 | 实测 | 标记 |
|------|-----------|------|------|
| Qwen API | 127.0.0.1:8081 | 8081 不可达;**实际 172.17.0.1:8082**(沙箱 Chat Completions 200,~98 tok/s) | PASS(端口修正) |
| Qwen ctx | 131072 | /v1/models 确认 n_ctx=131072 | PASS |
| 模型 ID | — | `./Qwen4-35B-A3B-Uncensored-Q8_0/...-00001-of-00002.gguf`(无 alias) | 记录 |
| ComfyUI | 宿主部署 | 172.17.0.1:8188 → 200, v0.47.0, 1515 节点, /home/ubuntu/ComfyUI | PASS |
| localhost 假设 | 不得假设 | 全程使用 172.17.0.1/host.docker.internal 实测 | PASS |

## 7. 硬件(Phase 0 数据)

AMD EPYC 7763 (28c) / 56GiB RAM / NVIDIA L40 48GB (驱动 570.195.03, CUDA 12.8; llama-server 占 40.5G VRAM)。

## 8. 冲突扫描结论

- 无既有代码冲突、无 PG 冲突、无端口冲突(8090 free)。
- 禁止事项: 本阶段全部操作在自主权限内;不触碰 ComfyUI/Qwen/OpenHands/SSH/防火墙;PG 经 Compose 交付宿主验收。
- **无重大架构冲突 → 进入第二步架构设计。**

## 9. 遗留风险

| 风险 | 缓解 |
|------|------|
| vda1 剩 2.6G | venv 持久化 + /tmp 放缓存 + 开发期 df 监控;宿主清理方案已在 Phase 0 报告 |
| 沙箱无 docker.sock | D1: SQLite 单测覆盖业务逻辑;PG 方言差异经 Compose 验收(可选宿主 PG 直测) |
| 容器重建丢 /tmp | 代码与 venv 均在 /workspace(vda1 持久卷) |