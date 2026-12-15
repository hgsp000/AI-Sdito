from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.responses import ErrorCode
from app.models.asset import Asset
from app.models.character import Character
from app.models.episode import Episode, EPISODE_STATUSES
from app.models.script import Script
from app.models.scene import Scene
from app.schemas.drama import (
    AssetCreate,
    AssetUpdate,
    CharacterCreate,
    CharacterUpdate,
    EpisodeCreate,
    EpisodeUpdate,
    SceneCreate,
    SceneUpdate,
    ScriptUpsert,
)


def _get_or_404(db: Session, model, obj_id, label: str):
    obj = db.get(model, obj_id)
    if obj is None or obj.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, label)
    return obj


# --- episodes ---

def list_episodes(db: Session, pid, *, page: int, page_size: int) -> tuple[list[Episode], int]:
    q = db.query(Episode).filter(Episode.project_id == pid, Episode.deleted_at.is_(None))
    total = q.count()
    items = (
        q.order_by(Episode.episode_number)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def create_episode(db: Session, pid, payload: EpisodeCreate) -> Episode:
    if payload.status not in EPISODE_STATUSES:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid episode status: {payload.status}")
    clash = (
        db.query(Episode)
        .filter(
            Episode.project_id == pid,
            Episode.episode_number == payload.episode_number,
            Episode.deleted_at.is_(None),
        )
        .first()
    )
    if clash:
        raise AppError(ErrorCode.ALREADY_EXISTS, "Episode number already exists in project")
    ep = Episode(
        project_id=pid,
        episode_number=payload.episode_number,
        title=payload.title,
        synopsis=payload.synopsis,
        status=payload.status,
        duration_seconds=payload.duration_seconds,
        _meta=payload.metadata,
    )
    db.add(ep)
    db.flush()
    return ep


def get_episode(db: Session, eid) -> Episode:
    return _get_or_404(db, Episode, eid, "Episode not found")


def update_episode(db: Session, ep: Episode, payload: EpisodeUpdate) -> Episode:
    data = payload.model_dump(exclude_unset=True)
    if "metadata" in data:
        data["_meta"] = data.pop("metadata")
    if data.get("status") and data["status"] not in EPISODE_STATUSES:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid episode status: {data['status']}")
    if "episode_number" in data and data["episode_number"] is not None:
        clash = (
            db.query(Episode)
            .filter(
                Episode.project_id == ep.project_id,
                Episode.episode_number == data["episode_number"],
                Episode.id != ep.id,
                Episode.deleted_at.is_(None),
            )
            .first()
        )
        if clash:
            raise AppError(ErrorCode.ALREADY_EXISTS, "Episode number already exists in project")
    for k, v in data.items():
        setattr(ep, k, v)
    db.flush()
    return ep


def delete_episode(db: Session, ep: Episode) -> None:
    from app.core.security import utcnow

    ep.deleted_at = utcnow()
    db.flush()


# --- scripts ---

def get_script(db: Session, episode: Episode) -> Script:
    script = db.query(Script).filter(Script.episode_id == episode.id).one_or_none()
    if script is None or script.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, "Script not found")
    return script


def upsert_script(db: Session, episode: Episode, payload: ScriptUpsert) -> Script:
    script = db.query(Script).filter(Script.episode_id == episode.id).one_or_none()
    content = payload.content or ""
    words = len(content.split())
    if script is None or script.deleted_at is not None:
        script = Script(
            episode_id=episode.id,
            project_id=episode.project_id,
            title=payload.title,
            content=payload.content,
            format=payload.format,
            version=1,
            word_count=words,
            generated_by=payload.generated_by,
        )
        db.add(script)
    else:
        script.title = payload.title
        script.content = payload.content
        script.format = payload.format
        script.version += 1
        script.word_count = words
        script.generated_by = payload.generated_by
    db.flush()
    return script


# --- characters ---

def list_characters(db: Session, pid, *, page: int, page_size: int) -> tuple[list[Character], int]:
    q = db.query(Character).filter(Character.project_id == pid, Character.deleted_at.is_(None))
    total = q.count()
    items = q.order_by(Character.name).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def create_character(db: Session, pid, payload: CharacterCreate) -> Character:
    c = Character(project_id=pid, **payload.model_dump(exclude={"reference_asset_id"}),
                  reference_asset_id=payload.reference_asset_id)
    db.add(c)
    db.flush()
    return c


def get_character(db: Session, cid) -> Character:
    return _get_or_404(db, Character, cid, "Character not found")


def update_character(db: Session, c: Character, payload: CharacterUpdate) -> Character:
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(c, k, v)
    db.flush()
    return c


def delete_character(db: Session, c: Character) -> None:
    from app.core.security import utcnow

    c.deleted_at = utcnow()
    db.flush()


# --- scenes ---

def list_scenes(db: Session, pid, *, page: int, page_size: int) -> tuple[list[Scene], int]:
    q = db.query(Scene).filter(Scene.project_id == pid, Scene.deleted_at.is_(None))
    total = q.count()
    items = q.order_by(Scene.name).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def create_scene(db: Session, pid, payload: SceneCreate) -> Scene:
    s = Scene(project_id=pid, **payload.model_dump(exclude={"reference_asset_id"}),
              reference_asset_id=payload.reference_asset_id)
    db.add(s)
    db.flush()
    return s


def get_scene(db: Session, sid) -> Scene:
    return _get_or_404(db, Scene, sid, "Scene not found")


def update_scene(db: Session, s: Scene, payload: SceneUpdate) -> Scene:
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(s, k, v)
    db.flush()
    return s


def delete_scene(db: Session, s: Scene) -> None:
    from app.core.security import utcnow

    s.deleted_at = utcnow()
    db.flush()


# --- assets ---

def list_assets(
    db: Session,
    pid,
    *,
    page: int,
    page_size: int,
    episode_id=None,
    character_id=None,
    scene_id=None,
    asset_type: str | None = None,
) -> tuple[list[Asset], int]:
    q = db.query(Asset).filter(Asset.project_id == pid, Asset.deleted_at.is_(None))
    if episode_id:
        q = q.filter(Asset.episode_id == episode_id)
    if character_id:
        q = q.filter(Asset.character_id == character_id)
    if scene_id:
        q = q.filter(Asset.scene_id == scene_id)
    if asset_type:
        q = q.filter(Asset.asset_type == asset_type)
    total = q.count()
    items = q.order_by(Asset.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def create_asset(db: Session, pid, payload: AssetCreate) -> Asset:
    a = Asset(project_id=pid, **payload.model_dump())
    db.add(a)
    db.flush()
    return a


def get_asset(db: Session, aid) -> Asset:
    return _get_or_404(db, Asset, aid, "Asset not found")


def update_asset(db: Session, a: Asset, payload: AssetUpdate) -> Asset:
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(a, k, v)
    db.flush()
    return a


def delete_asset(db: Session, a: Asset) -> None:
    from app.core.security import utcnow

    a.deleted_at = utcnow()
    db.flush()