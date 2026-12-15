# Phase 3 交接书 — 新会话启动指南

> 生成:2026-12-15 · 供 Phase 3 新会话(新 OpenHands 对话)直接使用。
> Phase 0/1/2 已全部闭环:环境审计 ✅、M1–M6 ✅、验收判定 **A**、
> 代码已推送 GitHub `hgsp000/AI-Sdito` 分支 `feat/phase2-acceptance-f4-f11`。

---

## 0. 现状快照(Phase 2 结束时)

| 项 | 状态 |
|----|------|
| 代码 | `/workspace/backend`(FastAPI + SQLAlchemy 2.x sync + JWT + Argon2id,16 表,alembic `7f00455c991a`) |
| 测试 | pytest 40 全绿;acceptance part1 26/26;part2 92/93(唯一非 PASS = L9 上传端点,Phase 3 项) |
| 文档 | `AGENTS.md`(仓库记忆,10+ 章节)+ `docs/`(6 份设计文档)+ `docs/acceptance/`(17 份) |
| Git | 本地 `feat/phase2-acceptance-f4-f11` = `7334114`(5 commits);远端 `hgsp000/AI-Sdito` 同名分支已同步;远端 `main` = `930f6e5` Initial commit(**与本地无共同祖先**) |
| 推送方式 | sandbox 无 ssh 二进制 → **pygit2 + deploy key**(详见 AGENTS.md「SSH 推送方式」) |
| 宿主机服务 | Qwen llama-server `172.17.0.1:8082`(OPEN✅)、ComfyUI `172.17.0.1:8188`(OPEN✅)、Ingress `host.docker.internal:8000`(OPEN✅)—— 均已实测 |
| 部署 | `backend/Dockerfile` + `docker-compose.yml` + `.env.example` 已写好,**从未真正构建过**(沙箱无 docker daemon) |

## 1. Phase 3 范围(按优先级)

### P3-1 文件上传端点(F11 / L9)— 代码任务
- `UploadFile` 端点:扩展名白名单 + MIME 校验 + 大小上限 + 存储路径限制。
- 存储落点:`/mnt/ai_production/production/{images,videos,audio,scripts}/`(见 §3 迁移)。
- 完成后 part2 的 L9 应从 16/17 → 17/17,判定 A 保持。

### P3-2 宿主机 Docker 构建部署 — 运维任务(需你在宿主机执行)
- 解除 L7 BLOCKED:`cd backend && cp .env.example .env`(填 SECRET_KEY / SEED_ADMIN_PASSWORD / DATABASE_URL)→ `docker compose up -d --build`。
- 端口约定:API 8090;PG 5432(compose 网络)/ 5433(宿主映射)。
- 可选:反代(Nginx/Caddy)。

### P3-3 工作区迁移 `/mnt/ai_production/drama-studio` — 运维任务
- git 平移(Phase 0 报告 D 节已定稿目录结构,见 §3)。
- **前置**:宿主机 `docker inspect <agent-server 容器> --format '{{json .Mounts}}'` 拿到挂载清单,给沙箱容器加 `/mnt/ai_production` 读写挂载(改 Compose/启动参数后重启容器)。
- 迁移后沙箱 `/workspace` 与宿主 `/mnt/ai_production/drama-studio` 指向同一 git 仓库。

### P3-4 小瑕疵清理(顺手)
- `project_service.py:37` SAWarning(`Subquery` 应显式 `select()`)。
- `app/repositories/` 空占位 → 填充或删除。
- ComfyUI/Qwen 探测端点对真实服务(8188/8082)做端到端验证。
- 宿主机 vda1 98% 治理(ComfyUI models 44G 迁 `/mnt/ai_production/comfyui-models` + `extra_model_paths.yaml`,Phase 0 报告 C-2 选项 1)。

### P3-5 Git 收尾
- 远端 `main`(930f6e5)与本地历史无共同祖先 → 决定策略:开 PR 时网页端合 unrelated histories,或 `git rebase --onto` 把 5 个提交平移到 main 上,或删远端 main 重推。
- 合并后删 deploy key 或保留(建议保留,后续会话继续用)。

## 2. 新会话启动步骤

1. **新建 OpenHands 对话**(同宿主机,同 agent-server 镜像)。
2. 第一句话建议这样开场(直接复制):
   > 读取 `/workspace/AGENTS.md` 和 `/workspace/docs/acceptance/PHASE3_HANDOFF.md`,
   > 这是 AI Short Drama Studio 项目 Phase 3 交接。Phase 2 验收判定 A,代码已推送
   > `hgsp000/AI-Sdito` 分支 `feat/phase2-acceptance-f4-f11`。按交接书 §1 优先级执行
   > Phase 3,先做 P3-1 文件上传端点。
3. 新会话 agent 读 AGENTS.md 即获得:命令、测试架构、设计决策、坑位、Git 推送方法。
4. **若已做 P3-3 迁移**:新会话工作区直接是 `/mnt/ai_production/drama-studio`(或宿主 clone 后 bind mount),
   AGENTS.md 随仓库一起走,无需额外操作。

## 3. 目录规划(Phase 0 报告 D 节定稿)

```
/mnt/ai_production/                 # vdd1,295G,剩 279G ★ 项目盘
├── drama-studio/                   # ★ 源码工作区(P3-3 迁入)
├── data/{postgres,redis}/          # DB 持久化(bind mount)
├── production/{images,videos,audio,scripts}/   # AI 生产资产(P3-1 上传落点)
├── logs/{app,comfyui}/             # 日志
├── backups/{db,assets}/            # 备份
└── comfyui-models/                 # (可选)ComfyUI 44G 模型迁入,释放 vda1

/mnt/ai_models/                     # vdc,295G,剩 60G — Qwen 权重
/ephemeral/                         # vdb,713G — 仅临时,✗ 项目数据 ✗ OpenHands 数据
```

## 4. 关键事实速查(新会话易踩)

- **测试命令**:`cd backend && python -m pytest tests/ -q`(40 用例);
  验收:`python acceptance_harness.py all`、`python acceptance_part2.py`(需 uvicorn 起在临时端口)。
- **venv**:`/workspace/.venv`(python3.13);系统 pip 装到 `/var/openhands/.openhands/.local`。
- **沙箱无 ssh/docker daemon**;pygit2 推送(AGENTS.md 有完整代码模式 + 5 条坑位)。
- **deploy key 私钥**:`/var/openhands/.openhands/.ssh/id_ed25519_drama`(持久卷)。
- **Qwen**:`http://172.17.0.1:8082/v1/chat/completions`,OpenAI 兼容,n_ctx=131072,模型 ID 是长 GGUF 路径无 alias。
- **VRAM**:Qwen 占 40.5G,L40 剩 ~8G 给 ComfyUI — 大模型/视频生成需错峰或降量化。
- **request_id / 统一响应**:所有成功响应经 `ok()` 包装;`X-Request-ID` header 与 body 一致。
- **生产校验**:`ENVIRONMENT=production` + 默认 SECRET_KEY → 拒绝启动(F3)。

## 5. 需用户(你)在宿主机执行的操作汇总

| # | 操作 | 何时 |
|---|------|------|
| 1 | `docker inspect <agent-server 容器> --format '{{json .Mounts}}'` 贴给 agent | P3-3 之前 |
| 2 | 沙箱容器加挂载:`/mnt/ai_production`(rw)、`/mnt/ai_models`(ro) | P3-3 之前 |
| 3 | `cd backend && cp .env.example .env` 填密钥 → `docker compose up -d --build` | P3-2 |
| 4 | (可选)vda1 治理:ComfyUI models → `/mnt/ai_production/comfyui-models` | P3-4 |
| 5 | (可选)`readlink /proc/1782/cwd`(llama-server 目录,低优先级) | 顺手 |

## 6. 验收闭环标准(Phase 3 完成定义)

- L9 上传端点 17/17(白名单 + MIME + 大小 + 路径限制全过)。
- pytest 全绿 + part1 26/26 + part2 93/93。
- `docker compose up -d --build` 在宿主机跑通,`/health` 200,L7 BLOCKED 解除。
- 工作区位于 `/mnt/ai_production/drama-studio`,沙箱可读写。
- 代码推送远端;AGENTS.md 刷新 Phase 3 状态。