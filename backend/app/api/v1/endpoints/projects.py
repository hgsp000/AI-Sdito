import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, DbSession, RequestId
from app.core.exceptions import PermissionDeniedError
from app.core.pagination import Pagination, get_pagination
from app.core.logging import request_id_ctx
from app.core.responses import ApiResponse, ErrorCode
from app.models.user import User
from app.schemas.common import paged
from app.schemas.drama import (
    AssetCreate,
    AssetRead,
    AssetUpdate,
    CharacterCreate,
    CharacterRead,
    CharacterUpdate,
    EpisodeCreate,
    EpisodeRead,
    EpisodeUpdate,
    SceneCreate,
    SceneRead,
    SceneUpdate,
    ScriptRead,
    ScriptUpsert,
)
from app.schemas.project import (
    MemberCreate,
    MemberRead,
    MemberUpdate,
    ProjectCreate,
    ProjectRead,
    ProjectStats,
    ProjectUpdate,
)
from app.services import drama_service, project_service

router = APIRouter(prefix="/projects", tags=["projects"])
drama_router = APIRouter(tags=["episodes", "characters", "scenes", "assets"])

def ok(data=None, request_id=None) -> "ApiResponse":
    """F10: stamp the current request_id onto the success envelope.

    An explicit `request_id` (injected by the endpoints) wins; otherwise the
    value is read from the request-id context var.
    """
    return ApiResponse(data=data, request_id=request_id or request_id_ctx.get())




# --- project CRUD ---

@router.get("", response_model=ApiResponse)
def list_projects(
    db: DbSession,
    user: CurrentUser,
    pg: Annotated[Pagination, Depends(get_pagination)],
    search: Annotated[str | None, Query(max_length=128)] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> ApiResponse:
    items, total = project_service.list_projects(
        db, user, page=pg.page, page_size=pg.page_size, search=search, status=status_filter
    )
    return ok(data=paged([ProjectRead.model_validate(p) for p in items], total, pg.page, pg.page_size))


@router.post("", response_model=ApiResponse[ProjectRead], status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.create_project(db, user, payload, actor=user)
    db.commit()
    return ok(data=ProjectRead.model_validate(project))


@router.get("/{pid}", response_model=ApiResponse[ProjectRead])
def get_project(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    return ok(data=ProjectRead.model_validate(project))


@router.patch("/{pid}", response_model=ApiResponse[ProjectRead])
def update_project(pid: uuid.UUID, payload: ProjectUpdate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.get_project(db, pid)
    # write path: membership OR global project:write (NOT bare project:read)
    project_service.require_project_access(db, project, user, min_role="member", write_perm="project:write")
    project = project_service.update_project(db, project, payload, actor=user)
    db.commit()
    return ok(data=ProjectRead.model_validate(project))


@router.delete("/{pid}", response_model=ApiResponse[dict])
def delete_project(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    member = project_service.membership_of(db, project.id, user.id)
    can_delete = user.is_superuser or any(p.code == "project:delete" for r in user.roles for p in r.permissions)
    if not can_delete and not (member and member.role == "owner"):
        raise PermissionDeniedError(ErrorCode.PERMISSION_DENIED, "Missing permission: project:delete")
    project_service.soft_delete_project(db, project, actor=user)
    db.commit()
    return ok(data={"deleted": True})


@router.post("/{pid}/archive", response_model=ApiResponse[ProjectRead])
def archive_project(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="admin", write_perm="project:write")
    project = project_service.archive_project(db, project, actor=user)
    db.commit()
    return ok(data=ProjectRead.model_validate(project))


@router.post("/{pid}/restore", response_model=ApiResponse[ProjectRead])
def restore_project(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="admin", write_perm="project:write")
    project = project_service.restore_project(db, project, actor=user)
    db.commit()
    return ok(data=ProjectRead.model_validate(project))


@router.get("/{pid}/stats", response_model=ApiResponse[ProjectStats])
def project_stats(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    return ok(data=ProjectStats.model_validate(project_service.project_stats(db, project)))


# --- members ---

@router.get("/{pid}/members", response_model=ApiResponse)
def list_members(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    members = project_service.list_members(db, project)
    items = []
    for m in members:
        r = MemberRead.model_validate(m)
        items.append(r.model_copy(update={"username": m.user.username if m.user else None}))
    return ok(data=paged(items, len(items), 1, 100))


@router.post("/{pid}/members", response_model=ApiResponse[MemberRead], status_code=status.HTTP_201_CREATED)
def add_member(pid: uuid.UUID, payload: MemberCreate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="admin", write_perm="project:write")
    member = project_service.add_member(db, project, payload, actor=user)
    db.commit()
    return ok(data=MemberRead.model_validate(member))


@router.patch("/{pid}/members/{mid}", response_model=ApiResponse[MemberRead])
def update_member(pid: uuid.UUID, mid: uuid.UUID, payload: MemberUpdate, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="admin", write_perm="project:write")
    member = project_service.get_member(db, project, mid)
    member = project_service.update_member(db, member, payload, actor=user)
    db.commit()
    return ok(data=MemberRead.model_validate(member))


@router.delete("/{pid}/members/{mid}", response_model=ApiResponse[dict])
def remove_member(pid: uuid.UUID, mid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="admin", write_perm="project:write")
    member = project_service.get_member(db, project, mid)
    project_service.remove_member(db, member, actor=user)
    db.commit()
    return ok(data={"deleted": True})


# --- episodes ---

@router.get("/{pid}/episodes", response_model=ApiResponse)
def list_episodes(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId, pg: Annotated[Pagination, Depends(get_pagination)]) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    items, total = drama_service.list_episodes(db, pid, page=pg.page, page_size=pg.page_size)
    return ok(data=paged([EpisodeRead.model_validate(e) for e in items], total, pg.page, pg.page_size))


@router.post("/{pid}/episodes", response_model=ApiResponse[EpisodeRead], status_code=status.HTTP_201_CREATED)
def create_episode(pid: uuid.UUID, payload: EpisodeCreate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="member")
    ep = drama_service.create_episode(db, pid, payload)
    db.commit()
    return ok(data=EpisodeRead.model_validate(ep))


@drama_router.get("/episodes/{eid}", response_model=ApiResponse[EpisodeRead])
def get_episode(eid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    ep = drama_service.get_episode(db, eid)
    project = project_service.get_project(db, ep.project_id)
    project_service.require_project_access(db, project, user)
    return ok(data=EpisodeRead.model_validate(ep))


@drama_router.patch("/episodes/{eid}", response_model=ApiResponse[EpisodeRead])
def update_episode(eid: uuid.UUID, payload: EpisodeUpdate, db: DbSession, user: CurrentUser) -> ApiResponse:
    ep = drama_service.get_episode(db, eid)
    project = project_service.get_project(db, ep.project_id)
    project_service.require_project_access(db, project, user, min_role="member")
    ep = drama_service.update_episode(db, ep, payload)
    db.commit()
    return ok(data=EpisodeRead.model_validate(ep))


@drama_router.delete("/episodes/{eid}", response_model=ApiResponse[dict])
def delete_episode(eid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    ep = drama_service.get_episode(db, eid)
    project = project_service.get_project(db, ep.project_id)
    project_service.require_project_access(db, project, user, min_role="admin")
    drama_service.delete_episode(db, ep)
    db.commit()
    return ok(data={"deleted": True})


@drama_router.get("/episodes/{eid}/script", response_model=ApiResponse[ScriptRead])
def get_script(eid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId) -> ApiResponse:
    ep = drama_service.get_episode(db, eid)
    project = project_service.get_project(db, ep.project_id)
    project_service.require_project_access(db, project, user)
    script = drama_service.get_script(db, ep)
    return ok(data=ScriptRead.model_validate(script))


@drama_router.put("/episodes/{eid}/script", response_model=ApiResponse[ScriptRead])
def upsert_script(eid: uuid.UUID, payload: ScriptUpsert, db: DbSession, user: CurrentUser) -> ApiResponse:
    ep = drama_service.get_episode(db, eid)
    project = project_service.get_project(db, ep.project_id)
    project_service.require_project_access(db, project, user, min_role="member")
    script = drama_service.upsert_script(db, ep, payload)
    db.commit()
    return ok(data=ScriptRead.model_validate(script))


# --- characters ---

@router.get("/{pid}/characters", response_model=ApiResponse)
def list_characters(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId, pg: Annotated[Pagination, Depends(get_pagination)]) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    items, total = drama_service.list_characters(db, pid, page=pg.page, page_size=pg.page_size)
    return ok(data=paged([CharacterRead.model_validate(c) for c in items], total, pg.page, pg.page_size))


@router.post("/{pid}/characters", response_model=ApiResponse[CharacterRead], status_code=status.HTTP_201_CREATED)
def create_character(pid: uuid.UUID, payload: CharacterCreate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="member")
    c = drama_service.create_character(db, pid, payload)
    db.commit()
    return ok(data=CharacterRead.model_validate(c))


@drama_router.get("/characters/{cid}", response_model=ApiResponse[CharacterRead])
def get_character(cid: uuid.UUID, db: DbSession, user: CurrentUser) -> ApiResponse:
    c = drama_service.get_character(db, cid)
    project = project_service.get_project(db, c.project_id)
    project_service.require_project_access(db, project, user)
    return ok(data=CharacterRead.model_validate(c))


@drama_router.patch("/characters/{cid}", response_model=ApiResponse[CharacterRead])
def update_character(cid: uuid.UUID, payload: CharacterUpdate, db: DbSession, user: CurrentUser) -> ApiResponse:
    c = drama_service.get_character(db, cid)
    project = project_service.get_project(db, c.project_id)
    project_service.require_project_access(db, project, user, min_role="member")
    c = drama_service.update_character(db, c, payload)
    db.commit()
    return ok(data=CharacterRead.model_validate(c))


@drama_router.delete("/characters/{cid}", response_model=ApiResponse[dict])
def delete_character(cid: uuid.UUID, db: DbSession, user: CurrentUser) -> ApiResponse:
    c = drama_service.get_character(db, cid)
    project = project_service.get_project(db, c.project_id)
    project_service.require_project_access(db, project, user, min_role="admin")
    drama_service.delete_character(db, c)
    db.commit()
    return ok(data={"deleted": True})


# --- scenes ---

@router.get("/{pid}/scenes", response_model=ApiResponse)
def list_scenes(pid: uuid.UUID, db: DbSession, user: CurrentUser, rid: RequestId, pg: Annotated[Pagination, Depends(get_pagination)]) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    items, total = drama_service.list_scenes(db, pid, page=pg.page, page_size=pg.page_size)
    return ok(data=paged([SceneRead.model_validate(s) for s in items], total, pg.page, pg.page_size))


@router.post("/{pid}/scenes", response_model=ApiResponse[SceneRead], status_code=status.HTTP_201_CREATED)
def create_scene(pid: uuid.UUID, payload: SceneCreate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="member")
    s = drama_service.create_scene(db, pid, payload)
    db.commit()
    return ok(data=SceneRead.model_validate(s))


@drama_router.get("/scenes/{sid}", response_model=ApiResponse[SceneRead])
def get_scene(sid: uuid.UUID, db: DbSession, user: CurrentUser) -> ApiResponse:
    s = drama_service.get_scene(db, sid)
    project = project_service.get_project(db, s.project_id)
    project_service.require_project_access(db, project, user)
    return ok(data=SceneRead.model_validate(s))


@drama_router.patch("/scenes/{sid}", response_model=ApiResponse[SceneRead])
def update_scene(sid: uuid.UUID, payload: SceneUpdate, db: DbSession, user: CurrentUser) -> ApiResponse:
    s = drama_service.get_scene(db, sid)
    project = project_service.get_project(db, s.project_id)
    project_service.require_project_access(db, project, user, min_role="member")
    s = drama_service.update_scene(db, s, payload)
    db.commit()
    return ok(data=SceneRead.model_validate(s))


@drama_router.delete("/scenes/{sid}", response_model=ApiResponse[dict])
def delete_scene(sid: uuid.UUID, db: DbSession, user: CurrentUser) -> ApiResponse:
    s = drama_service.get_scene(db, sid)
    project = project_service.get_project(db, s.project_id)
    project_service.require_project_access(db, project, user, min_role="admin")
    drama_service.delete_scene(db, s)
    db.commit()
    return ok(data={"deleted": True})


# --- assets ---

@router.get("/{pid}/assets", response_model=ApiResponse)
def list_assets(
    pid: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    pg: Annotated[Pagination, Depends(get_pagination)],
    episode_id: uuid.UUID | None = None,
    character_id: uuid.UUID | None = None,
    scene_id: uuid.UUID | None = None,
    asset_type: str | None = None,
) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user)
    items, total = drama_service.list_assets(
        db, pid, page=pg.page, page_size=pg.page_size,
        episode_id=episode_id, character_id=character_id, scene_id=scene_id, asset_type=asset_type,
    )
    return ok(data=paged([AssetRead.model_validate(a) for a in items], total, pg.page, pg.page_size))


@router.post("/{pid}/assets", response_model=ApiResponse[AssetRead], status_code=status.HTTP_201_CREATED)
def create_asset(pid: uuid.UUID, payload: AssetCreate, db: DbSession, user: CurrentUser) -> ApiResponse:
    project = project_service.get_project(db, pid)
    project_service.require_project_access(db, project, user, min_role="member")
    a = drama_service.create_asset(db, pid, payload)
    db.commit()
    return ok(data=AssetRead.model_validate(a))


@drama_router.get("/assets/{aid}", response_model=ApiResponse[AssetRead])
def get_asset(aid: uuid.UUID, db: DbSession, user: CurrentUser) -> ApiResponse:
    a = drama_service.get_asset(db, aid)
    project = project_service.get_project(db, a.project_id)
    project_service.require_project_access(db, project, user)
    return ok(data=AssetRead.model_validate(a))


@drama_router.patch("/assets/{aid}", response_model=ApiResponse[AssetRead])
def update_asset(aid: uuid.UUID, payload: AssetUpdate, db: DbSession, user: CurrentUser) -> ApiResponse:
    a = drama_service.get_asset(db, aid)
    project = project_service.get_project(db, a.project_id)
    project_service.require_project_access(db, project, user, min_role="member")
    a = drama_service.update_asset(db, a, payload)
    db.commit()
    return ok(data=AssetRead.model_validate(a))


@drama_router.delete("/assets/{aid}", response_model=ApiResponse[dict])
def delete_asset(aid: uuid.UUID, db: DbSession, user: CurrentUser) -> ApiResponse:
    a = drama_service.get_asset(db, aid)
    project = project_service.get_project(db, a.project_id)
    project_service.require_project_access(db, project, user, min_role="admin")
    drama_service.delete_asset(db, a)
    db.commit()
    return ok(data={"deleted": True})