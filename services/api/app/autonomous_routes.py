from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import UUID, uuid5
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, StringConstraints
from sqlalchemy import func, select

from .auth import CurrentUser, Db
from .autonomous_models import AcquisitionTask, WebsitePermission
from .autonomous_search import search_plan
from .deepseek import configuration
from .fetch_models import FetchAuthorization, FetchJob
from .fetch_routes import invalidate_approval
from .fetch_state import FIXTURE_ORIGIN, FetchConflict, enqueue, org_approval, public_collection_enabled
from .outreach_routes import deepseek_admin
from .sales_common import WRITE, admin
from .schemas import CompanyInput
from .search_models import SearchCandidate
from .search_state import database_now

router = APIRouter(prefix="/acquisition", tags=["Autonomous acquisition"])
SearchLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
CollectionPath = Annotated[str, StringConstraints(
    max_length=300, pattern=r"^/(?:[A-Za-z0-9._~-]+/)*[A-Za-z0-9._~-]*$",
)]
COLLECTION_FIELDS = [
    "page_heading_observed", "company_name_observed", "business_description_observed",
    "business_activity_observed", "location_statement_observed", "product_category_observed",
    "service_category_observed", "procurement_statement_observed",
]


class TaskInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    product: str = Field(min_length=2, max_length=120)
    markets: list[SearchLabel] = Field(min_length=1)
    buyer_types: list[SearchLabel] = Field(min_length=1)
    candidate_target: int | None = Field(default=None, ge=1)


def owned_task(db, user, identity, *, lock=False):
    statement = select(AcquisitionTask).where(
        AcquisitionTask.id == identity, AcquisitionTask.organization_id == user.organization_id,
    )
    row = db.scalar(statement.with_for_update() if lock else statement)
    if row is None:
        raise HTTPException(404, "任务不存在")
    return row


@router.post("/tasks", dependencies=WRITE, status_code=202)
def create_task(body: TaskInput, user: CurrentUser, db: Db):
    from .saas import enforce, lock_organization

    deepseek_admin(user)
    lock_organization(db, user.organization_id)
    enforce(db, user.organization_id, "search")
    if not configuration()["search_enabled"]:
        raise HTTPException(409, "DeepSeek 搜索尚未启用")
    existing = db.scalar(select(AcquisitionTask).where(
        AcquisitionTask.organization_id == user.organization_id,
        AcquisitionTask.request_id == body.request_id,
    ))
    request = body.model_dump(mode="json")
    if existing:
        if existing.request != request:
            raise HTTPException(409, "请求编号已用于其他任务")
        return existing
    row = AcquisitionTask(
        organization_id=user.organization_id, created_by=user.id, request_id=body.request_id,
        request=request, queries=search_plan(body.product, body.markets, body.buyer_types),
        candidates=[],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/tasks")
def list_tasks(user: CurrentUser, db: Db):
    return db.scalars(select(AcquisitionTask).where(
        AcquisitionTask.organization_id == user.organization_id,
    ).order_by(AcquisitionTask.created_at.desc()).limit(100)).all()


@router.get("/tasks/{identity}")
def read_task(identity: UUID, user: CurrentUser, db: Db):
    return owned_task(db, user, identity)


@router.get("/companies")
def discovered_companies(user: CurrentUser, db: Db, after: str = ""):
    candidates = SearchCandidate
    ranked = select(
        candidates.id, candidates.normalized_host.label("domain"),
        candidates.company_name, candidates.job_id, candidates.evaluated_at,
        func.count().over(partition_by=candidates.normalized_host).label("batches"),
        func.row_number().over(
            partition_by=candidates.normalized_host,
            order_by=(candidates.evaluated_at.desc().nulls_last(), candidates.id.desc()),
        ).label("latest"),
    ).where(
        candidates.organization_id == user.organization_id,
        candidates.source_type == "deepseek_search",
        candidates.normalized_host > after,
    ).subquery()
    rows = db.execute(select(
        ranked.c.id, ranked.c.domain, ranked.c.company_name, ranked.c.job_id,
        ranked.c.evaluated_at, ranked.c.batches,
    ).where(ranked.c.latest == 1).order_by(ranked.c.domain).limit(51)).mappings().all()
    return {"items": [dict(row) for row in rows[:50]], "next_after": rows[49]["domain"] if len(rows) > 50 else None}


@router.post("/tasks/{identity}/{action}", dependencies=WRITE)
def control_task(identity: UUID, action: str, user: CurrentUser, db: Db):
    row = owned_task(db, user, identity, lock=True)
    transitions = {
        "pause": {"queued": "paused", "running": "paused"},
        "resume": {"paused": "queued"},
        "cancel": {"queued": "cancelled", "running": "cancelled", "paused": "cancelled"},
    }
    target = transitions.get(action, {}).get(row.status)
    if target is None:
        raise HTTPException(409, "任务状态不支持此操作")
    if action == "resume":
        if any(query["status"] == "running" for query in row.queries):
            target = "running"
        elif not any(query["status"] == "pending" for query in row.queries):
            target = "needs_review"
    elif action == "cancel":
        row.queries = [
            {**query, "status": "cancelled"} if query["status"] == "pending" else query
            for query in row.queries
        ]
    row.status = target
    db.commit()
    db.refresh(row)
    return row


class PermissionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    domain: str
    status: str = Field(pattern="^(approved|rejected|pending)$")
    terms_url: HttpUrl
    usage_basis: str = Field(min_length=1, max_length=2000)
    expires_at: AwareDatetime
    website_url: HttpUrl | None = None
    allowed_paths: list[CollectionPath] = Field(default_factory=list, max_length=10)
    template_id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,80}$")


@router.get("/permissions")
def permissions(user: CurrentUser, db: Db):
    admin(user)
    rows = db.scalars(select(WebsitePermission).where(
        WebsitePermission.organization_id == user.organization_id,
    ).order_by(WebsitePermission.domain)).all()
    job_ids = [UUID(row.terms["fetch_job_id"]) for row in rows if row.terms.get("fetch_job_id")]
    jobs = {str(job.id): job for job in db.scalars(select(FetchJob).where(
        FetchJob.organization_id == user.organization_id, FetchJob.id.in_(job_ids),
    ))} if job_ids else {}
    return [{"domain": row.domain, "status": row.status, "terms": {
        **row.terms,
        **({"collection_status": job.status, "collection_error": job.error_code}
           if (job := jobs.get(row.terms.get("fetch_job_id"))) is not None else {}),
    }} for row in rows]


@router.post("/permissions", dependencies=WRITE)
def review_permission(body: PermissionInput, user: CurrentUser, db: Db):
    from .saas import lock_organization

    admin(user)
    lock_organization(db, user.organization_id)
    try:
        domain = CompanyInput.normalize_domain(body.domain)
    except ValueError:
        raise HTTPException(422, "域名无效") from None
    if not domain or body.expires_at.tzinfo is None or body.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(422, "请提供有效域名和未来的授权到期时间")
    origin = home_path = None
    if body.website_url is not None:
        url = urlsplit(str(body.website_url))
        origin = f"https://{url.netloc}"
        home_path = url.path or "/"
        if (url.scheme != "https" or url.port is not None or url.username is not None
                or url.query or url.fragment or url.hostname.removeprefix("www.") != domain
                or origin == FIXTURE_ORIGIN or home_path not in body.allowed_paths
                or any(segment in (".", "..") for path in body.allowed_paths for segment in path.split("/"))):
            raise HTTPException(422, "官网必须位于审核域名的 HTTPS 来源内，并明确列出获准路径")
    row = db.scalar(select(WebsitePermission).where(
        WebsitePermission.organization_id == user.organization_id, WebsitePermission.domain == domain,
    ))
    if row is None:
        row = WebsitePermission(organization_id=user.organization_id, domain=domain)
        db.add(row)
    prior = row.terms or {}
    terms = body.model_dump(mode="json", exclude={"domain", "status"})
    if (row.status == body.status and (body.status != "approved" or prior.get("fetch_job_id"))
            and all(prior.get(key) == value for key, value in terms.items())):
        return row
    now = database_now(db)
    if prior.get("authorization_id"):
        approval = org_approval(db, user.organization_id, UUID(prior["authorization_id"]))
        if approval is not None and approval.status == "approved":
            approval.status = "revoked"
            invalidate_approval(db, approval, now)
    row.reviewed_by = user.id
    row.status = body.status
    row.terms = dict(terms)
    if body.status == "approved":
        terms["collection_status"] = "pending_collection_scope"
        if origin and not public_collection_enabled():
            terms["collection_status"] = "public_collection_disabled"
        elif origin:
            candidate = db.scalar(select(SearchCandidate).where(
                SearchCandidate.organization_id == user.organization_id,
                SearchCandidate.normalized_host == domain, SearchCandidate.source_type == "deepseek_search",
            ).order_by(SearchCandidate.created_at.desc(), SearchCandidate.id.desc()).limit(1))
            terms["collection_status"] = "candidate_missing"
            if candidate is not None:
                approval = FetchAuthorization(
                    organization_id=user.organization_id, candidate_id=candidate.id,
                    origin=origin, paths=list(dict.fromkeys([home_path, *body.allowed_paths])),
                    fields=COLLECTION_FIELDS, purpose="企业官网公开业务资料采集",
                    basis=f"website_permission:{domain}"[:200], status="approved", reviewer_id=user.id,
                    approved_at=now, expires_at=body.expires_at, retain_until=body.expires_at,
                    request_budget=2 * (1 + min(3, len(set(body.allowed_paths)) - 1)), byte_budget=1_048_576,
                )
                db.add(approval)
                db.flush()
                terms["authorization_id"] = str(approval.id)
                try:
                    job = enqueue(db, approval, uuid5(approval.id, home_path), origin + home_path)
                    terms["collection_status"], terms["fetch_job_id"] = job.status, str(job.id)
                except FetchConflict as error:
                    terms["collection_status"] = str(error)
    row.terms = terms
    db.commit()
    db.refresh(row)
    return row
