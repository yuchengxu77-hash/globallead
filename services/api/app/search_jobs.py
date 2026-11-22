from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import func, select

from .auth import CurrentUser, Db
from .models import Organization
from .search_models import STAGES, TERMINAL_STATUSES, SearchCandidate, SearchJob, SearchStageRun
from .search_query_models import SearchQuery
from .search_state import (
    DAILY_LIMIT, OPEN_LIMIT, current_stage, database_now, finish_job, lock_job, queue_stage,
)
from .security import require_write_header

router = APIRouter(prefix="/search-jobs", tags=["Search jobs"])
JobStatus = Literal["queued", "running", "completed", "partial", "failed", "cancelled"]
Token = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Budget = Annotated[Decimal, Field(ge=0, le=100, max_digits=8, decimal_places=4)]
write = [Depends(require_write_header)]


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    request_id: UUID
    product_keyword: Annotated[str, StringConstraints(min_length=2, max_length=160)]
    target_countries: Annotated[list[Token], Field(min_length=1, max_length=10)]
    target_customer_types: Annotated[list[Token], Field(min_length=1, max_length=10)]
    budget_limit: Budget = Decimal("0")

    @field_validator("product_keyword", "target_countries", "target_customer_types")
    @classmethod
    def clean(cls, value):
        entries = [value] if isinstance(value, str) else value
        if any(any(ord(char) < 32 or ord(char) == 127 for char in entry) for entry in entries):
            raise ValueError("输入包含无效字符")
        return value if isinstance(value, str) else sorted(set(entries))


class SearchJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    product_keyword: str
    target_countries: list[str]
    target_customer_types: list[str]
    status: JobStatus
    current_stage: str
    progress: int
    budget_limit: Decimal
    estimated_cost: Decimal
    reserved_cost: Decimal
    actual_cost: Decimal
    external_call_count: int
    fixture_call_count: int
    error_summary: str | None
    cancel_requested: bool
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    execution_mode: Literal["fixture"] = "fixture"
    currency: Literal["USD"] = "USD"


class SearchJobPage(BaseModel):
    items: list["SearchJobHistoryItem"]
    total: int
    page: int
    page_size: int


class SearchJobHistoryItem(SearchJobRead):
    query_count: int
    candidate_count: int


class SearchQueryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    query_text: str
    normalized_query: str
    sequence: int
    target_country: str
    language: str
    customer_type: str
    generation_method: str
    generation_version: str
    provider: str
    provider_request_id: str | None
    status: str
    attempt_count: int
    result_count: int
    estimated_cost: Decimal
    actual_cost: Decimal
    error_code: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


@router.post("", status_code=202, response_model=SearchJobRead, dependencies=write)
def create_job(data: SearchRequest, user: CurrentUser, db: Db):
    org_id = user.organization_id
    # Serialize idempotency and quota decisions across all API replicas for this organization.
    db.scalars(select(Organization.id).where(Organization.id == org_id).with_for_update()).one()
    existing = db.scalar(select(SearchJob).where(
        SearchJob.organization_id == org_id, SearchJob.request_id == data.request_id,
    ))
    if existing:
        if any(getattr(existing, key) != value for key, value in data.model_dump().items()):
            raise HTTPException(409, "该 request_id 已关联其他请求参数")
        return existing

    from .saas import enforce
    enforce(db, org_id, "search", "search_jobs")
    now = database_now(db)
    utc_day = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    count = select(func.count()).select_from(SearchJob).where(SearchJob.organization_id == org_id)
    daily_count = db.scalar(count.where(
        SearchJob.created_at >= utc_day, SearchJob.created_at < utc_day + timedelta(days=1),
    ))
    open_count = db.scalar(count.where(SearchJob.status.in_(("queued", "running"))))
    if daily_count >= DAILY_LIMIT or open_count >= OPEN_LIMIT:
        raise HTTPException(429, "已达到组织搜索任务限额")

    job = SearchJob(organization_id=org_id, created_by=user.id, created_at=now, **data.model_dump())
    db.add(job)
    db.flush()
    stages = [SearchStageRun(organization_id=org_id, job_id=job.id, stage_name=name) for name in STAGES]
    db.add_all(stages)
    db.flush()
    queue_stage(db, stages[0], now)
    db.commit()
    db.refresh(job)
    return job


@router.get("", response_model=SearchJobPage)
def list_jobs(
    user: CurrentUser, db: Db, status: JobStatus | None = None,
    sort: Literal["newest", "oldest"] = "newest",
    page: int = Query(default=1, ge=1, le=1_000_000),
    page_size: int = Query(default=10, ge=1, le=100),
):
    filters = [SearchJob.organization_id == user.organization_id]
    if status is not None:
        filters.append(SearchJob.status == status)
    total = db.scalar(select(func.count()).select_from(SearchJob).where(*filters))
    order = (SearchJob.created_at.asc(), SearchJob.id.asc()) if sort == "oldest" else (
        SearchJob.created_at.desc(), SearchJob.id.desc(),
    )
    items = db.scalars(select(SearchJob).where(*filters)
        .order_by(*order)
        .offset((page - 1) * page_size).limit(page_size)).all()
    ids = [item.id for item in items]
    queries = dict(db.execute(select(SearchQuery.search_job_id, func.count()).where(
        SearchQuery.organization_id == user.organization_id, SearchQuery.search_job_id.in_(ids),
    ).group_by(SearchQuery.search_job_id)).all())
    candidates = dict(db.execute(select(SearchCandidate.job_id, func.count()).where(
        SearchCandidate.organization_id == user.organization_id, SearchCandidate.job_id.in_(ids),
    ).group_by(SearchCandidate.job_id)).all())
    return {"items": [SearchJobHistoryItem(
        **SearchJobRead.model_validate(item).model_dump(),
        query_count=queries.get(item.id, 0), candidate_count=candidates.get(item.id, 0),
    ) for item in items], "total": total, "page": page, "page_size": page_size}


@router.get("/{job_id}", response_model=SearchJobRead)
def get_job(job_id: UUID, user: CurrentUser, db: Db):
    job = db.scalar(select(SearchJob).where(
        SearchJob.id == job_id, SearchJob.organization_id == user.organization_id,
    ))
    if job is None:
        raise HTTPException(404, "搜索任务不存在")
    return job


@router.get("/{job_id}/queries", response_model=list[SearchQueryRead])
def list_queries(job_id: UUID, user: CurrentUser, db: Db):
    get_job(job_id, user, db)
    return db.scalars(select(SearchQuery).where(
        SearchQuery.organization_id == user.organization_id, SearchQuery.search_job_id == job_id,
    ).order_by(SearchQuery.sequence)).all()


@router.post("/{job_id}/cancel", response_model=SearchJobRead, dependencies=write)
def cancel_job(job_id: UUID, user: CurrentUser, db: Db):
    job = lock_job(db, user.organization_id, job_id)
    if job is None:
        raise HTTPException(404, "搜索任务不存在")
    if job.status not in TERMINAL_STATUSES:
        job.cancel_requested = True
        if current_stage(db, job).status != "running":
            finish_job(db, job, "cancelled", database_now(db))
        db.commit()
        db.refresh(job)
    return job
