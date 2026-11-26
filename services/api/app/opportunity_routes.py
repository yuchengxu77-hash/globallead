from datetime import timedelta
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, and_, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session, aliased

from .analysis_evidence import LOCATORS, approved_public_source
from .auth import CurrentUser, Db
from .autonomous_models import WebsitePermission
from .companies import lock_company_writes
from .fetch_models import FetchAuthorization, FetchJob
from .fetch_state import OPEN, FetchConflict, enqueue, public_collection_enabled
from .models import User
from .opportunity_models import OpportunityAlert as Alert, OpportunityWatch as Watch
from .sales_common import WRITE
from .search_models import CompanyEvidence as Evidence, FetchSnapshot as Snapshot, SearchCandidate, SearchJob
from .search_state import database_now

router = APIRouter(prefix="/opportunities", tags=["Opportunities"])


class WatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    keyword: str = Field(min_length=2, max_length=160, pattern=r"^[^\x00]+$")
    sources: set[Literal["ted", "website"]] = Field(min_length=1, max_length=2)


def owned_watches(user):
    return select(Watch).where(Watch.organization_id == user.organization_id, Watch.user_id == user.id)


def watch_data(row):
    return {"id": row.id, "keyword": row.keyword, "sources": row.sources, "next_run": row.next_run}


@router.get("/watches")
def watches(user: CurrentUser, db: Db):
    return [watch_data(row) for row in db.scalars(owned_watches(user).order_by(Watch.created_at))]


@router.post("/watches", dependencies=WRITE, status_code=201)
def add_watch(body: WatchInput, user: CurrentUser, db: Db):
    lock_company_writes(db, user.organization_id)
    current = db.scalars(owned_watches(user)).all()
    sources = sorted(body.sources)
    for row in current:
        if row.keyword.casefold() == body.keyword.casefold() and row.sources == sources:
            return watch_data(row)
    if len(current) >= 25:
        raise HTTPException(429, "Watch limit reached")
    row = Watch(organization_id=user.organization_id, user_id=user.id, keyword=body.keyword,
                sources=sources, next_run=database_now(db))
    db.add(row)
    db.commit()
    return watch_data(row)


@router.delete("/watches/{watch_id}", dependencies=WRITE, status_code=204)
def remove_watch(watch_id: UUID, user: CurrentUser, db: Db):
    row = db.scalar(owned_watches(user).where(Watch.id == watch_id))
    if row is None:
        raise HTTPException(404, "Watch not found")
    db.delete(row)
    db.commit()


def ted_notice(now):
    active = select(WebsitePermission.id).where(
        WebsitePermission.organization_id == Snapshot.organization_id,
        WebsitePermission.domain == "api.ted.europa.eu", WebsitePermission.status == "approved",
        cast(WebsitePermission.terms["expires_at"].as_string(), DateTime(timezone=True)) > now,
    ).correlate(Snapshot).exists()
    return and_(Snapshot.source_type == "ted_notice_metadata",
                Snapshot.permission_basis == "ted_public_procurement_reuse",
                Evidence.field_name == "ted_notice-title", Evidence.source_locator == "ted_search.notice-title",
                Snapshot.source_url.like("https://ted.europa.eu/en/notice/%/html"), active)


def website_notice(now):
    return and_(approved_public_source(now), Evidence.verification_status.in_(("observed", "verified")),
                Evidence.field_name == "procurement_statement_observed", Evidence.source_locator.in_(LOCATORS))


def evidence_join(statement):
    return statement.join(Snapshot, (Snapshot.id == Evidence.snapshot_id)
                          & (Snapshot.organization_id == Evidence.organization_id)
                          & (Snapshot.candidate_id == Evidence.candidate_id))


def run_watch(engine, *, refresh_remote=False):
    with Session(engine) as db, db.begin():
        now = database_now(db)
        row = db.scalar(select(Watch).where(Watch.next_run <= now).order_by(Watch.next_run, Watch.id)
                        .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False
        predicates = {"ted": ted_notice(now), "website": website_notice(now)}
        discriminator = case((Snapshot.source_type == "ted_notice_metadata", literal("")),
                             else_=func.lower(Evidence.excerpt))
        fingerprint = func.md5(func.concat(Snapshot.source_type, "|", Snapshot.source_url, "|", discriminator))
        existing = select(Alert.id).where(
            Alert.organization_id == row.organization_id, Alert.watch_id == row.id,
            Alert.fingerprint == fingerprint,
        ).correlate(Evidence, Snapshot).exists()
        candidates = db.execute(evidence_join(select(Evidence.id, Evidence.candidate_id, fingerprint.label("fingerprint")))
            .where(Evidence.organization_id == row.organization_id, Snapshot.retain_until > now,
                   Snapshot.fetched_at >= row.created_at,
                   Evidence.verification_status.in_(("observed", "verified")),
                   Evidence.excerpt.icontains(row.keyword, autoescape=True), ~existing,
                   or_(*(predicates[source] for source in row.sources)))
            .distinct(fingerprint).order_by(fingerprint, Evidence.id).limit(100)).all()
        db.add_all(Alert(organization_id=row.organization_id, watch_id=row.id, candidate_id=hit.candidate_id,
                         evidence_id=hit.id, fingerprint=hit.fingerprint) for hit in candidates)
        row.next_run = now + timedelta(minutes=1 if len(candidates) == 100 else 15)
        org, owner, sources, keyword = row.organization_id, row.user_id, row.sources, row.keyword
    if refresh_remote and "website" in sources and public_collection_enabled():
        refresh_website(engine, org, keyword, now)
    if refresh_remote and "ted" in sources:
        refresh_ted(engine, org, owner, now)
    return bool(candidates)


def refresh_website(engine, org, keyword, now):
    with Session(engine) as db, db.begin():
        newer = aliased(FetchJob)
        recently_fetched = select(newer.id).where(
            newer.organization_id == org, newer.candidate_id == FetchJob.candidate_id, newer.url == FetchJob.url,
            or_(newer.status.in_(OPEN), newer.created_at >= now - timedelta(days=7)),
        ).correlate(FetchJob).exists()
        relevant = select(Evidence.id).where(
            Evidence.organization_id == org, Evidence.candidate_id == FetchJob.candidate_id,
            Evidence.snapshot_id == FetchJob.snapshot_id, Evidence.field_name == "procurement_statement_observed",
            Evidence.verification_status.in_(("observed", "verified")),
            Evidence.excerpt.icontains(keyword, autoescape=True),
        ).correlate(FetchJob).exists()
        hit = db.execute(select(FetchAuthorization, FetchJob.url).join(
            FetchJob, (FetchJob.organization_id == FetchAuthorization.organization_id)
            & (FetchJob.authorization_id == FetchAuthorization.id)
        ).join(SearchCandidate, (SearchCandidate.organization_id == FetchJob.organization_id)
               & (SearchCandidate.id == FetchJob.candidate_id)).where(
            FetchAuthorization.organization_id == org, FetchAuthorization.status == "approved",
            FetchAuthorization.expires_at > now, FetchAuthorization.retain_until > now,
            FetchAuthorization.basis.like("website_permission:%"),
            FetchJob.status == "completed", SearchCandidate.source_type == "deepseek_search",
            relevant, ~recently_fetched,
        ).order_by(FetchJob.finished_at.desc(), FetchJob.id).limit(1)).first()
        if hit is None:
            return
        approval, url = hit
        try:
            enqueue(db, approval, uuid5(approval.id, f"weekly-refresh:{now.date()}:{url}"), url)
        except FetchConflict:
            return


def refresh_ted(engine, org, owner, now):
    from .autonomous_routes import ProcurementSearchInput, ted_search

    with Session(engine) as db:
        user = db.get(User, owner)
        if user is None or user.organization_id != org or not user.active or user.role != "admin":
            return
        recent = db.scalar(select(SearchJob.id).where(
            SearchJob.organization_id == org, SearchJob.product_keyword == "TED 德国汽车零部件 · 1",
            SearchJob.created_at >= now - timedelta(hours=12),
        ).limit(1))
        if recent:
            return
        window = int(now.timestamp()) // (12 * 3600)
        try:
            ted_search(ProcurementSearchInput(request_id=uuid5(NAMESPACE_URL, f"ted:{org}:{window}")), user, db)
        except HTTPException:
            return


def alert_query(user, db):
    now = database_now(db)
    return evidence_join(select(Alert, Evidence, Snapshot).join(Watch, (Watch.id == Alert.watch_id)
        & (Watch.organization_id == Alert.organization_id)).join(Evidence, (Evidence.id == Alert.evidence_id)
        & (Evidence.organization_id == Alert.organization_id) & (Evidence.candidate_id == Alert.candidate_id))).where(
        Alert.organization_id == user.organization_id, Watch.user_id == user.id, Snapshot.retain_until > now,
        Evidence.verification_status.in_(("observed", "verified")), or_(ted_notice(now), website_notice(now)),
    )


@router.get("/alerts")
def alerts(user: CurrentUser, db: Db):
    return [{"id": row.id, "source": "ted" if page.source_type == "ted_notice_metadata" else "website",
             "excerpt": evidence.excerpt, "source_url": page.source_url, "fetched_at": page.fetched_at,
             "read_at": row.read_at} for row, evidence, page in db.execute(
        alert_query(user, db).order_by(Alert.created_at.desc(), Alert.id).limit(50))]


@router.post("/alerts/{alert_id}/read", dependencies=WRITE, status_code=204)
def read(alert_id: UUID, user: CurrentUser, db: Db):
    row = db.scalar(alert_query(user, db).where(Alert.id == alert_id))
    if row is None:
        raise HTTPException(404, "Alert not found")
    if row.read_at is None:
        row.read_at = database_now(db)
        db.commit()
