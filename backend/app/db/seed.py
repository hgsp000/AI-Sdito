"""Development seed: admin user, system roles, permission catalog, optional demo data.

Run via:  python -m app.db.seed        (uses DATABASE_URL)
         run_seed(session)             (from app startup or tests)
"""

import logging
from typing import Sequence

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401

logger = logging.getLogger("drama.seed")

PERMISSIONS: dict[str, str] = {
    "user:manage": "Create/edit/disable users",
    "role:manage": "Create/edit roles and permissions",
    "project:create": "Create projects",
    "project:read": "Read any project (beyond membership)",
    "project:write": "Write any project (beyond membership)",
    "project:delete": "Delete any project",
    "system:read": "System dashboard and statistics",
    "system:config": "Read/write system configuration",
}

ROLES: dict[str, list[str]] = {
    "admin": list(PERMISSIONS),
    "producer": [
        "project:create", "project:read", "project:write", "system:read",
    ],
    "editor": [
        "project:create", "project:read", "project:write",
    ],
    "viewer": [],
}


def seed_permissions(session: Session) -> dict[str, object]:
    from app.models.permission import Permission

    result = {}
    for code, desc in PERMISSIONS.items():
        perm = session.query(Permission).filter_by(code=code).one_or_none()
        if perm is None:
            perm = Permission(code=code, description=desc)
            session.add(perm)
        result[code] = perm
    session.flush()
    return result


def seed_roles(session: Session, permissions: dict) -> dict[str, object]:
    from app.models.role import Role

    result = {}
    for name, codes in ROLES.items():
        role = session.query(Role).filter_by(name=name).one_or_none()
        if role is None:
            role = Role(name=name, description=f"System role: {name}", is_system=True)
            session.add(role)
        result[name] = role
    session.flush()
    # F8: reconcile permission mappings on every run (idempotent upsert).
    # Roles keep custom roles' extra permissions only if is_system is False.
    for name, codes in ROLES.items():
        role = result[name]
        desired = [permissions[c] for c in codes if c in permissions]
        if role.is_system:
            role.permissions = desired
    session.flush()
    return result


def seed_admin(session: Session, roles: dict) -> object:
    from app.models.user import User

    settings = get_settings()
    username = settings.seed_admin_username
    user = session.query(User).filter_by(username=username).one_or_none()
    if user is None:
        user = User(
            username=username,
            email=settings.seed_admin_email,
            hashed_password=hash_password(settings.seed_admin_password),
            full_name="Administrator",
            is_active=True,
            is_superuser=True,
        )
        session.add(user)
    user.roles = [roles["admin"]]
    session.flush()
    return user


def seed_demo(session: Session, admin) -> None:
    from app.models.episode import Episode
    from app.models.project import Project
    from app.models.project_member import ProjectMember
    from app.models.scene import Scene
    from app.models.script import Script
    from app.models.asset import Asset
    from app.models.character import Character

    if session.query(Project).filter_by(name="Demo Drama").first():
        return
    project = Project(
        name="Demo Drama",
        description="Seeded demo project",
        project_type="vertical_drama",
        status="active",
        created_by=admin.id,
    )
    session.add(project)
    session.flush()
    session.add(ProjectMember(project_id=project.id, user_id=admin.id, role="owner"))
    for n, title in ((1, "First Episode"), (2, "Second Episode")):
        ep = Episode(project_id=project.id, episode_number=n, title=title)
        session.add(ep)
        session.flush()
        session.add(Script(episode_id=ep.id, project_id=project.id, title=title, content="FADE IN:..."))
    session.add(Character(project_id=project.id, name="Heroine", role_type="lead", gender="female"))
    session.add(Scene(project_id=project.id, name="Coffee Shop", location_type="interior"))
    session.flush()
    session.add(Asset(project_id=project.id, name="cover.png", asset_type="image", file_path="/mnt/ai_production/production/demo/cover.png"))
    session.flush()


def run_seed(session: Session | None = None, demo: bool | None = None) -> None:
    settings = get_settings()
    if demo is None:
        demo = settings.seed_demo
    owns = session is None
    if owns:
        if settings.is_sqlite and ":memory:" in settings.database_url:
            pass
        session = SessionLocal()
    try:
        permissions = seed_permissions(session)
        roles = seed_roles(session, permissions)
        admin = seed_admin(session, roles)
        if demo:
            seed_demo(session, admin)
        session.commit()
        logger.info("seed complete (admin=%s, demo=%s)", admin.username, demo)
    except Exception:
        session.rollback()
        raise
    finally:
        if owns:
            session.close()


if __name__ == "__main__":
    logging.basicConfig(level="INFO")
    if get_settings().is_sqlite:
        Base.metadata.create_all(engine)
    run_seed()
