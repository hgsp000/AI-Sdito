# PHASE 0 补充 — 宿主机审计结果 (2026-12-15, 最终版)

用户在宿主机 `persistent-maxwell` 执行了补充命令，以下为解读 + 沙箱内复核结果。
主报告见 `PHASE0_ENVIRONMENT_AUDIT.md`。

---

## A. 宿主机事实

### A.1 Docker 容器清单（宿主机）

| 容器 | 镜像 | 状态 | 端口 |
|------|------|------|------|
| agent-server-conversation-a4657b31-… | ghcr.io/openhands/agent-server:latest-python | Up | 127.0.0.1:32769→8000 |
| agent-server-conversation-80d7bfb9-… | ghcr.io/openhands/agent-server:latest-python | Up | 127.0.0.1:32768→8000 |
| open-webui | ghcr.io/open-webui/open-webui:main | Up (healthy) | 宿主 8080 |

- **Docker 网络**：仅默认 bridge / host / none —— **无自定义网络、无 compose 项目**（`docker compose ls` 为空）。全部容器在默认 bridge (172.17.0.0/16)。
- 两个 agent-server 容器 = 两个活跃会话沙箱（其一是本会话 172.17.0.3）。
- **ComfyUI 与 llama-server 都不在 Docker 里** → 宿主机 bare-metal 部署（这也解释了 docker ps 里没有它们）。

### A.2 GPU（nvidia-smi 闭环）

| 项 | 值 | 标记 |
|----|----|------|
| 驱动 | **NVIDIA 570.195.03**，CUDA 12.8 | PASS |
| GPU | NVIDIA L40 48GB (49140MiB)，56°C，P0，86W/300W，Persistence-M On | PASS |
| GPU 占用 | **llama-server 占 40,566MiB (40.5G)** + ComfyUI 424MiB ≈ 41G/49G | 记录 |
| ComfyUI 进程 | pid 1274：`/home/ubuntu/ComfyUI/venv/bin/python` | PASS |
| llama-server 进程 | pid 1782：`…/p/build-cuda/bin/llama-server` | PASS |

> ⚠️ **VRAM 预算注意**：Qwen Q8_0 (56B) 已占 40.5G，L40 只剩 ~8G 给 ComfyUI。
> SDXL 出图可行但余量小；若 Phase 1 需要 GPU 同时跑 LLM+ComfyUI 大模型/视频，
> 需考虑 Qwen 降量化（Q6/Q5）或错峰使用。**llama-server 与 ComfyUI 将共享同一块 L40。**

### A.3 磁盘挂载（宿主机定论）

| 设备 | 挂载点 | 容量 | 已用 | 判定 |
|------|--------|------|------|------|
| vda1 | `/`（系统+OpenHands 数据） | 96G | **94G / 98%** | ⚠️ 持久但告急 |
| vdb | **`/ephemeral`** | 713G | 28K / 1% | **临时盘**（符合既定约定） |
| vdc | **`/mnt/ai_models`** | 295G | 235G / 80%（剩 60G） | 模型盘（持久） |
| vdd1 | **`/mnt/ai_production`** | 295G | 13G / 5%（剩 279G） | ★ 生产/项目盘（持久） |

### A.4 vda1 94G 占用定位（已闭环）

```
/home/ubuntu          75G   ← 绝对大头
├── ComfyUI           59G
│   ├── models        44G   ← ComfyUI 模型在系统盘！
│   ├── venv          13G
│   └── custom_nodes  1.9G
├── .cache            9.8G (huggingface 8.8G + uv.backup 0.8G)
└── .openhands        5.5G (runtime-data 5.4G)
其余：/usr/local 9.2G、/opt/nvidia 2.1G、/var 0.7G…
/home/drama           32K (空壳，仅 .ssh)
```

**结论**：98% 满的根因是 **ComfyUI 整套（59G）装在系统盘 vda1 上**，而专门的模型盘 /mnt/ai_models 有 235G 数据、还剩 60G。
存在 Ollama 残留（/usr/share/ollama、/usr/lib/ollama），当前未运行。

> 这同时回答了主报告 §6 的 UNKNOWN：**ComfyUI 宿主机部署路径 = `/home/ubuntu/ComfyUI`**
> （venv/bin/python 路径 + deploy_environment=local-git 吻合）。

### A.5 Qwen（llama-server）— 沙箱内已复核 ✅

`ss`：`llama-server (pid 1782)` 监听 **172.17.0.1:8082**（bridge 网关，容器天然可达）。

沙箱内实测（172.17.0.3 → 172.17.0.1:8082）：

| 检查 | 结果 | 标记 |
|------|------|------|
| `/v1/models` | 200 | **PASS** |
| `/v1/chat/completions` | 200，真实补全（finish_reason=length 因 max_tokens=16），**~98 tok/s 生成 / 128 tok/s prompt** | **PASS** |
| OpenAI Chat Completions 兼容 | 标准 `chat.completion` 对象 + usage/timings | **PASS** |
| 模型 ID | `./Qwen4-35B-A3B-Uncensored-Q8_0/Qwen4-35B-A3B-Uncensored-Q8_0-00001-of-00002.gguf`（无 alias） | PASS |
| 元数据 | GGUF Q8_0，56.4B 参数 MoE (A3B)，n_ctx=**131072**（训练 1M），多模态 **text+image+video 输入**，权重 ~60GB，4 slots | PASS |
| build | b12974-72a780e6a，model_path 为相对路径 `./Qwen4-…`（服务以 cwd 相对路径启动） | PASS |

> 模型权重在 /mnt/ai_models（60G 与该盘 235G 已用吻合）。llama-server 二进制路径含
> `build-cuda`，具体安装目录建议宿主确认：`readlink /proc/1782/cwd`。

### A.6 网关复核

- `172.17.0.1:8000/api/automation/docs`、`/api/automation/openapi.json` 均 200 → Ingress 正常。
- 容器 IP 172.17.0.3，网关 172.17.0.1（= host.docker.internal）。

---

## B. 最终状态表（相对主报告）

| # | 项目 | 主报告 | 最终 |
|---|------|--------|------|
| 4 | NVIDIA 驱动 | UNKNOWN | **PASS**：570.195.03 / CUDA 12.8 |
| 10 | Qwen 端口/模型 ID | UNKNOWN | **PASS**：172.17.0.1:8082，Qwen4-35B-A3B Q8_0 |
| 11 | Chat Completions 兼容 | UNKNOWN | **PASS**（实测真实补全） |
| 2/6 | 容器清单/网络 | UNKNOWN | **PASS**：3 容器、默认 bridge、无 compose |
| 7 | vdb/vdc/vdd 用途 | UNKNOWN | **PASS**：/ephemeral、/mnt/ai_models、/mnt/ai_production |
| — | ComfyUI 宿主部署路径 | UNKNOWN | **PASS**：/home/ubuntu/ComfyUI（venv+models 在系统盘） |
| — | vda1 94G 构成 | 部分 | **PASS**：ComfyUI 59G + cache 9.8G + openhands 5.5G |
| 9 | 项目目录挂载进沙箱 | FAIL | **FAIL 维持**（Phase 1 处理） |
| 13 | comfy-cli 缺失 | FAIL | **FAIL 维持**（Phase 1 处理） |
| — | vda1 98% | FAIL | **FAIL 维持**（根因已定位，方案见 C-2） |
| — | llama-server 安装目录 | — | UNKNOWN（`readlink /proc/1782/cwd`，低优先级） |
| — | agent 容器完整挂载清单 | — | 未贴出（`docker inspect … --format '{{json .Mounts}}'`，**Phase 1 加挂载前需要**） |

---

## C. 需要你执行的操作（最终版）

### Phase 1 前置（必做）

1. **给沙箱容器加挂载**（/mnt/ai_production 读写 + /mnt/ai_models 只读）。
   改法取决于 agent-server 容器当前挂载方式，先贴：
   ```bash
   docker inspect agent-server-conversation-a4657b31-136d-4f06-b47e-a9dd89501d59 \
     --format '{{json .Mounts}}' | python3 -m json.tool
   ```

2. **vda1 治理**（98% → 目标 ≤70%，释放 ~25G+）—— 根因是 ComfyUI 59G 在系统盘。
   可选方案（按侵入性排序）：
   - **a. 迁移 ComfyUI models → /mnt/ai_models**（释放 44G；rsync 后 symlink 或改 extra_model_paths.yaml）
   - **b. 清 .cache**：huggingface 缓存 8.8G 多为可再下载的模型；uv.backup 0.8G 可删
   - **c. OpenHands runtime-data 5.4G**：清旧会话 runtime
   - 推荐 a+b：释放 ~50G+，vda1 降到 ~50%
   - ⚠️ 联动注意：模型盘现剩 60G，迁入 44G 后仅剩 ~16G → 见 D 节磁盘联动提醒

3. **修复 comfy-cli**：沙箱内 `pip install "comfy-cli>=1.14.0"`，并保证 COMFY_BIN 或 PATH 命中
   （宿主侧装进镜像/持久层更稳）。

### 顺手闭环（低优先级）

4. `readlink /proc/1782/cwd`（llama-server 安装目录）
5. `docker inspect open-webui --format '{{json .Mounts}}'`（WebUI 数据落位）

---

## D. 项目根目录建议（定稿）

**落点：`/mnt/ai_production`（vdd1，279G 可用，AI_PRODUCTION 标签）**

```
/mnt/ai_production/
├── drama-studio/              # ★ 源码工作区（git 初始化/clone）
│   ├── backend/
│   ├── frontend/
│   └── docker-compose.yml
├── data/
│   ├── postgres/              # DB 持久化（bind mount）
│   └── redis/
├── production/                # AI 生产资产
│   ├── images/  ├── videos/  ├── audio/  └── scripts/
├── logs/                      # 应用 + ComfyUI 日志
│   ├── app/  └── comfyui/
├── backups/                   # DB dump + 配置 + 资产增量
│   ├── db/  └── assets/
└── openhands-data/            # （可选）OpenHands 数据迁出落点

/mnt/ai_models/                # 模型盘（剩 60G）
└── Qwen4-35B-A3B-Uncensored-Q8_0/   # 已确认在用

/ephemeral/ (vdb 713G)         # 仅临时：构建缓存、下载中转、临时渲染
                               # ✗ 项目数据  ✗ OpenHands 数据
```

⚠️ **磁盘联动提醒**：若执行 C-2a 把 ComfyUI models(44G) 迁入 /mnt/ai_models，模型盘剩量将从
60G 降到 ~16G，后续加新 checkpoint 会很紧。两个更优选项：
- **选项 1**：ComfyUI models 不迁 ai_models，而是迁 **/mnt/ai_production/comfyui-models**（279G 可用），
  用 ComfyUI `extra_model_paths.yaml` 指向 —— 系统盘释放 44G，模型盘压力为零。★ 推荐
- **选项 2**：迁 ai_models，但同时清理/整理该盘 235G 存量（可能有重复 checkpoint）

---

## E. 遗留 UNKNOWN（仅剩 2 项，均低优先级）

| 项 | 闭环方法 |
|----|----------|
| llama-server 安装目录 | `readlink /proc/1782/cwd` |
| agent 容器完整挂载清单 | `docker inspect <容器> --format '{{json .Mounts}}'`（**Phase 1 加挂载前必须**） |