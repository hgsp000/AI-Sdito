# 05 — L1 代码架构 + L2 数据库 + L8 自动化测试

## L1 代码架构(静态审计)

- 目录树:`app/{api,core,db,models,schemas,services}` + `alembic/` + `tests/`,无空目录、无孤儿模块。
- 路由递归展开:auth 5 / users 9 / roles 5 / projects 20(含 drama_router 14)/ system 7 = 60 条。
- 服务层函数计数:auth 10, drama 23, project 16, system 7, user 9 — 无空壳 service。
- 空壳甄别:`system_service.probe_service` = 真实 httpx 探测(读 settings、GET、解析 JSON);
  `system_stats` = 真实 `func.count` 聚合(7 项计数 + 状态分布)。
- 13 显式 tablename + user_roles/role_permissions 关联表 = 15 业务表 + alembic_version = 16。
- 路由遮蔽:PUT /users/me/password 曾被 /{user_id}/password 遮蔽 → **实测 405 后修复重排**(本阶段发现)。
- CORS:main.py 无 CORSMiddleware — 桌面端直连场景需要,同域代理不需要(遗留)。

## L2 数据库

- 独立文件库 `alembic upgrade head` → 16 表建成;列/PK 抽检通过。
- FK 关系图核对:assets→scenes/projects/episodes/characters;characters→assets/projects;
  episodes→projects;operation_logs→projects/users;project_members→users/projects;refresh_tokens→users。
- Seed 实测:users 1 (admin, argon2id) / roles 4 / permissions 8 / user_roles 1 / role_permissions 16。
- 约束实测:重复 username UNIQUE 409、孤儿 member FK、缺 name NOT NULL、软删除生效。
- 迁移往返:downgrade rc=0 → upgrade rc=0 → 16 表恢复(downgrade 清 seed 数据,预期)。
- ⚠ 无 PG 容器(沙箱无 docker daemon)→ 以 SQLite 文件库替代;PG 路径待 M6 部署后复验。

## L8 自动化测试

```
$ /workspace/.venv/bin/python -m pytest tests/
40 passed, 2 warnings in 22.35s   (rc=0)
```

- 分布:auth 9 / drama 4 / health 3 / projects 7 / system 6 / users 11。
- 警告 2 项(外观):TestClient httpx 弃用;project_service.py:34 Subquery IN 告警。
- 修复后复跑 3 次均 40 passed(路由重排、ErrorCode 导入、异常签名各一次)。
