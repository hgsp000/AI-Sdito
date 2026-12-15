# DATABASE_AUDIT_REPORT — L2 数据库验收

> 方法:独立文件库 `alembic upgrade head` + seed + sqlite3 直查 + 约束实测 + 迁移往返。
> 库:`/tmp/acceptance_db/acceptance.db`(结构)/ `qa_acceptance.db`(功能)。

## 1. 数据库连接 — PASS

`_make_engine`:sqlite → `check_same_thread=False`;PG → pool_size/max_overflow。SQLite 文件库直连实测。

## 2. 表结构 — PASS

`alembic upgrade head` rc=0 → **16 表**(15 业务 + alembic_version)。

## 3. 主键/外键 — PASS

- PK:全部 `id` UUID 主键。
- FK 实测:`assets→scenes/projects/episodes/characters`、`characters→assets/projects`、`episodes→projects`、`operation_logs→projects/users`、`project_members→users/projects`、`refresh_tokens→users`。
- ondelete:CASCADE(project 子表)/ SET NULL(软关联)。

## 4. 索引 — PASS

**27 个命名索引**(sqlite_master 实测):users(username/email/is_active)、projects(name/status/created_by)、episodes/characters/assets(project_id)、operation_logs(action/entity_type/request_id/created_at/actor_user_id)、refresh_tokens(user_id/expires_at)、roles/permissions/system_configs 唯一键。

## 5. 唯一约束 — PASS

- `uq_episode_number (project_id, episode_number)` — 实测重复剧集号 409
- `uq_project_member (project_id, user_id)` — 实测重复成员 409
- users.username / users.email / roles.name / permissions.code / system_configs.key UNIQUE — 实测重复 409

## 6. 非空约束 — PASS

projects.name NOT NULL、episodes.project_id NOT NULL 等实测缺字段 → 422/DB 拒绝。

## 7. Alembic 迁移 — PASS

- `upgrade head` rc=0(全新库)
- `downgrade` rc=0 → `upgrade head` rc=0 → 16 表恢复(往返完整)
- 单版本迁移链,无分叉

## 8. 数据库初始化(seed) — PASS

`SEED_ON_START=true` 实测:users 1(admin)/ roles 4 / permissions 8 / user_roles 1 / role_permissions 16。
⚠ seed 非严格幂等(重复跑会重复插 role_permissions)— 记 F-LOW,建议 upsert。

## 9. 软删除 — PASS

`deleted_at` 列存在于 users/projects/episodes/...;列表查询统一 `.filter(deleted_at.is_(None))`;实测删除项目后列表消失、详情 404。

## 10. 关联数据完整性 — PASS

- 删除 project → episodes/characters/scenes/assets CASCADE
- 删 episode → assets.episode_id SET NULL
- 删 user → refresh_tokens 级联
- 实测 FK 违规(孤儿 member)被拒

## 13 表逐项核对

| 表 | 存在 | PK | FK | 索引 | 唯一 | 非空 | 软删 | 结论 |
|----|------|----|----|------|------|------|------|------|
| users | ✓ | ✓ | — | username/email/is_active | username,email | ✓ | ✓ | PASS |
| roles | ✓ | ✓ | — | name | name | ✓ | — | PASS |
| permissions | ✓ | ✓ | — | code | code | ✓ | — | PASS |
| user_roles | ✓ | 复合 | users,roles | — | (pair) | ✓ | — | PASS |
| role_permissions | ✓ | 复合 | roles,permissions | — | (pair) | ✓ | — | PASS |
| projects | ✓ | ✓ | users(creator) | name/status/created_by | — | name | ✓ | PASS |
| project_members | ✓ | ✓ | users,projects | project_id,user_id | uq_project_member | ✓ | ✓ | PASS |
| episodes | ✓ | ✓ | projects | project_id,episode_number | uq_episode_number | project_id,episode_number | ✓ | PASS |
| scripts | ✓ | ✓ | episodes | episode_id | episode_id(1:1) | episode_id | ✓ | PASS |
| characters | ✓ | ✓ | projects | project_id | — | ✓ | ✓ | PASS |
| scenes | ✓ | ✓ | projects | project_id | — | ✓ | ✓ | PASS |
| assets | ✓ | ✓ | projects,episodes,characters,scenes | 4×FK | — | ✓ | ✓ | PASS |
| operation_logs | ✓ | ✓ | users,projects | 6 索引 | — | ✓ | — | PASS |
| (+refresh_tokens, system_configs) | ✓ | ✓ | users | ✓ | key | ✓ | — | PASS |

**13 张任务书指定表全部存在、关系正确、无缺失。**

## 结论

**PASS** — 连接/结构/PK/FK/索引/唯一/非空/迁移/初始化/软删除/完整性 11 项全过,13 表逐项核对无缺失。
遗留:seed 幂等性(F-LOW)、PG 路径待 M6 部署后复验(沙箱无 docker daemon)。