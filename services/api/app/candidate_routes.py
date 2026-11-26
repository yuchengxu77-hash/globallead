from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select, update

from .auth import CurrentUser, Db
from .autonomous_models import WebsitePermission
from .autonomous_search import DISCOVERY_SOURCE
from .analysis_evidence import admitted_fetch, admitted_fixture_source, approved_public_source
from .candidate_relations import relationship
from .candidate_review_models import CandidateReview
from .search_jobs import get_job
from .saas_models import SaaSAudit
from .search_models import AssessmentEvidence, SearchCandidate, FetchSnapshot, CompanyEvidence, LeadAssessment
from .search_query_models import SearchQuery, SearchQueryCandidate
from .search_state import database_now, lock_job
from .security import require_write_header
from .website_rules import WEBSITE_TYPES

router = APIRouter(prefix="/search-jobs", tags=["Candidates"])
WebsiteType = Literal[*WEBSITE_TYPES]


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirmed", "rejected", "needs_review"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[^\x00]*$")] = ""
    potential_duplicate: bool = False


def _scope(db, user, job_id):
    get_job(job_id, user, db)
    return db.scalars(select(SearchCandidate).where(
        SearchCandidate.organization_id == user.organization_id, SearchCandidate.job_id == job_id,
    ).order_by(SearchCandidate.created_at, SearchCandidate.id)).all()


def _find(rows, candidate_id):
    candidate = next((row for row in rows if row.id == candidate_id), None)
    if candidate is None:
        raise HTTPException(404, "候选网站不存在")
    return candidate


def _reviews(db, org_id, job_id):
    return select(CandidateReview).where(
        CandidateReview.organization_id == org_id, CandidateReview.job_id == job_id,
    )


def _review_read(row):
    if row is None:
        return None
    return {"id": row.id, "decision": row.decision, "note": row.note, "reviewer_id": row.reviewer_id,
            "reviewed_at": row.created_at, "fixture": row.fixture, "potential_duplicate": row.potential_duplicate}


def _data(db, user, job_id, rows):
    latest = db.scalars(_reviews(db, user.organization_id, job_id).distinct(CandidateReview.candidate_id)
        .order_by(CandidateReview.candidate_id, CandidateReview.created_at.desc(), CandidateReview.id.desc())).all()
    reviews = {row.candidate_id: _review_read(row) for row in latest}
    links = db.execute(select(SearchQueryCandidate, SearchQuery.query_text).join(SearchQuery, (
        (SearchQuery.organization_id == SearchQueryCandidate.organization_id)
        & (SearchQuery.search_job_id == SearchQueryCandidate.job_id)
        & (SearchQuery.id == SearchQueryCandidate.query_id)
    )).where(
        SearchQueryCandidate.organization_id == user.organization_id, SearchQueryCandidate.job_id == job_id,
    ).order_by(SearchQuery.sequence, SearchQueryCandidate.rank)).all()
    sources = {}
    for link, query_text in links:
        sources.setdefault(link.candidate_id, []).append({
            "query_id": link.query_id, "query_text": query_text, "rank": link.rank,
            "normalized_url": link.normalized_url, "hits": link.source_hits or [],
        })

    return {row.id: {
        "id": row.id, "website_url": row.website_url, "normalized_host": row.normalized_host,
        "registrable_domain": row.registrable_domain, "company_name": row.company_name,
        "website_type": row.candidate_type, "source_type": row.source_type, "fixture": row.source_type == "fixture",
        "evaluated_at": row.evaluated_at, "assessment": row.identity_assessment,
        "identity_verified": row.source_type in ("deepseek_search", "catalog_seed") and row.review_status == "verified",
        "review": reviews.get(row.id), "sources": sources.get(row.id, []),
        "relationships": [
            {"candidate_id": other.id, "kind": kind}
            for other in rows if row.id != other.id and (kind := relationship(row, other))
        ],
    } for row in rows}


@router.get("/{job_id}/candidates")
def candidates(job_id: UUID, user: CurrentUser, db: Db, website_type: WebsiteType | None = None):
    rows = _scope(db, user, job_id)
    return [item for item in _data(db, user, job_id, rows).values()
            if website_type is None or item["website_type"] == website_type]


@router.get("/{job_id}/candidates/{candidate_id}")
def detail(job_id: UUID, candidate_id: UUID, user: CurrentUser, db: Db):
    rows = _scope(db, user, job_id)
    _find(rows, candidate_id)
    data = _data(db, user, job_id, rows)[candidate_id]
    data["review_history"] = [_review_read(row) for row in db.scalars(
        _reviews(db, user.organization_id, job_id).where(CandidateReview.candidate_id == candidate_id)
        .order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(50)
    )]
    return data


@router.post("/{job_id}/candidates/{candidate_id}/review", status_code=201,
             dependencies=[Depends(require_write_header)])
def review(job_id: UUID, candidate_id: UUID, body: ReviewInput, user: CurrentUser, db: Db):
    candidate = _find(_scope(db, user, job_id), candidate_id)
    if user.role != "admin":
        raise HTTPException(403, "仅组织管理员可审核候选")
    lock_job(db, user.organization_id, job_id)
    row = CandidateReview(
        organization_id=user.organization_id, job_id=job_id, candidate_id=candidate.id,
        reviewer_id=user.id, fixture=candidate.source_type == "fixture",
        created_at=database_now(db), **body.model_dump(),
    )
    db.add(row)
    if body.decision == "confirmed" and candidate.source_type in ("deepseek_search", "catalog_seed"):
        names = db.execute(select(CompanyEvidence.excerpt, FetchSnapshot.source_url).join(
            FetchSnapshot, FetchSnapshot.id == CompanyEvidence.snapshot_id,
        ).where(
            CompanyEvidence.organization_id == user.organization_id, CompanyEvidence.candidate_id == candidate.id,
            CompanyEvidence.field_name == "company_name_observed", CompanyEvidence.verification_status == "verified",
            approved_public_source(row.created_at), FetchSnapshot.retain_until > row.created_at,
        ).order_by(FetchSnapshot.fetched_at.desc(), FetchSnapshot.id)).all()
        if names and len({name for name, _ in names}) == 1:
            candidate.company_name = names[0][0][:160]
            candidate.candidate_type, candidate.review_status = "official_candidate", "verified"
    elif candidate.source_type in ("deepseek_search", "catalog_seed"):
        candidate.review_status = "rejected" if body.decision == "rejected" else "pending"
    if body.decision == "rejected":
        db.execute(update(LeadAssessment).where(
            LeadAssessment.organization_id == user.organization_id,
            LeadAssessment.candidate_id == candidate.id, LeadAssessment.invalidated_at.is_(None),
        ).values(invalidated_at=row.created_at, invalidation_reason="candidate_review_rejected"))
    db.commit()
    db.refresh(row)
    return _review_read(row)


class FieldReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["verified", "rejected"]


@router.post("/{job_id}/candidates/{candidate_id}/website-evidence/{evidence_id}",
             dependencies=[Depends(require_write_header)])
def review_evidence(job_id: UUID, candidate_id: UUID, evidence_id: UUID, body: FieldReviewInput,
                    user: CurrentUser, db: Db):
    if user.role != "admin":
        raise HTTPException(403, "仅组织管理员可审核字段")
    candidate = _find(_scope(db, user, job_id), candidate_id)
    lock_job(db, user.organization_id, job_id)
    now = database_now(db)
    evidence = db.scalar(select(CompanyEvidence).join(
        FetchSnapshot, FetchSnapshot.id == CompanyEvidence.snapshot_id,
    ).where(
        CompanyEvidence.id == evidence_id, CompanyEvidence.organization_id == user.organization_id,
        CompanyEvidence.candidate_id == candidate.id, approved_public_source(now),
        FetchSnapshot.retain_until > now,
    ).with_for_update(of=CompanyEvidence))
    if evidence is None:
        raise HTTPException(404, "有效的获准官网字段不存在")
    if evidence.verification_status != body.status:
        evidence.verification_status = body.status
        citing = select(AssessmentEvidence.assessment_id).where(
            AssessmentEvidence.organization_id == user.organization_id, AssessmentEvidence.evidence_id == evidence.id,
        )
        db.execute(update(LeadAssessment).where(
            LeadAssessment.organization_id == user.organization_id, LeadAssessment.id.in_(citing),
            LeadAssessment.invalidated_at.is_(None),
        ).values(invalidated_at=now, invalidation_reason="field_review_changed"))
        if evidence.field_name == "company_name_observed" and body.status == "rejected":
            candidate.review_status = "pending"
        db.add(SaaSAudit(
            organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
            action="company_evidence_reviewed", details={"id": str(evidence.id), "status": body.status},
        ))
        db.commit()
    return {"id": evidence_id, "verification_status": body.status}


@router.get("/{job_id}/candidates/{candidate_id}/website-evidence")
def website_evidence(job_id: UUID, candidate_id: UUID, user: CurrentUser, db: Db):
    candidate = _find(_scope(db, user, job_id), candidate_id)
    review = db.scalar(_reviews(db, user.organization_id, job_id)
        .where(CandidateReview.candidate_id == candidate.id)
        .order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1))
    if review and review.decision == "rejected":
        return {"status": "withheld", "reason": "review_rejected", "pages": []}
    summary = candidate.extraction_summary or {"status": "not_collected", "reason": "not_processed"}
    now = database_now(db)
    source = admitted_fixture_source(now) | (FetchSnapshot.source_type == DISCOVERY_SOURCE)
    if candidate.source_type in ("ted_notice", "qa_crawl_sandbox"):
        scopes = {permission.domain for permission in db.scalars(select(WebsitePermission).where(
            WebsitePermission.organization_id == user.organization_id, WebsitePermission.status == "approved",
            WebsitePermission.domain.in_(("ted.europa.eu", "api.ted.europa.eu", "books.toscrape.com")),
        )) if datetime.fromisoformat(permission.terms["expires_at"]) > now}
        if candidate.normalized_host in scopes:
            source = source | (FetchSnapshot.source_type.in_(("ted_notice_html", "qa_crawl_sandbox_html")) & admitted_fetch(now))
        if candidate.source_type == "ted_notice" and "api.ted.europa.eu" in scopes:
            source = source | (FetchSnapshot.source_type == "ted_notice_metadata")
    pages = db.scalars(select(FetchSnapshot).where(
        FetchSnapshot.organization_id == user.organization_id, FetchSnapshot.candidate_id == candidate.id,
        source,
        FetchSnapshot.retain_until > now,
    ).order_by(FetchSnapshot.created_at, FetchSnapshot.source_url)).all()
    ids = [page.id for page in pages]
    observations = db.scalars(select(CompanyEvidence).where(
        CompanyEvidence.organization_id == user.organization_id, CompanyEvidence.candidate_id == candidate.id,
        CompanyEvidence.snapshot_id.in_(ids), CompanyEvidence.verification_status != "rejected",
    ).order_by(CompanyEvidence.field_name, CompanyEvidence.id)).all() if ids else []
    by_page = {}
    for item in observations:
        by_page.setdefault(item.snapshot_id, []).append({
            "id": item.id, "field_name": item.field_name, "observed_value": item.excerpt,
            "source_excerpt": item.excerpt, "source_locator": item.source_locator,
            "verification_status": item.verification_status, "extracted_at": item.created_at,
        })
    if not pages and summary["status"] in ("success", "partial", "insufficient_evidence"):
        summary = {**summary, "status": "expired_or_removed"}
    elif candidate.extraction_summary is None and pages:
        summary = {"status": "discovery_only"} if all(
            page.source_type in (DISCOVERY_SOURCE, "ted_notice_metadata") for page in pages
        ) else {
            "status": "success" if by_page else "insufficient_evidence",
        }
    return {**summary, "pages": [{
        "id": page.id, "source_url": page.source_url, "source_type": page.source_type,
        "fetched_at": page.fetched_at, "retain_until": page.retain_until,
        "content_sha256": page.content_sha256, "extractor_version": page.extractor_version,
        "details": page.page_details, "evidence": by_page.get(page.id, []),
    } for page in pages]}
