# 02 — L4 项目管理验收(25 项)

| 检查项 | 期望 | 实际 | 结果 | 备注 |
|---|---|---|---|---|
| 创建项目一 都市爱情 | 201 | 201 | PASS |  |
| 创建项目二 悬疑追踪 | 201 | 201 | PASS |  |
| 修改项目 | 200 updated | 200 updated desc | PASS |  |
| 项目列表 | 200 total>=2 | 200 total=21 | PASS |  |
| 项目详情 | 200 | 200 | PASS |  |
| 项目搜索 | search filters | 200 ['悬疑追踪'] | PASS |  |
| 分页 page_size=1 | 1 item total>=2 | items=1 total=21 | PASS |  |
| 添加成员 user_b | 201 | 201 | PASS |  |
| 重复成员 409 | 409 | 409 | PASS |  |
| 成员访问项目 | 200 | 200 | PASS |  |
| 移除成员 | 200 | 200 | PASS |  |
| 归档项目 | 200 | 200 | PASS |  |
| 恢复项目 | 200 unarchived | 200 status=active | PASS |  |
| 软删除项目二 | 200 deleted | 200 | PASS |  |
| 删除后 404 | 404 | 404 | PASS |  |
| 创建剧集 | 201 | 201 | PASS |  |
| 重复剧集号 409 | 409 | 409 | PASS |  |
| 剧集详情 | 200 | 200 | PASS |  |
| 剧本 GET(无剧本时 404 合理) | 200/404 | 404 | PASS |  |
| 剧本 upsert | 200 | 200 | PASS |  |
| 剧本版本递增 | version increments | v1=1 v2=2 | PASS |  |
| 创建角色 | 201 | 201 | PASS |  |
| 创建场景 | 201 | 201 | PASS |  |
| 创建素材(关联剧集/角色/场景) | 201 | 201 | PASS |  |
| 素材按角色过滤 | filtered | total=1 | PASS |  |

要点:
- 项目 CRUD/搜索/分页/成员(增删/重复 409)/归档恢复/软删除 全部通过。
- 剧集创建+重复剧集号 409;剧本 upsert+版本递增;角色/场景/素材(关联剧集/角色/场景)+ 过滤。
- 素材按 character_id 过滤实测生效。
- 剧本 GET 无剧本时 404(设计如此,upsert 创建)— 已核 API_DESIGN.md:74-75。
