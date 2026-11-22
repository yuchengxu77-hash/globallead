import os
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .search_models import SearchJob, SearchOutbox, SearchStageRun
from .search_query_models import SearchQuery

DAILY_LIMIT = int(os.getenv("SEARCH_DAILY_LIMIT", "50"))
OPEN_LIMIT = int(os.getenv("SEARCH_OPEN_LIMIT", "10"))
RUNNING_LIMIT = int(os.getenv("SEARCH_RUNNING_LIMIT", "2"))
if min(DAILY_LIMIT, OPEN_LIMIT, RUNNING_LIMIT) < 1:
    raise ValueError("Search limits must be positive")


def database_now(db: Session):
    return db.scalar(select(func.clock_timestamp()))


def lock_job(db: Session, organization_id: UUID, job_id: UUID):
    return db.scalar(select(SearchJob).where(
        SearchJob.organization_id == organization_id, SearchJob.id == job_id,
    ).with_for_update())


def job_stages(job: SearchJob):
    return select(SearchStageRun).where(
        SearchStageRun.organization_id == job.organization_id, SearchStageRun.job_id == job.id,
    )


def current_stage(db: Session, job: SearchJob) -> SearchStageRun:
    return db.scalars(job_stages(job).where(SearchStageRun.stage_name == job.current_stage)).one()


def job_outbox(job: SearchJob):
    return update(SearchOutbox).where(
        SearchOutbox.organization_id == job.organization_id,
        SearchOutbox.job_id == job.id, SearchOutbox.active.is_(True),
    )


def finish_job(db: Session, job: SearchJob, status: str, now, error: str | None = None):
    job.status = status
    job.completed_at = now
    job.error_summary = error
    db.execute(job_outbox(job).values(active=False))
    if status != "completed":
        db.execute(update(SearchQuery).where(
            SearchQuery.organization_id == job.organization_id, SearchQuery.search_job_id == job.id,
            SearchQuery.status.in_(("pending", "running", "retry_wait")),
        ).values(status="cancelled", completed_at=now))
        db.execute(update(SearchStageRun).where(
            SearchStageRun.organization_id == job.organization_id,
            SearchStageRun.job_id == job.id, SearchStageRun.status.in_(("pending", "retry_wait")),
        ).values(status="cancelled", finished_at=now, next_retry_at=None))


def queue_stage(db: Session, stage: SearchStageRun, now):
    outbox = db.scalar(select(SearchOutbox).where(
        SearchOutbox.organization_id == stage.organization_id,
        SearchOutbox.job_id == stage.job_id, SearchOutbox.stage_id == stage.id,
    ))
    if outbox:
        outbox.active = True
        outbox.failure_count = 0
        outbox.last_error = None
        outbox.next_dispatch_at = now
    else:
        db.add(SearchOutbox(
            organization_id=stage.organization_id, job_id=stage.job_id,
            stage_id=stage.id, next_dispatch_at=now,
        ))
