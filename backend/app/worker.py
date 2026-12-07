import signal
from datetime import timedelta
from threading import Event

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import delete, func, select, update

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.base import utcnow
from app.db.models import CrawlJob, SystemSetting
from app.db.session import SessionLocal, insert_for
from app.services.crawl_service import run_crawl
from app.services.g2b_client import KST, G2BClient
from app.services.retry_service import run_retry_batch


class JobStopped(Exception):
    pass


def heartbeat():
    with SessionLocal.begin() as db:
        now = utcnow()
        stmt = insert_for(db.get_bind(), SystemSetting).values(
            key="worker_heartbeat", value=now.isoformat() + "Z"
        )
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["key"], set_={"value": stmt.excluded.value, "updated_at": now}
            )
        )


def enqueue(job_type):
    with SessionLocal.begin() as db:
        db.add(CrawlJob(job_type=job_type))


def reap_stale_jobs():
    with SessionLocal.begin() as db:
        db.execute(
            update(CrawlJob)
            .where(CrawlJob.status == "running")
            .values(
                status="failed", error_message="Interrupted by worker restart", finished_at=utcnow()
            )
        )


def prune_old_jobs(retention_days: int = 30, keep_recent: int = 200) -> int:
    """Delete terminal crawl jobs older than retention_days while preserving sync/batch pointers."""
    cutoff = utcnow() - timedelta(days=retention_days)
    with SessionLocal.begin() as db:
        preserve_ids = set()
        if keep_recent > 0:
            preserve_ids.update(
                db.scalars(select(CrawlJob.id).order_by(CrawlJob.id.desc()).limit(keep_recent))
            )
        last_sync_id = db.scalar(
            select(CrawlJob.id)
            .where(CrawlJob.status == "completed", CrawlJob.job_type != "retry")
            .order_by(CrawlJob.finished_at.desc(), CrawlJob.id.desc())
            .limit(1)
        )
        if last_sync_id is not None:
            preserve_ids.add(last_sync_id)
        last_batch_id = db.scalar(
            select(CrawlJob.id)
            .where(CrawlJob.job_type == "batch")
            .order_by(CrawlJob.id.desc())
            .limit(1)
        )
        if last_batch_id is not None:
            preserve_ids.add(last_batch_id)

        conditions = [
            CrawlJob.status.in_(("completed", "failed", "stopped")),
            func.coalesce(CrawlJob.finished_at, CrawlJob.created_at) < cutoff,
        ]
        if preserve_ids:
            conditions.append(CrawlJob.id.not_in(preserve_ids))
        deleted = db.execute(delete(CrawlJob).where(*conditions)).rowcount or 0
    if deleted > 0:
        get_logger("g2b.worker", "worker.log").info(
            "Pruned %d old crawl jobs (retention_days=%d)", deleted, retention_days
        )
    return deleted


def claim_job():
    with SessionLocal.begin() as db:
        job = db.scalar(
            select(CrawlJob)
            .filter_by(status="queued")
            .order_by(CrawlJob.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not job:
            return None
        result = db.execute(
            update(CrawlJob)
            .filter_by(id=job.id, status="queued")
            .values(status="running", started_at=utcnow())
        )
        return job.id if result.rowcount else None


def run_one():
    job_id = claim_job()
    if job_id is None:
        return False
    logger = get_logger("g2b.worker", "worker.log")

    def checkpoint(progress):
        with SessionLocal.begin() as db:
            changed = db.execute(
                update(CrawlJob)
                .filter_by(id=job_id, status="running", cancel_requested=False)
                .values(progress_json=dict(progress))
            )
            if not changed.rowcount:
                raise JobStopped()

    status, error, progress = "completed", None, None
    try:
        checkpoint({})
        with SessionLocal() as db, G2BClient() as api:
            job = db.get(CrawlJob, job_id)
            if job.job_type == "retry":
                progress = {"attempts": run_retry_batch(db, api, checkpoint=checkpoint)}
            else:
                progress = run_crawl(db, api, job.params_json, checkpoint)
    except JobStopped:
        status = "stopped"
    except Exception as exc:
        status, error = "failed", str(exc)[:2000]
        logger.exception("Job %d failed", job_id)
    with SessionLocal.begin() as db:
        job = db.scalar(select(CrawlJob).filter_by(id=job_id).with_for_update())
        if job.status != "running":
            return True
        job.status = "stopped" if job.cancel_requested and status == "completed" else status
        job.error_message = error
        job.finished_at = utcnow()
        if progress is not None:
            job.progress_json = progress
    logger.info("Job %d %s", job_id, job.status)
    return True


def main():
    stopping = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopping.set())
    logger = get_logger("g2b.worker", "worker.log")
    scheduler = BackgroundScheduler(timezone=KST)
    scheduler.add_job(heartbeat, "interval", seconds=10, max_instances=1, coalesce=True)
    if get_settings().ENABLE_SCHEDULER:
        scheduler.add_job(enqueue, "cron", hour="9,12,15,18,21", minute=0, args=["scheduled"])
        scheduler.add_job(enqueue, "cron", minute=30, args=["retry"])
        scheduler.add_job(prune_old_jobs, "cron", hour=4, minute=15)
    reap_stale_jobs()
    heartbeat()
    scheduler.start()
    try:
        while not stopping.is_set():
            try:
                run_one()
            except Exception:
                logger.exception("Job polling failed")
            stopping.wait(10)
    finally:
        scheduler.shutdown()


if __name__ == "__main__":
    main()
