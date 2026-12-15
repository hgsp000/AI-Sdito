import logging

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, PermissionDeniedError
from app.core.responses import ErrorCode
from app.models.character import Character
from app.models.episode import Episode
from app.models.project import Project
from app.models.project_member import ProjectMember, MEMBER_ROLES
from app.models.scene import Scene
from app.models.asset import Asset
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectUpdate, MemberCreate, MemberUpdate
from app.services.system_service import write_log

MEMBER_RANK = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}


def list_projects(
    db: Session,
    user: User,
    *,
    page: int,
    page_size: int,
    search: str | None = None,
    status: str | None = None,
) -> tuple[list[Project], int]:
    q = db.query(Project).filter(Project.deleted_at.is_(None))
    can_read_all = user.is_superuser or _has_perm(user, "project:read")
    if not can_read_all:
        member_pids = (
            db.query(ProjectMember.project_id)
            .filter(ProjectMember.user_id == user.id, ProjectMember.deleted_at.is_(None))
            .subquery()
        )
        q = q.filter(Project.id.in_(member_pids))
    if search:
        q = q.filter(Project.name.ilike(f"%{search}%"))
    if status:
        q = q.filter(Project.status == status)
    total = q.count()
    items = q.order_by(Project.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def create_project(db: Session, user: User, payload: ProjectCreate, *, actor: User | None = None) -> Project:
    if not user.is_superuser and not _has_perm(user, "project:create"):
        raise PermissionDeniedError(ErrorCode.PERMISSION_DENIED, "Missing permission: project:create")
    project = Project(
        name=payload.name,
        description=payload.description,
        cover_path=payload.cover_path,
        project_type=payload.project_type,
        created_by=user.id,
        _meta=payload.metadata,
    )
    db.add(project)
    db.flush()
    db.add(ProjectMember(project_id=project.id, user_id=user.id, role="owner"))
    db.flush()
    _log(db, actor or user, "project", project.id, "create", {"name": project.name}, project_id=project.id)
    return project


def get_project(db: Session, pid) -> Project:
    project = db.get(Project, pid)
    if project is None or project.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, "Project not found")
    return project


def update_project(db: Session, project: Project, payload: ProjectUpdate, *, actor: User | None = None) -> Project:
    data = payload.model_dump(exclude_unset=True)
    if "metadata" in data:
        data["_meta"] = data.pop("metadata")
    changed = {k: v for k, v in data.items() if getattr(project, _attr_for(k), None) != v}
    for key, value in data.items():
        setattr(project, key, value)
    db.flush()
    if changed:
        _log(db, actor, "project", project.id, "update", changed, project_id=project.id)
    return project


def soft_delete_project(db: Session, project: Project, *, actor: User | None = None) -> None:
    from app.core.security import utcnow

    project.deleted_at = utcnow()
    db.flush()
    _log(db, actor, "project", project.id, "delete", {}, project_id=project.id)


def archive_project(db: Session, project: Project, *, actor: User | None = None) -> Project:
    from app.core.security import utcnow

    if project.status == "archived":
        raise AppError(ErrorCode.ARCHIVE_CONFLICT, "Project already archived")
    project.status = "archived"
    project.archived_at = utcnow()
    db.flush()
    _log(db, actor, "project", project.id, "archive", {}, project_id=project.id)
    return project


def restore_project(db: Session, project: Project, *, actor: User | None = None) -> Project:
    if project.status != "archived":
        raise AppError(ErrorCode.ARCHIVE_CONFLICT, "Project is not archived")
    project.status = "active"
    project.archived_at = None
    db.flush()
    _log(db, actor, "project", project.id, "restore", {}, project_id=project.id)
    return project


def project_stats(db: Session, project: Project) -> dict:
    def count(model, **filters):
        q = db.query(model).filter(model.project_id == project.id, model.deleted_at.is_(None))
        for k, v in filters.items():
            q = q.filter(getattr(model, k) == v)
        return q.count()

    return {
        "episodes": count(Episode),
        "characters": count(Character),
        "scenes": count(Scene),
        "assets": count(Asset),
        "members": count(ProjectMember),
    }


# --- membership ---

def list_members(db: Session, project: Project) -> list[ProjectMember]:
    return (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project.id, ProjectMember.deleted_at.is_(None))
        .order_by(ProjectMember.created_at)
        .all()
    )


def add_member(db: Session, project: Project, payload: MemberCreate, *, actor: User | None = None) -> ProjectMember:
    if payload.role not in MEMBER_ROLES:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid member role: {payload.role}")
    existing = (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == payload.user_id,
            ProjectMember.deleted_at.is_(None),
        )
        .first()
    )
    if existing:
        raise AppError(ErrorCode.ALREADY_EXISTS, "User already a project member")
    member = ProjectMember(project_id=project.id, user_id=payload.user_id, role=payload.role)
    db.add(member)
    db.flush()
    _log(db, actor, "member", member.id, "add", {"user_id": str(payload.user_id), "role": payload.role}, project_id=project.id)
    return member


def get_member(db: Session, project: Project, mid) -> ProjectMember:
    member = db.get(ProjectMember, mid)
    if member is None or member.project_id != project.id or member.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, "Member not found")
    return member


def update_member(db: Session, member: ProjectMember, payload: MemberUpdate, *, actor: User | None = None) -> ProjectMember:
    if payload.role not in MEMBER_ROLES:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid member role: {payload.role}")
    if member.role == "owner" and payload.role != "owner":
        others = (
            db.query(ProjectMember)
            .filter(
                ProjectMember.project_id == member.project_id,
                ProjectMember.role == "owner",
                ProjectMember.deleted_at.is_(None),
                ProjectMember.id != member.id,
            )
            .count()
        )
        if others == 0:
            raise AppError(ErrorCode.INVALID_STATE_TRANSITION, "Project must keep one owner")
    old_role = member.role
    member.role = payload.role
    db.flush()
    if old_role != payload.role:
        _log(db, actor, "member", member.id, "update", {"from": old_role, "to": payload.role}, project_id=member.project_id)
    return member


def remove_member(db: Session, member: ProjectMember, *, actor: User | None = None) -> None:
    from app.core.security import utcnow

    if member.role == "owner":
        raise AppError(
            ErrorCode.INVALID_STATE_TRANSITION, "Owner cannot be removed; transfer ownership first"
        )
    member.deleted_at = utcnow()
    db.flush()
    _log(db, actor, "member", member.id, "remove", {"user_id": str(member.user_id)}, project_id=member.project_id)


# --- access gate ---

def membership_of(db: Session, project_id, user_id) -> ProjectMember | None:
    return (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
            ProjectMember.deleted_at.is_(None),
        )
        .one_or_none()
    )


def require_project_access(
    db: Session, project: Project, user: User, *, min_role: str | None = None, write_perm: str = "project:write"
) -> ProjectMember:
    """Gate: superuser / project:read|write / membership. Returns member row (or synthetic for global).

    `min_role=None` is the READ path: access is granted by membership OR the
    global `project:read` permission. Write endpoints must pass a `min_role`
    (member/admin) so a global-read-only user (e.g. viewer) cannot PATCH a
    project they are not a member of.
    """
    member = membership_of(db, project.id, user.id)
    global_read = user.is_superuser or _has_perm(user, "project:read")
    global_write = user.is_superuser or _has_perm(user, write_perm)
    if min_role is None:
        if member or global_read:
            return member or ProjectMember(project_id=project.id, user_id=user.id, role="viewer")
        raise PermissionDeniedError(ErrorCode.PROJECT_ACCESS_DENIED, "Project access denied")
    need = MEMBER_RANK[min_role]
    if member is None and not (global_read if min_role == "viewer" else global_write):
        raise PermissionDeniedError(ErrorCode.PROJECT_ACCESS_DENIED, "Project access denied")
    effective = member.role if member else ("owner" if global_write else "viewer")
    if MEMBER_RANK[effective] < need:
        raise PermissionDeniedError(ErrorCode.PROJECT_ACCESS_DENIED, "Project access denied")
    return member or ProjectMember(project_id=project.id, user_id=user.id, role=effective)


def _has_perm(user: User, code: str) -> bool:
    return any(p.code == code for r in user.roles for p in r.permissions)


# payload field → Project attribute (only "metadata" differs)
_PAYLOAD_ATTR = {"metadata": "_meta"}


def _attr_for(field: str) -> str:
    return _PAYLOAD_ATTR.get(field, field)


def _log(db: Session, actor: User | None, entity_type: str, entity_id, action: str, detail: dict, *, project_id=None) -> None:
    """F6: best-effort operation log; never let a logging miss fail the write."""
    if actor is None:
        return
    from app.core.logging import request_id_ctx

    try:
        write_log(
            db,
            actor_user_id=actor.id,
            project_id=project_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            detail=detail,
            request_id=request_id_ctx.get(),
        )
    except Exception:  # pragma: no cover — logging must not break a write
        db.rollback()
        logging.getLogger("drama.ops").exception("operation log write failed")