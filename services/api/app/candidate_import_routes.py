from hashlib import sha256
import json
import re
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from .analysis_evidence import BLOCKED, LOCATORS, approved_public_source, wikidata_source
from .auth import CurrentUser, Db
from .candidate_import_models import CandidateImport
from .candidate_review_models import CandidateReview
from .candidate_routes import _reviews
from .companies import lock_company_writes
from .models import Company
from .schemas import CompanyInput
from .search_jobs import get_job
from .search_models import CompanyEvidence, FetchSnapshot, SearchCandidate
from .search_state import database_now, lock_job
from .security import require_write_header

router = APIRouter(prefix="/search-jobs", tags=["Candidate imports"])
BASE = "/{job_id}/candidates/{candidate_id}"
IMPORT_FIELDS = ("company_name_observed", "location_statement_observed", "business_description_observed",
                 "product_category_observed", "service_category_observed", "business_activity_observed")


class ConfirmImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID
    confirmation: Literal[True]
    preview_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    link_company_id: UUID | None = None


def _candidate(db, org, job_id, candidate_id):
    row = db.scalar(select(SearchCandidate).where(
        SearchCandidate.organization_id == org, SearchCandidate.job_id == job_id, SearchCandidate.id == candidate_id,
    ))
    if row is None:
        raise HTTPException(404, "候选网站不存在")
    return row


def _allowed_host(website, url):
    try:
        return (urlsplit(url).scheme in ("http", "https")
                and CompanyInput.normalize_domain(website) == CompanyInput.normalize_domain(url))
    except ValueError:
        return False


def _preview(db, user, candidate, *, lock=False):
    org = user.organization_id
    fixture = candidate.source_type == "fixture"
    open_data = candidate.source_type == "wikidata"
    public = candidate.source_type in ("deepseek_search", "catalog_seed")
    now = database_now(db)
    review = db.scalar(_reviews(db, org, candidate.job_id).where(CandidateReview.candidate_id == candidate.id)
                       .order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1))
    query = select(FetchSnapshot).where(
        FetchSnapshot.organization_id == org, FetchSnapshot.candidate_id == candidate.id,
        FetchSnapshot.retain_until > now, FetchSnapshot.ingest_key.is_not(None),
        approved_public_source(now) if public else wikidata_source() if open_data else (
            (FetchSnapshot.source_type == ("fixture_html" if fixture else "authorized_html"))
            & (FetchSnapshot.permission_basis == ("bundled_fixture_license" if fixture else "crm_import_authorized"))
        ),
    ).order_by(FetchSnapshot.id)
    pages = {page.id: page for page in db.scalars(query.with_for_update() if lock else query)
             if (page.page_details or {}).get("status") in ("success", "partial")
             and re.fullmatch(r"[a-f0-9]{64}", page.content_sha256)
             and (open_data or _allowed_host(candidate.website_url, page.source_url))} if (
                 public or candidate.source_type in ("fixture", "authorized", "wikidata")
             ) else {}
    query = select(CompanyEvidence).where(
        CompanyEvidence.organization_id == org, CompanyEvidence.candidate_id == candidate.id,
        CompanyEvidence.snapshot_id.in_(pages), CompanyEvidence.field_name.in_(IMPORT_FIELDS),
        CompanyEvidence.source_locator.in_(LOCATORS),
        CompanyEvidence.verification_status.in_(("observed", "verified")),
    ).order_by(CompanyEvidence.id)
    refs = []
    if not review or review.decision != "rejected":
        items = db.scalars(query.with_for_update() if lock else query).all()
        now = database_now(db)
        for item in items:
            page = pages[item.snapshot_id]
            excerpt = item.excerpt.strip()
            if public and item.verification_status != "verified":
                continue
            if page.retain_until <= now or not excerpt or len(excerpt) > 500 or BLOCKED.search(excerpt):
                continue
            refs.append({"id": str(item.id), "field": item.field_name, "excerpt": excerpt,
                         "status": item.verification_status, "url": page.source_url, "hash": page.content_sha256,
                         "snapshot_id": str(page.id), "retain_until": page.retain_until.isoformat()})
    names = {ref["excerpt"] for ref in refs if ref["field"] == "company_name_observed"}
    name = next(iter(names)) if len(names) == 1 else None
    try:
        domain = CompanyInput.normalize_domain(candidate.website_url)
        fields = CompanyInput(name=name, domain=domain, **({"country": "DE"} if open_data else {})).model_dump() if name else None
    except (ValidationError, ValueError):
        fields, domain = None, None
    same_url = select(SearchCandidate.company_id).where(
        SearchCandidate.organization_id == org, SearchCandidate.website_url == candidate.website_url,
        SearchCandidate.company_id.is_not(None),
    )
    criteria = [Company.id.in_(same_url)]
    if domain:
        criteria.append(Company.domain.in_({domain, candidate.registrable_domain or domain}))
    if name:
        criteria.append(func.lower(Company.name) == name.lower())
    duplicates = [{"id": str(row.id), "name": row.name, "domain": row.domain} for row in db.scalars(
        select(Company).where(Company.organization_id == org, or_(*criteria)).order_by(Company.id)
    )]
    reasons = []
    if fixture:
        reasons.append("fixture_only")
    elif (candidate.source_type not in ("authorized", "wikidata") and not public) or not pages:
        reasons.append("source_unapproved_or_expired")
    if not review or review.decision != "confirmed" or candidate.candidate_type != "official_candidate":
        reasons.append("review_required")
    elif public and candidate.review_status != "verified":
        reasons.append("review_required")
    if fields is None or not domain or (not fixture and (
        urlsplit(candidate.website_url).scheme not in ("https", "http")
        or domain.endswith((".invalid", ".test", ".example", ".localhost"))
    )):
        reasons.append("required_evidence_missing")
    if user.role != "admin":
        reasons.append("permission_required")
    if candidate.company_id:
        reasons.append("already_imported")
    data = {"fixture": fixture, "eligible": not reasons, "reasons": reasons, "duplicates": duplicates,
            "fields": fields, "evidence": refs, "website": candidate.website_url,
            "source_permission": "fixture" if fixture else "wikidata_cc0" if open_data and pages else "authorized" if pages else "unavailable",
            "review_id": str(review.id) if review else None, "company_id": candidate.company_id}
    data["preview_hash"] = sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
    return data


def _history(row):
    return {"operation_id": row.operation_id, "company_id": row.company_id, "actor_id": row.actor_id,
            "created_at": row.created_at, "record": row.record}


@router.get(BASE + "/import-preview")
def preview(job_id: UUID, candidate_id: UUID, user: CurrentUser, db: Db):
    get_job(job_id, user, db)
    candidate = _candidate(db, user.organization_id, job_id, candidate_id)
    data = _preview(db, user, candidate)
    previous = db.scalar(select(CandidateImport).where(
        CandidateImport.organization_id == user.organization_id, CandidateImport.candidate_id == candidate_id,
    ))
    return {**data, "history": _history(previous) if previous else None}


@router.post(BASE + "/import", dependencies=[Depends(require_write_header)])
def confirm(job_id: UUID, candidate_id: UUID, body: ConfirmImport, user: CurrentUser, db: Db):
    org = user.organization_id
    if user.role != "admin":
        raise HTTPException(403, {"code": "permission_required"})
    lock_company_writes(db, org)
    if lock_job(db, org, job_id) is None:
        raise HTTPException(404, "搜索任务不存在")
    candidate = _candidate(db, org, job_id, candidate_id)
    existing = db.scalar(select(CandidateImport).where(
        CandidateImport.organization_id == org, CandidateImport.operation_id == body.operation_id,
    ))
    if existing:
        if (existing.candidate_id != candidate_id or existing.actor_id != user.id
                or existing.record["request"] != body.model_dump(mode="json")):
            raise HTTPException(409, {"code": "operation_conflict"})
        return _history(existing)
    prior = db.scalar(select(CandidateImport.id).where(
        CandidateImport.organization_id == org, CandidateImport.candidate_id == candidate_id,
    ))
    if prior:
        raise HTTPException(409, {"code": "already_imported"})
    preview_data = _preview(db, user, candidate, lock=True)
    if not preview_data["eligible"]:
        raise HTTPException(409, {"code": "import_blocked", "reasons": preview_data["reasons"]})
    if preview_data["preview_hash"] != body.preview_hash:
        raise HTTPException(409, {"code": "preview_changed"})
    duplicates = {row["id"] for row in preview_data["duplicates"]}
    if duplicates or body.link_company_id:
        if str(body.link_company_id) not in duplicates:
            raise HTTPException(409, {"code": "duplicate_decision_required"})
        company = db.scalar(select(Company).where(
            Company.organization_id == org, Company.id == body.link_company_id,
        ).with_for_update())
        if company is None:
            raise HTTPException(409, {"code": "preview_changed"})
    else:
        from .saas import enforce
        enforce(db, org, "crm", "companies")
        company = Company(organization_id=org, **preview_data["fields"])
        db.add(company)
    try:
        db.flush()
        candidate.company_id = company.id
        source = {key: preview_data[key] for key in ("website", "source_permission", "review_id", "preview_hash")}
        source["evidence"] = [{key: value for key, value in ref.items() if key != "excerpt"}
                              for ref in preview_data["evidence"]]
        audit = CandidateImport(
            organization_id=org, candidate_id=candidate_id, company_id=company.id,
            actor_id=user.id, operation_id=body.operation_id,
            record={"action": "linked" if body.link_company_id else "created", "company_id": str(company.id),
                    "request": body.model_dump(mode="json"), "source": source},
        )
        db.add(audit)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, {"code": "import_conflict"}) from None
    return _history(audit)
