from datetime import datetime, timezone
from hashlib import sha256
import json
from time import perf_counter
from urllib.error import URLError
from urllib.parse import urlsplit
from uuid import UUID, uuid5
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, StringConstraints
from sqlalchemy import func, select

from .auth import CurrentUser, Db
from .autonomous_models import AcquisitionTask, WebsitePermission
from .autonomous_search import acquisition_plan, contains_product, product_terms
from .catalog_routes import MatchInput, match as catalog_match
from .deepseek import configuration
from .fetch_models import FetchAuthorization, FetchJob
from .fetch_routes import invalidate_approval
from .fetch_state import FIXTURE_ORIGIN, FetchConflict, enqueue, org_approval, public_collection_enabled
from .outreach_routes import deepseek_admin
from .procurement_source import NOTICE_HOST, NOTICE_ORIGIN, NOTICE_PATH, search_notices
from .sales_common import WRITE, admin
from .schemas import CompanyInput
from .search_models import CompanyEvidence, FetchSnapshot, SearchCandidate, SearchJob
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
    product: str = Field(min_length=2, max_length=120, pattern=r"^[^\x00]+$")
    markets: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80,
                                                  pattern=r"^[^\x00]+$")]] = Field(min_length=1, max_length=8)
    buyer_types: list[SearchLabel] = Field(min_length=1, max_length=8)
    candidate_target: int | None = Field(default=None, ge=1)
    mode: Literal["database", "online"] = "database"
    company_ids: list[UUID] = Field(default_factory=list, max_length=100)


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

    started = perf_counter()
    if body.mode == "online":
        deepseek_admin(user)
    else:
        admin(user)
    lock_organization(db, user.organization_id)
    if body.mode == "online":
        enforce(db, user.organization_id, "search")
    if body.mode == "online" and not configuration()["search_enabled"]:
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
    markets = list(dict.fromkeys(body.markets))
    market_aliases = {"de": "DE", "germany": "DE", "deutschland": "DE", "德国": "DE"}
    markets = list(dict.fromkeys(market_aliases.get(market.casefold(), market) for market in markets))
    local = {}
    for market in markets:
        for result in catalog_match(MatchInput(product=body.product, country=market, include_applications=True,
                                              ids=body.company_ids), user, db):
            local[str(result["id"])] = {
                "id": str(result["id"]), "name": result["name"], "summary": result["summary"],
                "classification": result["acquisition_classification"],
                "purchase_record_ids": result["purchase_record_ids"],
                "website_purchase_evidence": result["website_purchase_evidence"],
                "identity_status": result["identity_status"], "evidence_layers": result["evidence_layers"],
            }
    now = database_now(db)
    notices = []
    if "DE" in markets:
        try:
            scope = current_scope(db, user.organization_id, "api.ted.europa.eu", now)
        except HTTPException:
            scope = None
        if scope and "/v3/notices/search" in scope.terms.get("allowed_paths", []):
            rows = db.execute(select(SearchCandidate.identity_assessment, FetchSnapshot.source_url, SearchCandidate.job_id).join(
                FetchSnapshot, (FetchSnapshot.candidate_id == SearchCandidate.id)
                & (FetchSnapshot.organization_id == SearchCandidate.organization_id),
            ).where(SearchCandidate.organization_id == user.organization_id,
                    FetchSnapshot.source_type == "ted_notice_metadata",
                    FetchSnapshot.permission_basis == "ted_public_procurement_reuse",
                    FetchSnapshot.retain_until > now,
            ).order_by(FetchSnapshot.fetched_at.desc()).limit(250))
            seen = set()
            terms = product_terms(body.product)
            for assessment, url, job_id in rows:
                notice = (assessment or {}).get("notice", {})
                title = " ".join(notice.get("notice-title", []))
                if url not in seen and contains_product(title, terms):
                    seen.add(url)
                    notices.append({"job_id": str(job_id), "notice_id": notice["publication-number"]})
    plan = acquisition_plan(body.product, markets, body.buyer_types) if body.mode == "online" else []
    enough = body.candidate_target is not None and sum(
        row["classification"] == "verified_buyer" for row in local.values()
    ) >= body.candidate_target
    if enough:
        for query in plan:
            query.update(status="skipped", error_code="local_verified_target_reached")
    preflight = {"key": "local-evidence", "kind": "local_evidence", "status": "completed",
                 "query": "企业库、授权贸易记录与已保存采购公告", "companies": list(local.values()),
                 "notices": notices}
    if body.mode == "database":
        preflight.update(search_cost_cny="0", cost_status="local_only",
                         acceptance_blockers=[] if local else ["no_authorized_matching_companies"])
        preflight["metrics"] = {
            "database_hits": len(local), "bounded_to": 100 * len(markets),
            "valid_enterprises": sum(row["identity_status"] == "confirmed" for row in local.values()),
            "high_potential": sum(row["classification"] == "high_potential" for row in local.values()),
            "verified_buyers": sum(row["classification"] == "verified_buyer" for row in local.values()),
            "human_accuracy": None, "recall": None, "search_calls": 0,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2), "cost_cny": "0",
            "cost_per_valid_enterprise_cny": "0" if any(
                row["identity_status"] == "confirmed" for row in local.values()) else None,
        }
    row = AcquisitionTask(
        organization_id=user.organization_id, created_by=user.id, request_id=body.request_id,
        request=request, queries=[preflight, *plan],
        status="needs_review" if enough or not plan else "queued",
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
    allowed_patterns: list[Literal["/catalogue/*", "/en/notice/*/html", "/de/notice/*/html"]] = Field(default_factory=list)


class ProcurementSearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    page: int = Field(default=1, ge=1, le=200)


def current_scope(db, organization_id, domain, now):
    permission = db.scalar(select(WebsitePermission).where(
        WebsitePermission.organization_id == organization_id, WebsitePermission.domain == domain,
        WebsitePermission.status == "approved",
    ))
    if permission is None or datetime.fromisoformat(permission.terms["expires_at"]) <= now:
        raise HTTPException(409, "公开来源许可未批准或已到期")
    return permission


@router.post("/procurement/ted/search", dependencies=WRITE)
def ted_search(body: ProcurementSearchInput, user: CurrentUser, db: Db):
    from .saas import enforce, lock_organization

    admin(user)
    lock_organization(db, user.organization_id)
    enforce(db, user.organization_id, "search")
    now = database_now(db)
    scope = current_scope(db, user.organization_id, "api.ted.europa.eu", now)
    if "/v3/notices/search" not in scope.terms.get("allowed_paths", []):
        raise HTTPException(409, "TED Search API 路径尚未审核")
    existing = db.scalar(select(SearchJob).where(
        SearchJob.organization_id == user.organization_id, SearchJob.request_id == body.request_id,
    ))
    product = f"TED 德国汽车零部件 · {body.page}"
    if existing:
        if existing.product_keyword != product:
            raise HTTPException(409, "请求编号已用于其他任务")
        count = db.scalar(select(func.count()).select_from(SearchCandidate).where(
            SearchCandidate.organization_id == user.organization_id, SearchCandidate.job_id == existing.id,
        ))
        return {"job_id": existing.id, "count": count, "reused": True}
    try:
        notices, total = search_notices(body.page)
    except (URLError, TimeoutError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(503, "TED 公告搜索暂时不可用") from error
    job = SearchJob(
        organization_id=user.organization_id, created_by=user.id, request_id=body.request_id,
        product_keyword=product, target_countries=["DE"], target_customer_types=[],
        status="completed" if notices else "partial", current_stage="result_processing", progress=100,
        budget_limit=0, external_call_count=1, started_at=now, completed_at=database_now(db),
    )
    db.add(job)
    db.flush()
    company_names = set()
    for notice in notices:
        winners = notice["winner-name"]
        company_names.update(winners)
        row = SearchCandidate(
            organization_id=user.organization_id, job_id=job.id, website_url=notice["url"], normalized_host=NOTICE_HOST,
            candidate_type="unknown", source_type="ted_notice", company_name=winners[0] if len(winners) == 1 else None,
            evaluated_at=now, identity_assessment={"explanation": "TED 采购公告及法人中标候选，待核验", "notice": notice},
        )
        db.add(row)
        db.flush()
        digest = sha256(json.dumps(notice, sort_keys=True).encode()).hexdigest()
        snapshot = FetchSnapshot(
            organization_id=user.organization_id, candidate_id=row.id, source_url=notice["url"],
            source_type="ted_notice_metadata", permission_basis="ted_public_procurement_reuse",
            fetched_at=now, retain_until=datetime.fromisoformat(scope.terms["expires_at"]),
            content_sha256=digest, extractor_version="ted-search-v3", ingest_key=digest,
            page_details={"status": "discovery_only", "page_type": "procurement_notice", "language": "de"},
        )
        db.add(snapshot)
        db.flush()
        for field, sources in notice.items():
            if field != "url":
                db.add_all(CompanyEvidence(
                    organization_id=user.organization_id, candidate_id=row.id, snapshot_id=snapshot.id,
                    field_name="ted_" + field, excerpt=value, source_locator="ted_search." + field,
                    verification_status="observed",
                ) for value in (sources if isinstance(sources, list) else [sources]))
    identity = job.id
    db.commit()
    return {"job_id": identity, "count": len(notices), "total": total, "unique_legal_names": len(company_names)}


@router.post("/procurement/ted/{candidate_id}/collect", dependencies=WRITE)
def collect_ted_notice(candidate_id: UUID, user: CurrentUser, db: Db):
    from .saas import lock_organization

    admin(user)
    if not public_collection_enabled():
        raise HTTPException(503, "公开网站采集尚未开启")
    lock_organization(db, user.organization_id)
    now = database_now(db)
    scope = current_scope(db, user.organization_id, NOTICE_HOST, now)
    candidate = db.scalar(select(SearchCandidate).where(
        SearchCandidate.organization_id == user.organization_id, SearchCandidate.id == candidate_id,
        SearchCandidate.source_type == "ted_notice",
    ))
    if candidate is None:
        raise HTTPException(404, "TED 公告不存在")
    path = urlsplit(candidate.website_url).path
    if (not NOTICE_PATH.fullmatch(path) or candidate.website_url != NOTICE_ORIGIN + path
            or f"/{path.split('/')[1]}/notice/*/html" not in scope.terms.get("allowed_patterns", [])):
        raise HTTPException(409, "TED 公告路径超出许可范围")
    approval = db.scalar(select(FetchAuthorization).where(
        FetchAuthorization.organization_id == user.organization_id, FetchAuthorization.candidate_id == candidate.id,
        FetchAuthorization.origin == NOTICE_ORIGIN, FetchAuthorization.status == "approved",
        FetchAuthorization.expires_at > now,
    ).limit(1))
    if approval is None:
        expiry = datetime.fromisoformat(scope.terms["expires_at"])
        approval = FetchAuthorization(
            organization_id=user.organization_id, candidate_id=candidate.id, origin=NOTICE_ORIGIN,
            paths=[path], fields=["page_heading_observed"], purpose="TED 采购公告公开字段验证",
            basis="website_permission:ted.europa.eu", status="approved", reviewer_id=scope.reviewed_by,
            approved_at=now, expires_at=expiry, retain_until=expiry, request_budget=2, byte_budget=262144,
        )
        db.add(approval)
        db.flush()
    try:
        job = enqueue(db, approval, uuid5(approval.id, path), candidate.website_url)
    except FetchConflict as error:
        raise HTTPException(409, str(error)) from error
    result = {"id": job.id, "status": job.status}
    db.commit()
    return result


@router.post("/sandbox/books/collect", dependencies=WRITE)
def collect_book_sandbox(user: CurrentUser, db: Db):
    from .saas import lock_organization

    admin(user)
    if not public_collection_enabled():
        raise HTTPException(503, "公开网站采集尚未开启")
    lock_organization(db, user.organization_id)
    now = database_now(db)
    domain = "books.toscrape.com"
    origin = "https://" + domain
    scope = current_scope(db, user.organization_id, domain, now)
    if "/" not in scope.terms.get("allowed_paths", []) or "/catalogue/*" not in scope.terms.get("allowed_patterns", []):
        raise HTTPException(409, "沙盒首页和目录路径尚未审核")
    candidate_id = uuid5(scope.id, "books-candidate")
    candidate = db.get(SearchCandidate, candidate_id)
    if candidate is None:
        search = SearchJob(
            organization_id=user.organization_id, created_by=user.id, request_id=uuid5(scope.id, "books-job"),
            product_keyword="Books to Scrape · QA 沙盒", target_countries=[], target_customer_types=[],
            status="partial", current_stage="result_processing", progress=100, budget_limit=0,
            started_at=now, completed_at=now,
        )
        db.add(search)
        db.flush()
        candidate = SearchCandidate(
            id=candidate_id, organization_id=user.organization_id, job_id=search.id, website_url=origin + "/",
            normalized_host=domain, candidate_type="unknown", source_type="qa_crawl_sandbox",
            evaluated_at=now, identity_assessment={"explanation": "Books to Scrape QA 沙盒数据"},
        )
        db.add(candidate)
        db.flush()
    approval = db.scalar(select(FetchAuthorization).where(
        FetchAuthorization.organization_id == user.organization_id, FetchAuthorization.candidate_id == candidate.id,
        FetchAuthorization.status == "approved", FetchAuthorization.expires_at > now,
    ).limit(1))
    if approval is None:
        expiry = datetime.fromisoformat(scope.terms["expires_at"])
        approval = FetchAuthorization(
            organization_id=user.organization_id, candidate_id=candidate.id, origin=origin,
            paths=["/", "/catalogue/page-2.html"], fields=["sandbox_book_name"],
            purpose="公开图书 QA 沙盒采集", basis="website_permission:books.toscrape.com",
            status="approved", reviewer_id=scope.reviewed_by, approved_at=now,
            expires_at=expiry, retain_until=expiry, request_budget=4, byte_budget=524288,
        )
        db.add(approval)
        db.flush()
    try:
        queued = enqueue(db, approval, uuid5(approval.id, "/"), origin + "/")
    except FetchConflict as error:
        raise HTTPException(409, str(error)) from error
    result = {"id": queued.id, "status": queued.status, "job_id": candidate.job_id, "candidate_id": candidate.id}
    db.commit()
    return result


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
    supported = {"books.toscrape.com": {"/catalogue/*"},
                 "ted.europa.eu": {"/en/notice/*/html", "/de/notice/*/html"}}
    if set(body.allowed_patterns) - supported.get(domain, set()):
        raise HTTPException(422, "此域名不支持所选公开数据路径")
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
                SearchCandidate.normalized_host == domain, SearchCandidate.source_type.in_(("deepseek_search", "catalog_seed")),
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
