"""Durable fetch delivery state. A committed handoff is never automatically replayed."""
from datetime import datetime, timedelta
from os import getenv
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import func, select

from .candidate_review_models import CandidateReview
from .autonomous_models import WebsitePermission
from .fetch_models import FetchAuthorization, FetchJob
from .saas import decision, lock_organization, month_bounds, subscription
from .saas_models import PlanVersion
from .search_models import SearchCandidate
from .search_state import database_now, lock_job

OPEN = ("queued", "leased", "running")
LEASE_DURATION = timedelta(seconds=30)
FIXTURE_ORIGIN = "https://globallead-fixture.invalid"


def public_collection_enabled():
    return getenv("FETCH_APPROVED_PUBLIC_ENABLED") == "true"


class FetchConflict(Exception):
    pass


def approval_valid(approval, now):
    return approval is not None and approval.status == "approved" and min(
        approval.expires_at, approval.retain_until
    ) > now


def org_approval(db, org_id, approval_id):
    return db.scalar(select(FetchAuthorization).where(
        FetchAuthorization.id == approval_id, FetchAuthorization.organization_id == org_id,
    ).with_for_update())


def finish(job, status, now, code=None):
    job.status, job.finished_at, job.error_code = status, now, code
    job.lease_token = job.lease_until = None


def eligible_candidate(db, approval):
    candidate = db.scalar(select(SearchCandidate).where(
        SearchCandidate.organization_id == approval.organization_id,
        SearchCandidate.id == approval.candidate_id,
    ))
    if candidate is None:
        return None
    if approval.origin == FIXTURE_ORIGIN:
        if candidate.source_type != "fixture":
            return None
    else:
        host = urlsplit(approval.origin).hostname
        if (not public_collection_enabled() or not host or host.removeprefix("www.") != candidate.normalized_host
                or candidate.source_type not in ("deepseek_search", "catalog_seed", "ted_notice", "qa_crawl_sandbox")):
            return None
        if candidate.source_type == "catalog_seed":
            # Catalog identity does not grant website collection permission.
            from .catalog_routes import Entry, visible
            from types import SimpleNamespace
            from uuid import UUID
            locator = (candidate.identity_assessment or {}).get("catalog_id")
            if not locator or db.scalar(visible(SimpleNamespace(organization_id=approval.organization_id)).where(
                Entry.id == UUID(locator), Entry.domain == host.removeprefix("www."))) is None:
                return None
            scope = db.scalar(select(WebsitePermission).where(
                WebsitePermission.organization_id == approval.organization_id,
                WebsitePermission.domain == host.removeprefix("www."), WebsitePermission.status == "approved"))
            if scope is None or datetime.fromisoformat(scope.terms["expires_at"]) <= database_now(db):
                return None
            if not set(approval.paths) <= set(scope.terms.get("allowed_paths", [])):
                return None
        if candidate.source_type in ("ted_notice", "qa_crawl_sandbox"):
            scoped = db.scalar(select(WebsitePermission).where(
                WebsitePermission.organization_id == approval.organization_id,
                WebsitePermission.domain == host, WebsitePermission.status == "approved",
            ))
            if (scoped is None or datetime.fromisoformat(scoped.terms["expires_at"]) <= database_now(db)
                    or (candidate.source_type == "ted_notice" and host != "ted.europa.eu")
                    or (candidate.source_type == "qa_crawl_sandbox" and host != "books.toscrape.com")):
                return None
            patterns = scoped.terms.get("allowed_patterns", [])
            if candidate.source_type == "ted_notice" and any(
                f"/{path.split('/')[1]}/notice/*/html" not in patterns for path in approval.paths
            ):
                return None
            if candidate.source_type == "qa_crawl_sandbox" and (
                "/catalogue/*" not in patterns or "/" not in scoped.terms.get("allowed_paths", [])
            ):
                return None
    search = lock_job(db, approval.organization_id, candidate.job_id)
    if search is None or search.cancel_requested or search.status == "cancelled":
        return None
    review = db.scalar(select(CandidateReview.decision).where(
        CandidateReview.organization_id == approval.organization_id,
        CandidateReview.candidate_id == candidate.id,
    ).order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1))
    return None if review == "rejected" else candidate


def enqueue(db, approval, operation_id, url):
    lock_organization(db, approval.organization_id)
    db.refresh(approval, with_for_update=True)
    previous = db.scalar(select(FetchJob).where(
        FetchJob.organization_id == approval.organization_id, FetchJob.operation_id == operation_id,
    ))
    if previous is not None:
        if previous.authorization_id != approval.id or previous.url != url:
            raise FetchConflict("idempotency_conflict")
        return previous
    now = database_now(db)
    if not approval_valid(approval, now):
        raise FetchConflict("approval_inactive")
    if eligible_candidate(db, approval) is None:
        raise FetchConflict("candidate_ineligible")
    if decision(db, approval.organization_id, "search"):
        raise FetchConflict("feature_unavailable")
    # Each approved test run reserves two requests (robots and page) and its bounded byte cap.
    request_limit, byte_limit = 2, min(approval.byte_budget, 262144)
    counted = FetchJob.status.in_(OPEN) | FetchJob.handed_off_at.is_not(None)
    requests, size = db.execute(select(
        func.coalesce(func.sum(FetchJob.request_limit), 0),
        func.coalesce(func.sum(FetchJob.byte_limit), 0),
    ).where(FetchJob.authorization_id == approval.id, counted)).one()
    org_requests = db.scalar(select(func.coalesce(func.sum(FetchJob.request_limit), 0)).where(
        FetchJob.organization_id == approval.organization_id, counted,
        FetchJob.created_at >= now - timedelta(days=1),
    ))
    if requests + request_limit > approval.request_budget or size + byte_limit > approval.byte_budget:
        raise FetchConflict("authorization_budget_exhausted")
    if org_requests + request_limit > 20:
        raise FetchConflict("organization_budget_exhausted")
    current = subscription(db, approval.organization_id)
    if current is not None:
        plan = db.get(PlanVersion, current.plan_id)
        search_cap = plan.terms["limits"].get("search_jobs")
        if search_cap is not None:
            start, end = month_bounds(now)
            monthly = db.scalar(select(func.coalesce(func.sum(FetchJob.request_limit), 0)).where(
                FetchJob.organization_id == approval.organization_id, counted,
                FetchJob.created_at >= start, FetchJob.created_at < end,
            ))
            if monthly + request_limit > 2 * search_cap:
                raise FetchConflict("plan_fetch_quota_exhausted")
    job = FetchJob(organization_id=approval.organization_id, candidate_id=approval.candidate_id,
                   authorization_id=approval.id, operation_id=operation_id, url=url, status="queued",
                   request_limit=request_limit, byte_limit=byte_limit)
    db.add(job)
    db.flush()
    return job


def lease(db):
    db.execute(select(func.pg_advisory_xact_lock(74100621)))
    now = database_now(db)
    # Keep approved-test traffic bounded even with multiple dispatchers.
    active = FetchJob.status.in_(("leased", "running"))
    if db.scalar(select(func.count()).select_from(FetchJob).where(active)) >= 2:
        return None
    occupied = select(FetchAuthorization.origin).join(
        FetchJob, FetchJob.authorization_id == FetchAuthorization.id,
    ).where(active | (FetchJob.handed_off_at > now - timedelta(seconds=1)))
    row = db.scalar(select(FetchJob).join(FetchAuthorization, FetchJob.authorization_id == FetchAuthorization.id)
                    .where(FetchJob.status == "queued", FetchAuthorization.origin.not_in(occupied))
                    .order_by(FetchJob.created_at, FetchJob.id)
                    .with_for_update(of=FetchJob, skip_locked=True).limit(1))
    if row is not None:
        row.status = "leased"
        row.lease_token = uuid4()
        row.lease_until = now + LEASE_DURATION
    return row


def lock_delivery(db, identity, token, state):
    row = db.get(FetchJob, identity)
    if row is None:
        raise FetchConflict("lease_invalid")
    # Every operation needing both locks takes authorization before job.
    approval = org_approval(db, row.organization_id, row.authorization_id)
    db.refresh(row, with_for_update=True)
    now = database_now(db)
    if row.lease_token != token or row.status != state or row.lease_until <= now:
        raise FetchConflict("lease_invalid")
    return row, approval, now


def handoff(db, identity, token):
    row, approval, now = lock_delivery(db, identity, token, "leased")
    if (not approval_valid(approval, now) or decision(db, row.organization_id, "search")
            or eligible_candidate(db, approval) is None):
        finish(row, "blocked", now, "eligibility_changed")
        return None
    row.status = "running"
    row.handed_off_at = now
    return row, approval


def recover(db):
    now = database_now(db)
    rows = db.scalars(select(FetchJob).where(
        FetchJob.status.in_(("leased", "running")), FetchJob.lease_until <= now,
    ).with_for_update(skip_locked=True))
    for row in rows:
        if row.status == "leased":
            row.status = "queued"
            row.lease_token = row.lease_until = None
        else:
            finish(row, "outcome_unknown", now, "delivery_result_unknown")
