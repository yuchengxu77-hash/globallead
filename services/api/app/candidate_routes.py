from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select, update

from .auth import CurrentUser, Db
from .analysis_evidence import admitted_fixture_source
from .candidate_relations import relationship
from .candidate_review_models import CandidateReview
from .search_jobs import get_job
from .search_models import SearchCandidate, FetchSnapshot, CompanyEvidence, LeadAssessment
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
        "identity_verified": False, "review": reviews.get(row.id), "sources": sources.get(row.id, []),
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
    if body.decision == "rejected":
        db.execute(update(LeadAssessment).where(
            LeadAssessment.organization_id == user.organization_id,
            LeadAssessment.candidate_id == candidate.id, LeadAssessment.invalidated_at.is_(None),
        ).values(invalidated_at=row.created_at, invalidation_reason="candidate_review_rejected"))
    db.commit()
    db.refresh(row)
    return _review_read(row)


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
    pages = db.scalars(select(FetchSnapshot).where(
        FetchSnapshot.organization_id == user.organization_id, FetchSnapshot.candidate_id == candidate.id,
        admitted_fixture_source(now), FetchSnapshot.retain_until > now,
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
        summary = {"status": "success" if by_page else "insufficient_evidence"}
    return {**summary, "pages": [{
        "id": page.id, "source_url": page.source_url, "source_type": page.source_type,
        "fetched_at": page.fetched_at, "retain_until": page.retain_until,
        "content_sha256": page.content_sha256, "extractor_version": page.extractor_version,
        "details": page.page_details, "evidence": by_page.get(page.id, []),
    } for page in pages]}
