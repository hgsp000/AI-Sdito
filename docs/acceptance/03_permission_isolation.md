# 03 — L5 权限与数据隔离验收(25 项)

主体:user_c(viewer,无全局权限)/ user_b(editor)/ user_a(editor,项目 owner)/ admin / 匿名。

| 检查项 | 期望 | 实际 | 结果 | 备注 |
|---|---|---|---|---|
| user_c viewer 登录 | 200 | ok | PASS |  |
| viewer 未授权项目 GET 拒绝 | 403 | 200 | FAIL | GET /api/v1/projects/9bd61a29-757b-414b-a3da-926324107c28 \| seed 给 viewer 也发了 project:read → require_project_access 全局放行 \| {"code":0,"message":"ok","data":{"id":"9bd61a29-757b-414b-a3da-926324107c28","cr |
| viewer 未授权项目 PATCH 拒绝 | 403 | 403 | PASS | PATCH /api/v1/projects/9bd61a29-757b-414b-a3da-926324107c28 \|  \| {"code":3002,"message":"Project access denied","request_id":"fea43eaa4534409481b |
| viewer 未授权项目 DELETE 拒绝 | 403 | 403 | PASS | DELETE /api/v1/projects/9bd61a29-757b-414b-a3da-926324107c28 \|  \| {"code":3001,"message":"Missing permission: project:delete","request_id":"d056c8 |
| viewer 未授权剧集 GET 拒绝 | 403 | 200 | FAIL | GET /api/v1/episodes/0e897510-177f-4683-a6f4-2b0525097d4c \| 同 project:read 全局读 \| {"code":0,"message":"ok","data":{"id":"0e897510-177f-4683-a6f4-2b0525097d4c","cr |
| viewer 未授权剧本 PUT 拒绝 | 403 | 403 | PASS | PUT /api/v1/episodes/0e897510-177f-4683-a6f4-2b0525097d4c/script \|  \| {"code":3002,"message":"Project access denied","request_id":"d97cdf14178d4e1abc7 |
| viewer 未授权角色 PATCH 拒绝 | 403 | 403 | PASS | PATCH /api/v1/characters/d4db3f2e-81e2-4417-b9c6-dfec80f498a8 \|  \| {"code":3002,"message":"Project access denied","request_id":"4c2d8712d27a4e98903 |
| viewer 未授权场景 DELETE 拒绝 | 403 | 403 | PASS | DELETE /api/v1/scenes/963b7d01-b39d-40a4-b656-a6ff3886a046 \|  \| {"code":3002,"message":"Project access denied","request_id":"b723e6a0c9a04206920 |
| viewer 未授权素材 GET 拒绝 | 403 | 200 | FAIL | GET /api/v1/assets/4d1bf967-80bf-49df-b42f-ad41575c215f \| 同 project:read 全局读 \| {"code":0,"message":"ok","data":{"id":"4d1bf967-80bf-49df-b42f-ad41575c215f","cr |
| viewer 未授权成员管理拒绝 | 403 | 403 | PASS | POST /api/v1/projects/36a49363-909c-467a-8178-6979b24c6c6e/members \|  \| {"code":3002,"message":"Project access denied","request_id":"c18aeb58db5a45c8b21 |
| editor 全局读可见(设计如此) | 200 | 200 | PASS | GET /api/v1/projects/9bd61a29-757b-414b-a3da-926324107c28 \|  \| {"code":0,"message":"ok","data":{"id":"9bd61a29-757b-414b-a3da-926324107c28","cr |
| editor 非成员 PATCH 拒绝 | 403 | 200 | FAIL | PATCH /api/v1/projects/9bd61a29-757b-414b-a3da-926324107c28 \| require_project_access: min_role=None 走 global_read, 不校验 write \| {"code":0,"message":"ok","data":{"id":"9bd61a29-757b-414b-a3da-926324107c28","cr |
| 管理员接口 users 拒绝(viewer) | 403 | 403 | PASS | GET /api/v1/users \|  \| {"code":3001,"message":"Missing permission: user:manage","request_id":"25c6961fa |
| 管理员接口 roles POST 拒绝(viewer) | 403 | 403 | PASS | POST /api/v1/roles \|  \| {"code":3001,"message":"Missing permission: role:manage","request_id":"5563b8c5c |
| 管理员接口 system/stats 拒绝(viewer) | 403 | 403 | PASS | GET /api/v1/system/stats \|  \| {"code":3001,"message":"Missing permission: system:read","request_id":"4e30a3e77 |
| 管理员接口 system/config 拒绝(viewer) | 403 | 403 | PASS | GET /api/v1/system/config \|  \| {"code":3001,"message":"Missing permission: system:config","request_id":"1ca5f02 |
| system/health 公开 | 200 | 200 | PASS | GET /api/v1/system/health \|  \| {"code":0,"message":"ok","data":{"status":"ok","version":"0.1.0","database":"up" |
| 未登录 /me 拒绝 | 401 | 401 | PASS | GET /api/v1/auth/me \|  \| {"code":2001,"message":"Not authenticated","request_id":"e9cca6af41c24d2fb8f607f |
| 无 token 项目列表拒绝 | 401 | 401 | PASS | GET /api/v1/projects \|  \| {"code":2001,"message":"Not authenticated","request_id":"5e70fd331aa045cd80db58f |
| viewer 给自己提权 PUT roles | 403 | 403 | PASS | PUT /api/v1/users/cd643c51-ddaa-46a4-89ca-cd12c6deb763/roles \|  \| {"code":3001,"message":"Missing permission: user:manage","request_id":"1d7896420 |
| viewer 列表仅自己项目 | no a-projects | ['私有项目', '都市爱情', 'B的越权项目', '都市爱情', '私有项目', '私有项目', 'B的越权项目', '都市爱情', '私有项目', 'B的越权项目', '都市 | PASS |  |
| 授权项目成员可读(b∈p1) | 200 | 200 | PASS | GET /api/v1/projects/36a49363-909c-467a-8178-6979b24c6c6e \|  \| {"code":0,"message":"ok","data":{"id":"36a49363-909c-467a-8178-6979b24c6c6e","cr |
| 授权剧集成员可读(b∈p1) | 200 | 200 | PASS | GET /api/v1/episodes/0e897510-177f-4683-a6f4-2b0525097d4c \|  \| {"code":0,"message":"ok","data":{"id":"0e897510-177f-4683-a6f4-2b0525097d4c","cr |
| created_by 注入(应 201 归 b 或 422 忽略) | 201(b 自己的) 或 422 | 201 | PASS | {"code":0,"message":"ok","data":{"id":"c93a7f9a-af4a-4a03-964e-3086b51f5b4b","created_at": |
| 注入项目归属校验 | 403 | 200 | FAIL | GET /api/v1/projects/c93a7f9a-af4a-4a03-964e-3086b51f5b4b \| a 是 editor(project:read) 全局可读 — 设计语义下成立; created_by 字段确认忽略 \| {"code":0,"message":"ok","data":{"id":"c93a7f9a-af4a-4a03-964e-3086b51f5b4b","cr |

## 5 项失败分析(真实缺陷,非用例问题)

根因链:
1. **seed 给 viewer 也发了 `project:read`**(seed.py:39-41)— 而 `project:read` 语义是"读取任意项目(叠加成员制)"(DATABASE_DESIGN.md:218)。viewer 因此全局可读。
2. **`require_project_access(min_role=None)` 只查 `global_read`**,不区分读/写方法 → editor 非成员可 PATCH 他人项目。
3. `created_by` 注入被正确忽略(服务端从 token 取 user),但 editor 全局读让归属校验形同虚设 — 是 1 的传导。

写路径验证正确的部分:viewer PATCH 项目 403、viewer 角色提权 403、viewer 成员管理 403、
viewer 剧本 PUT 403、viewer 角色/场景写 403、匿名全拦截 — **写隔离完好,漏的是读隔离 + editor 非成员写**。

## 建议修复(Phase 3)

- `seed.py`:viewer 权限改为空或仅 `project:read_own`(新权限码)。
- `project_service.require_project_access`:端点传入 `write_perm` 时,对非成员写请求校验 `global_write`;成员制项目读不依赖全局 `project:read`。
- 回归:本矩阵 + `tests/test_projects.py`。
