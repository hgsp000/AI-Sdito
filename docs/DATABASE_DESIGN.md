# DATABASE_DESIGN.md — 数据库设计

PostgreSQL 16 / SQLAlchemy 2.x / Alembic。主键统一 `UUID`(默认 `uuid4`,应用层生成便于跨库)。
公共 Mixin: `id`, `created_at`, `updated_at`, `deleted_at NULL`(软删除)。

## 1. ER 总览

```
users ──< user_roles >── roles ──< role_permissions >── permissions
  │                                                        │
  ├──────────────< projects (created_by → users.id)        │ (全局权限 gate)
  │                     │
  │        ┌────────────┼─────────────┬────────────┬─────────────┐
  │        ▼            ▼             ▼            ▼             ▼
  │   project_members episodes       characters   scenes       assets
  │   (user_id+pid    │  (script_id → scripts)   (project_id FK, 可空 episode/character/scene FK)
  │    UNIQUE)        ▼
  │                scripts
  └──< refresh_tokens (jti/token_hash)
users/projects ──< operation_logs (actor, entity, action, detail JSONB)
```

## 2. 表定义

### 2.1 users
| 列 | 类型 | 约束/索引 |
|----|------|-----------|
| id | UUID PK | |
| username | VARCHAR(64) | UNIQUE, INDEX |
| email | VARCHAR(255) | UNIQUE, INDEX |
| hashed_password | VARCHAR(255) | NOT NULL (Argon2id) |
| full_name | VARCHAR(128) | NULL |
| is_active | BOOLEAN | DEFAULT true, INDEX |
| is_superuser | BOOLEAN | DEFAULT false |
| failed_login_count | INTEGER | DEFAULT 0 |
| locked_until | TIMESTAMPTZ | NULL |
| last_login_at | TIMESTAMPTZ | NULL |
| created_at / updated_at / deleted_at | TIMESTAMPTZ | |

### 2.2 roles
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| name | VARCHAR(64) | UNIQUE (admin/editor/viewer/...) |
| description | VARCHAR(255) | |
| is_system | BOOLEAN | DEFAULT false (系统角色不可删) |
| + mixin | | |

### 2.3 permissions
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| code | VARCHAR(128) | UNIQUE (`user:manage`, `project:create`, `project:read`, `system:read`, ...) |
| description | VARCHAR(255) | |
| + mixin | | |

### 2.4 user_roles (关联)
| user_id | UUID FK→users, ON DELETE CASCADE | PK 复合 (user_id, role_id) |
| role_id | UUID FK→roles, ON DELETE CASCADE | |

### 2.5 role_permissions (关联)
| role_id | UUID FK→roles CASCADE | PK 复合 (role_id, permission_id) |
| permission_id | UUID FK→permissions CASCADE | |

### 2.6 projects
| 列 | 类型 | 约束/索引 |
|----|------|-----------|
| id | UUID PK | |
| name | VARCHAR(128) | NOT NULL, INDEX; (project 内唯一按 created_by 弱约束→应用层) |
| description | TEXT | |
| cover_path | VARCHAR(512) | NULL (素材路径,不存二进制) |
| project_type | VARCHAR(32) | DEFAULT 'vertical_drama' (vertical/horizontal/...) |
| status | VARCHAR(32) | DEFAULT 'active'; active/archived/completed; INDEX |
| created_by | UUID FK→users | INDEX |
| metadata | JSONB | DEFAULT {} (扩展位) |
| archived_at | TIMESTAMPTZ | NULL |
| + mixin | | |

### 2.7 project_members
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| project_id | UUID FK→projects CASCADE | INDEX, 复合 UNIQUE (project_id, user_id) |
| user_id | UUID FK→users CASCADE | INDEX |
| role | VARCHAR(32) | DEFAULT 'member'; owner/admin/member/viewer |
| + mixin | | |

### 2.8 episodes
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| project_id | UUID FK→projects CASCADE | INDEX |
| episode_number | INTEGER | NOT NULL; UNIQUE (project_id, episode_number) |
| title | VARCHAR(255) | |
| synopsis | TEXT | |
| status | VARCHAR(32) | DEFAULT 'draft'; draft/writing/producing/review/done |
| duration_seconds | INTEGER | NULL |
| metadata | JSONB | {} |
| + mixin | | |

### 2.9 scripts
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| episode_id | UUID FK→episodes CASCADE | UNIQUE (一集一剧本, 版本经 revision 扩展) |
| project_id | UUID FK→projects CASCADE | INDEX (冗余便于项目级查询) |
| title | VARCHAR(255) | |
| content | TEXT | NULL (剧本文本) |
| format | VARCHAR(32) | DEFAULT 'text'; text/fountain/pdf |
| version | INTEGER | DEFAULT 1 |
| word_count | INTEGER | DEFAULT 0 |
| generated_by | VARCHAR(64) | NULL; 'manual'/'qwen:<model>' (AI 预留) |
| metadata | JSONB | {} |
| + mixin | | |

### 2.10 characters (人物角色)
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| project_id | UUID FK→projects CASCADE | INDEX |
| name | VARCHAR(128) | NOT NULL |
| role_type | VARCHAR(32) | DEFAULT 'supporting'; lead/supporting/extra |
| gender | VARCHAR(16) | NULL |
| description | TEXT | |
| appearance | JSONB | {} (外貌/服装/参考图 prompt, AI 预留) |
| reference_asset_id | UUID FK→assets | NULL SET NULL (定妆照) |
| + mixin | | |

### 2.11 scenes (场景)
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| project_id | UUID FK→projects CASCADE | INDEX |
| name | VARCHAR(128) | NOT NULL |
| location_type | VARCHAR(32) | NULL; interior/exterior/virtual |
| description | TEXT | |
| appearance | JSONB | {} |
| reference_asset_id | UUID FK→assets | NULL SET NULL |
| + mixin | | |

### 2.12 assets (素材元数据 — 只存路径/元数据,不存大文件)
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| project_id | UUID FK→projects CASCADE | INDEX |
| episode_id | UUID FK→episodes | NULL, INDEX |
| character_id | UUID FK→characters | NULL, INDEX |
| scene_id | UUID FK→scenes | NULL, INDEX |
| name | VARCHAR(255) | |
| asset_type | VARCHAR(32) | image/video/audio/text/model/workflow |
| mime_type | VARCHAR(128) | NULL |
| file_path | VARCHAR(1024) | NULL (相对 /mnt/ai_production 路径) |
| file_size | BIGINT | NULL |
| thumbnail_path | VARCHAR(1024) | NULL |
| source_type | VARCHAR(32) | DEFAULT 'upload'; upload/comfy/qwen/manual |
| workflow_id | VARCHAR(128) | NULL (ComfyUI 预留) |
| workflow_node_id | VARCHAR(128) | NULL |
| generation_params | JSONB | {} (seed/steps/prompt 等) |
| external_ref | VARCHAR(255) | NULL (外部任务/文件引用) |
| tags | JSONB | [] |
| + mixin | | |

> FK 环注意: characters/scenes.reference_asset_id → assets,而 assets → characters/scenes 可空。
> 建表顺序: assets 先于 reference FK 用 `use_alter`/双阶段 Alembic;或 reference_asset_id 用
> `ForeignKey("assets.id", use_alter=True)`。

### 2.13 operation_logs
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK (或 BIGINT 自增, 高频写) | |
| actor_user_id | UUID FK→users | NULL SET NULL, INDEX |
| project_id | UUID FK→projects | NULL, INDEX |
| entity_type | VARCHAR(64) | INDEX (project/episode/user/...) |
| entity_id | UUID | NULL |
| action | VARCHAR(32) | create/update/delete/archive/restore/login/... INDEX |
| detail | JSONB | {} (before/after 摘要) |
| request_id | VARCHAR(36) | NULL INDEX |
| ip_address | VARCHAR(45) | NULL |
| created_at | TIMESTAMPTZ | INDEX (不软删除) |

### 2.14 refresh_tokens (Token 失效机制支撑)
| 列 | 类型 | 约束 |
|----|------|------|
| id | UUID PK | |
| user_id | UUID FK→users CASCADE | INDEX |
| token_hash | VARCHAR(64) | UNIQUE (sha256(jti)) |
| expires_at | TIMESTAMPTZ | INDEX |
| revoked_at | TIMESTAMPTZ | NULL |
| replaced_by | UUID | NULL |
| created_at | TIMESTAMPTZ | |

## 3. 索引策略汇总

- UNIQUE: users.username/email, roles.name, permissions.code, (user_id,role_id), (role_id,permission_id), (project_id,user_id), (project_id,episode_number), scripts.episode_id
- 查询索引: projects.status/created_by, episodes.project_id, characters/scenes.project_id, assets.project_id/episode_id/character_id/scene_id, operation_logs 四列
- 软删除: 列表查询 `deleted_at IS NULL` 为主过滤,不单独建部分索引(数据量小);量级大后加 `WHERE deleted_at IS NULL` 部分索引。

## 4. 约束与机制

- **软删除**: `deleted_at IS NULL` 默认过滤;Repository 基类统一注入;唯一约束含 deleted 列的冲突(如重建同名 username)由应用层处理(409/4001)。
- **时间戳**: created_at server_default now();updated_at onupdate。
- **大文件规则**: assets 只存 file_path/thumbnail_path/元数据;二进制在 /mnt/ai_production/production/ 与 ComfyUI output。
- **级联**: project 删除 → members/episodes/characters/scenes/assets CASCADE(软删除语义下由 service 层控制);user 删除 → memberships CASCADE。

## 5. 迁移与初始化

- Alembic: 初始 revision 建全部 14 表(13 业务 + refresh_tokens);`alembic upgrade head`。
- `app/db/seed.py`: admin 用户 + admin/editor/viewer 角色 + 权限全集 + demo 项目/剧集/角色/场景/素材(仅开发环境,`SEED_DEMO=true` 时)。
- 初始化脚本: compose 内 backend 启动时 `alembic upgrade head && python -m app.db.seed`(可 `SEED_ON_START` 开关)。

## 6. 种子权限目录

| code | 说明 |
|------|------|
| user:manage | 管理员用户管理 |
| role:manage | 角色权限管理 |
| project:create | 创建项目 |
| project:read | 读取任意项目(叠加成员制) |
| project:delete | 删除项目 |
| system:read | 系统管理面板 |
| system:config | 系统配置管理 |

项目内角色(owner/admin/member/viewer)与全局 permission 双层判定,详见 ARCHITECTURE §6。