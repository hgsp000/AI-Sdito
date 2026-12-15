# PHASE 0 — AI Short Drama Studio 环境检查报告

> **修订 (2026-12-15)**：宿主机补充审计已收到。Qwen、容器清单、磁盘挂载全部闭环——
> 详见 `PHASE0_HOST_SUPPLEMENT.md`。关键更新：llama-server 在 172.17.0.1:8082（沙箱实测
> Chat Completions PASS，模型 Qwen4-35B-A3B-Uncensored-Q8_0）；磁盘确认
> vdb=/ephemeral(713G 临时)、vdc=/mnt/ai_models(295G, 80%用)、vdd1=/mnt/ai_production(295G, 生产盘)。
> 主报告保留原始沙箱视角记录，冲突处以补充报告为准。

- **审计日期**：2026-12-15 (UTC)
- **执行方式**：从 OpenHands Agent 沙箱容器内部进行只读检查
- **审计原则**：只读。未创建项目代码、未修改容器/Compose/配置、未重启服务、未删除文件。
  （唯一写操作：`/workspace/.phase0_write_test` 写权限探针，写入后立即删除，用于验证文件写权限。）
- **标记规则**：PASS = 已验证通过；FAIL = 验证失败；UNKNOWN = 沙箱视角无法验证（未写成 PASS）。

---

## 结果总览

| # | 检查域 | 结论 | 标记 |
|---|--------|------|------|
| 1 | Ubuntu 环境 | 宿主机内核为 Ubuntu 24.04 (6.14 HWE)；沙箱容器为 Debian 13 | PASS (带说明) |
| 2 | CPU / 内存 | 28 vCPU (AMD EPYC 7763) / 56 GiB RAM | PASS |
| 3 | GPU | NVIDIA L40 48GB（经 ComfyUI system_stats 确认） | PASS |
| 4 | NVIDIA 驱动 | 沙箱内无 nvidia-smi / /dev/nvidia*，驱动版本未知 | UNKNOWN |
| 5 | Docker 版本 | 客户端 29.10.2，Compose v5.8.1（沙箱内） | PASS (带说明) |
| 6 | Docker daemon / 容器清单 | 沙箱内无 docker.sock，无法列出容器 | UNKNOWN |
| 7 | OpenHands 服务 | agent-server + code-server + comfy-mcp 运行中，网关/前端 200 | PASS |
| 8 | OpenHands 工作目录与读写权限 | /workspace 可读写（uid 1000） | PASS |
| 9 | OpenHands → 项目目录访问 | 无 /mnt/ai_models、/mnt/ai_production、/ephemeral 挂载 | FAIL |
| 10 | Qwen (llama.cpp) | Open WebUI 0.14.0 在 8080 可达；llama.cpp 本体端口/模型 ID 未知 | UNKNOWN (部分验证) |
| 11 | OpenAI Chat Completions 兼容性 | 未找到可达的 llama.cpp /v1 端点（8080 是 WebUI，非 API） | UNKNOWN |
| 12 | ComfyUI | 0.47.0 运行中，1515 节点，网络连通 | PASS |
| 13 | comfy-cli / comfy-mcp | MCP 服务在跑，但 COMFY_BIN 指向不存在的文件 | FAIL |
| 14 | 存储规划 | vda 96G 已用 98%（2.6G 剩余）；vdb 725G、vdc 300G 未挂载 | FAIL (容量告警) |

---

## 1. 当前服务器环境

### 1.1 操作系统

| 项 | 值 | 标记 |
|----|----|------|
| 沙箱容器 OS | Debian GNU/Linux 13 (trixie)，13.8 | PASS |
| 宿主机内核 | Linux 6.14.0-37-generic `#37~24.04.1-Ubuntu SMP` → **Ubuntu 24.04.x (Noble) HWE 内核** | PASS (推断自内核版本字符串) |
| 架构 | x86_64 | PASS |
| 容器主机名 | 5ffbdc25be26，容器 IP 172.17.0.3（bridge 网络 172.17.0.0/16） | PASS |
| 宿主机 Ubuntu 版本号 | 无法从容器内直接确认（无宿主 /etc/os-release 可见） | UNKNOWN |

> 说明：审计是在 **OpenHands 沙箱容器内**执行的，不是在宿主机上。宿主机信息只能间接推断。

### 1.2 CPU

| 项 | 值 |
|----|----|
| 型号 | AMD EPYC 7763 64-Core Processor |
| 可见核数 | 28（2 socket × 14 core，HT 关闭显示为 1 thread/core） |

### 1.3 内存

| 项 | 值 |
|----|----|
| 总量 | 56 GiB（ComfyUI 侧报告 61,179,510,784 B ≈ 57 GiB，同一台宿主） |
| 已用 / 可用 | 6.9 GiB 已用 / 50 GiB 可用 |
| Swap | 0 |

### 1.4 GPU

| 项 | 值 | 标记 |
|----|----|------|
| GPU | **NVIDIA L40**，VRAM 50,878,152,704 B (~47.4 GiB) | PASS（来自 ComfyUI `/system_stats`） |
| ComfyUI 侧 PyTorch | 2.11.0+cu128，Python 3.12.3 | PASS |
| 驱动版本 | 沙箱内无 `nvidia-smi`、无 `/dev/nvidia*` | UNKNOWN |
| 沙箱 GPU 直通 | 无（沙箱不直接用 GPU，经 ComfyUI HTTP API 使用） | 记录 |

### 1.5 Docker / Compose（沙箱容器内视角）

| 项 | 值 | 标记 |
|----|----|------|
| docker CLI | 29.10.2 (Community) | PASS |
| docker compose | v5.8.1 | PASS |
| docker daemon 连通 | `docker.sock` 不存在 → **daemon API 不可达** | FAIL（沙箱视角） |
| 宿主机 Docker 版本 | 未知（需在宿主机执行 `docker version`） | UNKNOWN |
| 宿主机 Compose 版本 | 未知 | UNKNOWN |

### 1.6 磁盘（容器内可见）

| 设备 | 容量 | 用途（容器视角） | 状态 |
|------|------|------------------|------|
| vda1 (96G→99G part) | 96 GiB，**已用 94 GiB (98%)，仅剩 2.6 GiB** | 挂载为 `/workspace`、`/var/openhands/.openhands`、`/var/openhands/conversations/...`、worktrees | ⚠️ **容量告警** |
| vdd1 (300G) | 295 GiB，已用 13G (5%)，剩 279G | 容器 overlay 根 `/`（/etc/hosts、/etc/hostname、/etc/resolv.conf 也在此卷） | PASS |
| vdb (725 GiB) | 未分区/未挂载（容器内不可见挂载点） | 疑似宿主数据盘（模型/生产数据？） | UNKNOWN |
| vdc (300 GiB) | 未分区/未挂载（容器内不可见挂载点） | 疑似宿主数据盘 | UNKNOWN |

### 1.7 沙箱内工具链

| 工具 | 版本 |
|------|------|
| Python | 3.13.15 |
| Node.js | v24.22.3 |
| Git | 2.47.3 |
| Chromium | 已装（browser-use 启用） |
| tmux | 3.5a |

---

## 2. Docker 容器清单

沙箱内没有 `/var/run/docker.sock` 挂载，也没有 docker CLI daemon 连通性，因此 **无法从容器内部枚举宿主机容器**。

从容器内证据可确认/推断的组件：

| 组件 | 证据 | 状态 |
|------|------|------|
| OpenHands agent 沙箱容器 | 本容器（5ffbdc25be26，172.17.0.3，bridge 网络） | 运行中 PASS |
| Agent Server | 容器内 PID 1/7/8：`openhands-agent-server --host 0.0.0.0 --port 8000`（tini 守护） | 运行中 PASS |
| code-server | PID 30/49，代理端口 8001 | 运行中 PASS |
| comfy-mcp | PID 86/132，`uvx comfy-mcp` | 运行中 PASS（但 COMFY_BIN 缺失，见 §8） |
| ComfyUI | 宿主机 8188，aiohttp/Python 3.12 | 运行中 PASS |
| Open WebUI | 宿主机 8080，uvicorn | 运行中 PASS |
| Ingress/前端 | 宿主机 8000（含 /api/automation，200）、3001（200） | 运行中 PASS |

**宿主机容器名称、Compose 项目、Docker 网络定义、容器挂载目录清单** → 需在宿主机执行：

```bash
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
docker network ls
docker inspect <agent容器> --format '{{json .Mounts}}' | python3 -m json.tool
docker compose ls
```

标记：**UNKNOWN**（需在宿主机补充）。

---

## 3. OpenHands 容器挂载情况

### 3.1 容器内可见的挂载点（来自 lsblk / df / proc）

| 容器内路径 | 来源（宿主设备） | 说明 |
|------------|------------------|------|
| `/workspace` | vda1 (96G) | 工作区（仅 .git，空仓库 master 无提交，无 remote） |
| `/var/openhands/.openhands` | vda1 | 持久化目录（OH_PERSISTENCE_DIR / HOME=/var/openhands/.openhands） |
| `/var/openhands/conversations/<conv-id>` | vda1 | 会话事件存储（当前会话 85bc32a3…） |
| `/home/ubuntu/.openhands/runtime-data/<conv>/worktrees` | vda1 | 运行时 worktree 根（OH_CONVERSATION_WORKTREE_ROOT） |
| `/`（overlay） | vdd1 (295G) | 容器根文件系统（临时，容器重建即失） |
| `/etc/hosts`、`/etc/hostname`、`/etc/resolv.conf` | vdd1 绑定 | 标准 Docker 绑定 |

### 3.2 宿主侧路径线索（来自环境变量）

- `OH_CONVERSATION_WORKTREE_ROOT=/home/ubuntu/.openhands/runtime-data/<conv>/worktrees` → 宿主用户为 **ubuntu**，宿主 OpenHands 数据根为 `/home/ubuntu/.openhands/`。
- `/mnt/ai_models`、`/mnt/ai_production`、`/ephemeral` 在容器内 **全部不存在**（`ls: No such file or directory`）。

### 3.3 权限检查

| 项 | 结果 | 标记 |
|----|------|------|
| 容器运行用户 | uid=1000 gid=1000（无用户名映射，groups 仅 1000） | PASS |
| `/workspace` 读权限 | drwx------ 1000:1000，可列目录 | PASS |
| `/workspace` 写权限 | touch 探针成功（写后删） | PASS |
| `/var/openhands/.openhands` 读写 | uid 1000 拥有，可读写 | PASS |
| 未来项目目录（如 /mnt/ai_production/...）访问 | **未挂载进容器** | FAIL（见 §9） |
| root/sudo | 非 root，无 sudo 迹象 | 记录 |

---

## 4. OpenHands 实际工作目录

| 项 | 值 | 标记 |
|----|----|------|
| 工作目录 | `/workspace`（tmux 会话亦以 -c /workspace 启动） | PASS |
| Git 状态 | 空仓库，branch master，0 提交，无 remote | PASS |
| 持久化 | vda1（96G 盘，98% 已用） | PASS |
| 会话数据 | `/var/openhands/conversations/85bc32a3b6e44b2bb6d918f6aeb4bf16/` | PASS |
| 服务端口 | 容器内 agent-server 实际监听 **8000**（0.0.0.0）与 code-server 代理 **8001**；运行说明中的 18000 在容器内 **无监听**（连接拒绝）—— 18000 应为宿主/网关侧映射端口 | 记录（容器内实测 8000/8001 OPEN；18000 CLOSED） |

---

## 5. Qwen 连接情况

### 5.1 已验证

| 检查 | 结果 | 标记 |
|------|------|------|
| Open WebUI（http://host.docker.internal:8080） | HTTP 200，`/health` → `{"status":true}`，版本 **0.14.0** | PASS |
| OpenHands → WebUI 网络连通 | 从沙箱 curl 成功 | PASS |
| WebUI OpenAI 代理 `/v1/chat/completions` | HTTP 401 / "Not authenticated"（存在但需登录） | PASS（证明路由存在） |
| llama.cpp 独立端口探测 | 8080=WebUI；8001=code-server 代理（401）；8002/8003/11434/8081 无响应 | — |

### 5.2 未验证（沙箱视角盲点）

| 项 | 状态 | 标记 |
|----|------|------|
| llama.cpp server 监听地址/端口 | 未在常见端口发现（可能仅绑定宿主 127.0.0.1，或经 WebUI 反代，或端口不同） | UNKNOWN |
| 当前模型 ID | WebUI 的 /api/models 需认证 | UNKNOWN |
| OpenAI Chat Completions 兼容 | 未拿到可直接调用的 llama.cpp /v1 端点 | UNKNOWN |
| OpenHands LLM 配置指向 | agent 的 LLM 由宿主侧 Agent Server 配置注入，沙箱 env 中无 LLM_* 变量 | UNKNOWN |

**需要你在宿主机执行**（一条命令即可闭环）：

```bash
# 找到 llama.cpp 端口与模型
ss -tlnp | grep -iE 'llama|server'
curl -s http://127.0.0.1:<port>/v1/models
curl -s http://127.0.0.1:<port>/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"<id>","messages":[{"role":"user","content":"PONG"}],"max_tokens":8}'
# 并把该端口发布/加入 docker 网络，使 172.17.0.x 容器可达
```

> 注：若 llama.cpp 只绑定宿主 loopback，OpenHands 沙箱容器将无法直连——这是 Phase 1 前必须解决的连通性问题（发布端口 -p 0.0.0.0:port 或挂到同一 docker network / 使用 host 网络）。

---

## 6. ComfyUI 连接情况

| 检查 | 结果 | 标记 |
|------|------|------|
| 服务状态 | `GET /system_stats` → 200，运行中 | PASS |
| API 地址 | `http://host.docker.internal:8188`（= 172.17.0.1:8188，两条路径均 200） | PASS |
| 版本 | ComfyUI **0.47.0**，frontend 1.61.13，templates 0.11.125（要求 0.11.126，略旧） | PASS |
| 启动参数 | `main.py --listen 0.0.0.0 --port 8188`，deploy_environment=local-git | PASS |
| 节点数 | object_info 1515 个节点 | PASS |
| 队列 | queue_running/pending 均空（空闲） | PASS |
| GPU | cuda:0 NVIDIA L40，VRAM 47.4 GiB，当前 free 7.3 GiB | PASS |
| Python/PyTorch | 3.12.3 / 2.11.0+cu128 | PASS |
| 已装 checkpoint（5 个，SDXL 系） | Juggernaut-XL_v9、RealVisXL_V5.0_fp16、juggernautXL_ragnarok_fp8、lustifySDXLNSFWSFW_v20、pornworksRealPornPhoto_v04 | PASS |
| **宿主机部署路径** | system_stats 不含路径；argv 为相对路径 `main.py` | UNKNOWN |
| comfy-mcp | 进程运行中，env：`COMFYUI_URL=http://host.docker.internal:8188`、`COMFY_LOCAL_URL=http://172.17.0.1:8188` | PASS |
| **comfy-cli 二进制** | `COMFY_BIN=/var/openhands/.openhands/.local/bin/comfy` → **文件不存在**，`server_info` 工具报错 "comfy not found on PATH" | **FAIL** |

宿主机确认部署路径（需要你执行）：

```bash
docker ps --filter publish=8188 --format '{{.Names}}'
docker inspect <comfyui容器> --format '{{json .Mounts}}' | python3 -m json.tool
# 或宿主上：
ps aux | grep '[m]ain.py'   # 看 cwd 与 ComfyUI 目录
```

---

## 7. 磁盘和存储规划

### 7.1 规划目录现状

| 目录 | 容器内现状 | 判定 | 标记 |
|------|-----------|------|------|
| `/mnt/ai_models` | **不存在** | 未挂载进沙箱容器（宿主机上可能存在，对应 vdb 725G？） | UNKNOWN |
| `/mnt/ai_production` | **不存在** | 同上 | UNKNOWN |
| `/ephemeral` | **不存在** | 同上（此前已定：不得长期保存项目/OpenHands 数据） | UNKNOWN |
| vdb 725 GiB | 无挂载点可见 | 疑似宿主模型/数据盘 | UNKNOWN |
| vdc 300 GiB | 无挂载点可见 | 疑似宿主数据盘 | UNKNOWN |
| vda1 96 GiB | 承载 /workspace + OpenHands 数据 | **98% 满，仅剩 2.6 GiB** | ⚠️ FAIL |

### 7.2 持久化 vs 临时判定

| 存储 | 判定 | 依据 |
|------|------|------|
| 容器 overlay `/`（vdd1 295G） | **临时** | 容器根文件系统；容器重建即失。279G 可用，适合构建缓存/临时产物 |
| vda1（/workspace、/var/openhands） | **持久（宿主 bind mount）** | lsblk 显示宿主路径挂载；但**容量 98% 告急** |
| vdb / vdc | 疑似宿主持久数据盘 | 容器内看不到挂载，需宿主机 `lsblk -f` / `df -h` 确认 |
| /ephemeral（宿主，若存在） | **临时**（按既定约定） | 不得放项目数据与 OpenHands 数据 |

### 7.3 ⚠️ 关键容量风险

vda1 96G 已用 94G（98%），承载 `/workspace` + OpenHands 持久数据。**Phase 1 一旦开始 clone 仓库、装依赖、存会话事件，2.6G 剩余可能迅速耗尽**。需要在宿主机排查占用（Docker 镜像/构建缓存、旧会话、日志等）并清理或扩容。

---

## 8. 项目根目录建议（不创建，仅建议）

> 前提：需宿主侧确认 vdb(725G)/vdc(300G) 的挂载点与文件系统。以下以 `/mnt/ai_production`（生产/数据盘）与 `/mnt/ai_models`（模型盘）为假设落点，**待宿主确认后定稿**。

建议布局：

```
宿主机:
/mnt/ai_production/
├── drama-studio/                  # ★ 正式项目根（源代码工作区, git clone 于此）
│   ├── backend/
│   ├── frontend/
│   ├── docker-compose.yml
│   └── ...
├── data/
│   ├── postgres/                  # 数据库持久化目录（bind mount 进容器）
│   ├── redis/
│   └── ...
├── production/                    # AI 生产文件（生成的图片/视频/音频/剧本资产）
│   ├── images/
│   ├── videos/
│   ├── audio/
│   └── scripts/
├── logs/                          # 应用与 ComfyUI 日志
│   ├── app/
│   └── comfyui/
├── backups/                       # 备份（DB dump + 配置 + 资产增量）
│   ├── db/
│   └── assets/
└── openhands/                     # OpenHands 数据（若从 vda1 迁出/扩容）
    ├── runtime-data/
    └── conversations/

/mnt/ai_models/                    # 模型盘（vdb? 725G）
├── huggingface/
├── gguf/                          # Qwen GGUF
└── comfyui/ (checkpoints/loras/...)  # 若 ComfyUI models 目录在此

/ephemeral/ (宿主)                  # 仅临时：构建缓存、临时产物、下载中转
                                     # ✗ 不放项目数据  ✗ 不放 OpenHands 数据
```

沙箱容器侧需要补的挂载（Phase 1 前由你在 Compose 中添加）：

| 宿主 | 容器 | 目的 |
|------|------|------|
| /mnt/ai_production/drama-studio | /workspace 或 /mnt/ai_production | OpenHands 直接读写项目源码 |
| /mnt/ai_production/production | 同路径 | Agent 可写生产资产 |
| /mnt/ai_models | 只读挂载 | Agent 查模型清单 |
| /var/run/docker.sock（可选） | 同路径 | Agent 可管理容器（有安全代价，可选） |

各目录职责区分：

| 类别 | 位置 | 持久化要求 |
|------|------|-----------|
| 源代码工作区 | /mnt/ai_production/drama-studio（或 git remote 为准） | 持久 |
| OpenHands 数据 | 现 vda1（98% 告急）→ 建议迁至大卷或扩容 vda1 | 持久 |
| 数据库持久化 | /mnt/ai_production/data/postgres | 持久 |
| AI 生产文件 | /mnt/ai_production/production | 持久 |
| 日志 | /mnt/ai_production/logs | 持久（可轮转） |
| 备份 | /mnt/ai_production/backups（理想上再异地/快照一份） | 持久 |

---

## 9. 缺失的权限和配置

| # | 问题 | 严重度 | 说明 |
|---|------|--------|------|
| 1 | **沙箱无 docker.sock** | 中 | Agent 无法枚举/管理容器（只读审计可接受；Phase 1 若要 agent 管容器需挂载，注意安全权衡） |
| 2 | **/mnt/ai_models、/mnt/ai_production、/ephemeral 未挂载进沙箱** | 高 | OpenHands 无法访问未来项目目录 → 无法直接开发/提交代码到该目录 |
| 3 | **comfy-cli 缺失**：COMFY_BIN=/var/openhands/.openhands/.local/bin/comfy 不存在 | 中 | comfy-mcp 的 server_info/run_workflow 等工具全部不可用（本次审计已实测报错） |
| 4 | **vda1 98% 满（剩 2.6G）** | 高 | 承载 /workspace + OpenHands 数据，Phase 1 随时可能写满 |
| 5 | **llama.cpp 端点/端口对容器不可见或未确认** | 高（若 Phase 1 要用 Qwen） | 沙箱只见 WebUI:8080；llama.cpp 本体端口、模型 ID、OpenAI 兼容性未确认 |
| 6 | ComfyUI templates 0.11.125 < required 0.11.126 | 低 | 提示升级，不阻塞 |
| 7 | 容器非 root、无 sudo | 低 | 常规沙箱设计，记录即可 |
| 8 | ComfyUI 宿主机部署路径未确认 | 低 | 影响备份/挂载规划 |

---

## 10. 正式开发前需要处理的问题（按优先级）

### P0 — 阻塞项

1. **宿主机补充审计**（你在宿主执行，把输出给我）：
   ```bash
   docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
   docker network ls && docker compose ls
   lsblk -f && df -h            # 确认 vdb(725G)/vdc(300G) 挂载点 → /mnt/ai_models? /ephemeral?
   ss -tlnp | grep -iE 'llama'  # llama.cpp 实际端口
   curl -s http://127.0.0.1:<llama端口>/v1/models
   du -xh --max-depth=2 /（或 vda1 挂载根） | sort -h | tail -20   # 找 94G 占用
   ```
2. **挂载项目目录进沙箱容器**：在 agent 沙箱的 Compose 里加 `/mnt/ai_production`（及 `/mnt/ai_models` 只读）绑定挂载；或把 OpenHands workspace 直接放到项目根。
3. **vda1 扩容或清理**：98% → 至少留出 30–50G；优先清 Docker 构建缓存/旧镜像/旧会话数据。
4. **Qwen 连通性**：确认 llama.cpp 端口并发布到 172.17.0.0/16 可达（`-p 0.0.0.0:PORT:PORT` 或同网络），验证 `/v1/chat/completions` 返回真实补全，记录模型 ID。

### P1 — 重要

5. **修复 comfy-cli**：在沙箱镜像/持久层安装 comfy-cli ≥1.14（`pip install "comfy-cli>=1.14.0"` 或恢复 COMFY_BIN 路径），使 Comfy MCP 工具链可用。
6. **OpenHands 数据落位**：确认 /var/openhands 与 worktrees 的宿主路径在哪个盘；若 vda1 无法扩容，规划迁移到大卷。
7. **数据库/生产目录规划落定**：按 §8 建议在宿主创建目录结构（Phase 1 执行，本次不创建）。

### P2 — 建议

8. ComfyUI 模板版本升级（0.11.125 → 0.11.126）。
9. 确认 ComfyUI 宿主部署路径并纳入备份清单。
10. （可选）docker.sock 挂载决策：允许 agent 管容器 vs 安全隔离。
11. 备份策略：backups 目录 + DB dump 定时任务设计。

---

## 附：证据摘录（关键命令原始输出）

- 内核：`6.14.0-37-generic #37~24.04.1-Ubuntu SMP` 
- 容器用户：`uid=1000 gid=1000 groups=1000`
- 工作区写探针：`touch /workspace/.phase0_write_test` → WRITE_OK → 已删除
- ComfyUI：`/system_stats` → comfyui_version 0.47.0, cuda:0 NVIDIA L40 (50,878,152,704 B), argv `--listen 0.0.0.0 --port 8188`
- Open WebUI：`/api/version` → `{"version":"0.14.0"}`；`/health` → `{"status":true}`
- 端口矩阵（宿主 172.17.0.1）：8000=200 (Ingress+automation), 3001=200 (前端), 8080=200 (WebUI), 8188=200 (ComfyUI)
- 容器内监听：8000 (agent-server), 8001 (code-server 代理, 401)
- comfy-mcp env：`COMFYUI_URL=http://host.docker.internal:8188`, `COMFY_BIN=/var/openhands/.openhands/.local/bin/comfy`（不存在）
- lsblk：vda 100G(vda1→/workspace 等), vdb 725G(无挂载), vdc 300G(无挂载), vdd 300G(vdd1→overlay /)
- /workspace git：`master`，0 commits，无 remote