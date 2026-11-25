from datetime import datetime, timedelta
from os import getenv
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select, update

from .auth import CurrentUser, Db
from .fetch_models import FetchAuthorization, FetchJob
from .fetch_state import FetchConflict, OPEN, enqueue, finish, org_approval
from .saas import lock_organization
from .saas_models import SaaSAudit
from .search_models import AssessmentEvidence, CompanyEvidence, FetchSnapshot, LeadAssessment, SearchCandidate
from .search_state import database_now
from .security import require_write_header

router = APIRouter(tags=["Approved test fetch"])
WRITE = [Depends(require_write_header)]
FIXTURE_HOST = "globallead-fixture.invalid"
AllowedField = Literal["page_heading_observed", "company_name_observed", "business_description_observed",
                       "business_activity_observed", "location_statement_observed", "product_category_observed",
                       "service_category_observed", "procurement_statement_observed"]


class AuthorizationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate_id: UUID
    purpose: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    basis: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    fields: Annotated[list[AllowedField], Field(min_length=1, max_length=8)]
    expires_at: AwareDatetime
    retain_until: AwareDatetime
    request_budget: Annotated[int, Field(strict=True, ge=2, le=15)] = 2
    byte_budget: Annotated[int, Field(strict=True, ge=1024, le=8388608)] = 262144


class ReviewInput(BaseModel):
    action: Literal["approve", "reject", "revoke"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class JobInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    authorization_id: UUID
    operation_id: UUID


def require_admin(user):
    if user.role != "admin":
        raise HTTPException(403, "administrator_required")


def enabled():
    if getenv("FETCH_APPROVED_TEST_ENABLED") != "true":
        raise HTTPException(503, "approved_test_disabled")


def audit(db, user, action, identity, reason=None):
    db.add(SaaSAudit(organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
                     action=action, details={"id": str(identity), "reason": reason}))


def authorization_view(row):
    return {key: getattr(row, key) for key in
            ("id", "candidate_id", "origin", "paths", "fields", "purpose", "basis", "status", "reviewer_id",
             "approved_at", "expires_at", "retain_until", "request_budget", "byte_budget")}


def job_view(row):
    return {key: getattr(row, key) for key in
            ("id", "candidate_id", "authorization_id", "status", "created_at", "finished_at", "error_code",
             "snapshot_id", "handed_off_at", "operation_id")}


@router.post("/fetch-authorizations", status_code=201, dependencies=WRITE)
def create_authorization(body: AuthorizationInput, user: CurrentUser, db: Db):
    require_admin(user)
    enabled()
    candidate = db.scalar(select(SearchCandidate).where(
        SearchCandidate.id == body.candidate_id, SearchCandidate.organization_id == user.organization_id,
    ))
    if not candidate:
        raise HTTPException(404, "candidate_not_found")
    url = urlsplit(candidate.website_url)
    if candidate.source_type != "fixture" or (url.scheme, url.netloc) != ("https", FIXTURE_HOST) or url.query:
        raise HTTPException(403, "approved_test_candidate_required")
    now = database_now(db)
    if not now < body.expires_at <= body.retain_until <= now + timedelta(days=30):
        raise HTTPException(422, "invalid_approval_period")
    row = FetchAuthorization(
        organization_id=user.organization_id, candidate_id=candidate.id, origin=f"https://{FIXTURE_HOST}",
        paths=[url.path or "/"], status="pending", **body.model_dump(exclude={"candidate_id"}),
    )
    db.add(row)
    db.flush()
    audit(db, user, "fetch_authorization_created", row.id, body.basis)
    result = authorization_view(row)
    db.commit()
    return result


@router.get("/fetch-authorizations/{identity}")
def read_authorization(identity: UUID, user: CurrentUser, db: Db):
    require_admin(user)
    row = org_approval(db, user.organization_id, identity)
    if row is None:
        raise HTTPException(404, "authorization_not_found")
    return authorization_view(row)


def invalidate_approval(db, row, now):
    jobs = list(db.scalars(select(FetchJob).where(
        FetchJob.authorization_id == row.id, FetchJob.organization_id == row.organization_id,
    ).with_for_update()))
    for job in jobs:
        if job.status in OPEN:
            finish(job, "outcome_unknown" if job.handed_off_at else "cancelled", now, "authorization_revoked")
    snapshots = [job.snapshot_id for job in jobs if job.snapshot_id]
    if snapshots:
        db.execute(update(FetchSnapshot).where(
            FetchSnapshot.organization_id == row.organization_id, FetchSnapshot.id.in_(snapshots),
        ).values(retain_until=now, page_details=None))
        evidence = db.execute(update(CompanyEvidence).where(
            CompanyEvidence.organization_id == row.organization_id, CompanyEvidence.snapshot_id.in_(snapshots),
        ).values(verification_status="rejected", excerpt="").returning(CompanyEvidence.id)).scalars().all()
        citing = select(AssessmentEvidence.assessment_id).where(
            AssessmentEvidence.organization_id == row.organization_id, AssessmentEvidence.evidence_id.in_(evidence),
        )
        db.execute(update(LeadAssessment).where(
            LeadAssessment.organization_id == row.organization_id, LeadAssessment.id.in_(citing),
            LeadAssessment.invalidated_at.is_(None),
        ).values(invalidated_at=now, invalidation_reason="fetch_authorization_revoked"))


@router.post("/fetch-authorizations/{identity}/review", dependencies=WRITE)
def review(identity: UUID, body: ReviewInput, user: CurrentUser, db: Db):
    require_admin(user)
    row = org_approval(db, user.organization_id, identity)
    if row is None:
        raise HTTPException(404, "authorization_not_found")
    now = database_now(db)
    if body.action == "revoke" and row.status == "approved":
        row.status = "revoked"
        invalidate_approval(db, row, now)
    elif body.action in ("approve", "reject") and row.status == "pending":
        if body.action == "approve":
            enabled()
            if row.expires_at <= now:
                raise HTTPException(409, "approval_expired")
            row.status, row.approved_at = "approved", now
        else:
            row.status = "rejected"
        row.reviewer_id = user.id
    else:
        raise HTTPException(409, "invalid_approval_transition")
    audit(db, user, "fetch_authorization_" + row.status, row.id, body.reason)
    result = authorization_view(row)
    db.commit()
    return result


@router.post("/fetch-jobs", status_code=202, dependencies=WRITE)
def submit(body: JobInput, user: CurrentUser, db: Db):
    require_admin(user)
    enabled()
    lock_organization(db, user.organization_id)
    approval = org_approval(db, user.organization_id, body.authorization_id)
    if approval is None:
        raise HTTPException(404, "authorization_not_found")
    try:
        job = enqueue(db, approval, body.operation_id, approval.origin + approval.paths[0])
    except FetchConflict as error:
        code = str(error)
        raise HTTPException(429 if code.endswith("exhausted") else 409, code) from error
    result = job_view(job)
    db.commit()
    return result


def scoped_job(db, org_id, identity):
    row = db.scalar(select(FetchJob).where(FetchJob.organization_id == org_id, FetchJob.id == identity))
    if row is None:
        raise HTTPException(404, "fetch_job_not_found")
    return row


@router.get("/fetch-jobs/{identity}")
def read_job(identity: UUID, user: CurrentUser, db: Db):
    require_admin(user)
    return job_view(scoped_job(db, user.organization_id, identity))


@router.post("/fetch-jobs/{identity}/cancel", dependencies=WRITE)
def cancel(identity: UUID, user: CurrentUser, db: Db):
    require_admin(user)
    job = scoped_job(db, user.organization_id, identity)
    db.refresh(job, with_for_update=True)
    if job.status in OPEN:
        finish(job, "outcome_unknown" if job.handed_off_at else "cancelled", database_now(db), "cancelled")
        audit(db, user, "fetch_job_cancelled", job.id)
    result = job_view(job)
    db.commit()
    return result
