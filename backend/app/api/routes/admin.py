from collections import deque
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB, Admin, require_admin
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import utcnow
from app.db.models import (
    BidParticipation,
    CrawlJob,
    KeywordGroup,
    SuccessfulBid,
    SystemSetting,
    User,
    UserSettings,
)
from app.db.session import insert_for
from app.schemas import fields
from app.schemas.admin import (
    BatchStart,
    ClearLog,
    CreateUser,
    LogType,
    Password,
    QueueCrawl,
    SystemOptions,
)
from app.schemas.auth import public_user
from app.services.bid_service import summary
from app.services.crawl_service import max_future_days
from app.services.g2b_client import KST
from app.services.keyword_service import copy_keywords

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


@router.get("/stats")
def stats(db: DB):
    heartbeat = db.get(SystemSetting, "worker_heartbeat")
    latest = db.scalar(select(CrawlJob).order_by(CrawlJob.id.desc()).limit(1))
    return summary(db) | {
        "totalUsers": db.scalar(select(func.count(User.id))),
        "totalSuccessful": db.scalar(select(func.count(SuccessfulBid.id))),
        "totalParticipations": db.scalar(select(func.count(BidParticipation.id))),
        "todaySuccessful": db.scalar(
            select(func.count(SuccessfulBid.id)).where(
                SuccessfulBid.openg_date == datetime.now(KST).date().isoformat()
            )
        ),
        "workerHeartbeat": heartbeat.value if heartbeat else None,
        "latestJob": fields(latest) if latest else None,
    }


@router.get("/version")
def version():
    return {"version": "2.0.0"}


@router.get("/logs")
def logs(type: LogType = "app", lines: int = Query(500, ge=-1, le=10000)):
    path = get_settings().LOG_DIR / f"{type}.log"
    if not path.exists():
        return {"content": ""}
    with path.open(encoding="utf-8", errors="replace") as reader:
        return {"content": reader.read() if lines == -1 else "".join(deque(reader, maxlen=lines))}


@router.post("/logs/clear")
def clear_log(data: ClearLog = ClearLog()):
    path = get_settings().LOG_DIR / f"{data.type}.log"
    path.write_text("", encoding="utf-8")
    return {"success": True}


@router.get("/users")
def users(db: DB):
    return [public_user(user) for user in db.scalars(select(User).order_by(User.id))]


@router.post("/users", status_code=201)
def create_user(data: CreateUser, db: DB):
    user = User(
        username=data.username,
        display_name=data.display_name or data.username,
        role=data.role,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    try:
        db.flush()
        db.add_all(
            [
                KeywordGroup(user_id=user.id, group_name="전체", is_active=True),
                UserSettings(user_id=user.id),
            ]
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Username already exists") from exc
    return public_user(user)


def target_user(db, user_id):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return user


@router.put("/users/{user_id}/password")
def password(user_id: int, data: Password, db: DB):
    target_user(db, user_id).password_hash = hash_password(data.password)
    db.commit()
    return {"success": True}


@router.post("/users/{user_id}/copy-keywords")
def copy_to_user(user_id: int, db: DB, admin: Admin):
    user = target_user(db, user_id)
    if user.id == admin.id:
        raise HTTPException(400, "Choose another user")
    targets = {
        group.group_name: group
        for group in db.scalars(select(KeywordGroup).filter_by(user_id=user.id))
    }
    count = 0
    for source in db.scalars(select(KeywordGroup).filter_by(user_id=admin.id)):
        target = targets.get(source.group_name)
        if not target:
            target = KeywordGroup(user_id=user.id, group_name=source.group_name, is_active=False)
            db.add(target)
            db.flush()
            targets[source.group_name] = target
        count += copy_keywords(db, source, target)
    db.commit()
    return {"copiedCount": count}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: DB):
    user = target_user(db, user_id)
    if user.username == "admin":
        raise HTTPException(400, "Cannot delete admin")
    db.delete(user)
    db.commit()
    return {"success": True}


@router.get("/settings")
def settings(db: DB):
    return {"max_future_days": max_future_days(db)}


@router.post("/settings")
def update_settings(data: SystemOptions, db: DB):
    stmt = insert_for(db.get_bind(), SystemSetting).values(
        key="max_future_days", value=str(data.max_future_days)
    )
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=["key"], set_={"value": stmt.excluded.value, "updated_at": utcnow()}
        )
    )
    db.commit()
    return data.model_dump()


@router.get("/jobs")
def jobs(db: DB, limit: int = Query(50, ge=1, le=200)):
    return [
        fields(row)
        for row in db.scalars(select(CrawlJob).order_by(CrawlJob.id.desc()).limit(limit))
    ]


def queue(db, user_id, kind, params):
    job = CrawlJob(created_by=user_id, job_type=kind, params_json=params)
    db.add(job)
    db.commit()
    return fields(job)


@router.post("/jobs/crawl", status_code=202)
def queue_crawl(db: DB, user: Admin, data: QueueCrawl = QueueCrawl()):
    params = (data.params or data).model_dump(mode="json", exclude={"params", "job_type"})
    return queue(db, user.id, data.job_type, params)


def worker_heartbeat_is_fresh(db, now):
    heartbeat = db.get(SystemSetting, "worker_heartbeat")
    if not heartbeat or not heartbeat.value:
        return False
    try:
        last_seen = datetime.fromisoformat(heartbeat.value)
    except ValueError:
        return False
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    age = now.replace(tzinfo=UTC) - last_seen
    return timedelta(0) <= age <= timedelta(seconds=60)


def stop(db, job):
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status in {"queued", "running"}:
        job.cancel_requested = True
        now = utcnow()
        if job.status == "queued" or not worker_heartbeat_is_fresh(db, now):
            job.status = "stopped"
            job.finished_at = now
        db.commit()
    return fields(job)


@router.post("/jobs/{job_id}/stop")
def stop_job(job_id: int, db: DB):
    return stop(db, db.scalar(select(CrawlJob).filter_by(id=job_id).with_for_update()))


def latest_batch(db, *, lock=False):
    stmt = select(CrawlJob).filter_by(job_type="batch").order_by(CrawlJob.id.desc()).limit(1)
    return db.scalar(stmt.with_for_update() if lock else stmt)


@router.post("/batch/start", status_code=202)
def start_batch(db: DB, user: Admin, data: BatchStart = BatchStart()):
    last = latest_batch(db, lock=True)
    if last and last.status in {"queued", "running"}:
        raise HTTPException(409, "A batch is already active")
    params = data.model_dump(mode="json", exclude={"resume"})
    if data.resume and last and last.progress_json.get("start_date"):
        params["start_date"] = max(params["start_date"] or "", last.progress_json["start_date"])
    return queue(db, user.id, "batch", params)


@router.get("/batch/status")
def batch_status(db: DB):
    job = latest_batch(db)
    return {
        "is_running": bool(job and job.status in {"queued", "running"}),
        "status": job.status if job else "idle",
        "progress": job.progress_json if job else {},
        "job": fields(job) if job else None,
    }


@router.post("/batch/stop")
def stop_batch(db: DB):
    return stop(db, latest_batch(db, lock=True))
