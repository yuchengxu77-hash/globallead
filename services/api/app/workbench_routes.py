from collections import defaultdict
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from .analysis_evidence import EvidenceBundle, EvidenceBundleBuilder
from .analysis_provider import AnalysisInput
from .auth import CurrentUser, Db
from .candidate_routes import WebsiteType, _data, _scope
from .search_jobs import get_job
from .search_models import AssessmentEvidence, LeadAssessment, STAGES, SearchJob, SearchStageRun
from .search_query_models import SearchQuery

router = APIRouter(prefix="/search-jobs", tags=["Workbench"])


def result_rows(db, user, job, rows):
    data = _data(db, user, job.id, rows)
    ids = list(data)
    reviews = {key: value["review"] for key, value in data.items()}
    bundles = EvidenceBundleBuilder().build_many(db, user.organization_id, rows, reviews)
    versions = db.scalars(select(LeadAssessment).where(
        LeadAssessment.organization_id == user.organization_id,
        LeadAssessment.candidate_id.in_(ids), LeadAssessment.provider == "mock",
    ).distinct(LeadAssessment.candidate_id).order_by(
        LeadAssessment.candidate_id, LeadAssessment.created_at.desc(), LeadAssessment.id.desc(),
    )).all()
    latest = {version.candidate_id: version for version in versions}
    refs = defaultdict(set)
    for assessment, evidence in db.execute(select(
        AssessmentEvidence.assessment_id, AssessmentEvidence.evidence_id,
    ).where(AssessmentEvidence.organization_id == user.organization_id,
            AssessmentEvidence.assessment_id.in_([row.id for row in versions]))):
        refs[assessment].add(evidence)

    for row in rows:
        item = data[row.id]
        bundle = bundles.get(row.id, EvidenceBundle(user.organization_id, row.id, ()))
        version = latest.get(row.id)
        status = version.analysis_status if version else "not_analyzed"
        if version:
            request = AnalysisInput(bundle, job.product_keyword, tuple(job.target_countries),
                                    tuple(job.target_customer_types))
            if version.invalidated_at or request.digest(version.model_version) != version.input_hash or (
                status == "completed" and refs[version.id] != {ref.evidence_id for ref in bundle.items}
            ):
                status = "invalidated"
        inference = version.inference if status == "completed" else {}
        extraction = (row.extraction_summary or {}).get("status", "not_collected")
        if (item["review"] or {}).get("decision") == "rejected":
            extraction = "withheld"
        elif not bundle.items and extraction in ("success", "partial"):
            extraction = "no_valid_evidence"
        item.update(
            discovered_at=row.created_at, extraction_status=extraction,
            analysis_status=status, match_score=version.total_score if status == "completed" else None,
            product_match=inference.get("product_match"),
            customer_types=[value["type"] for value in inference.get("company_types", [])],
            has_evidence=bool(bundle.items), company_id=row.company_id,
        )
    return list(data.values())


@router.get("/{job_id}/workbench")
def workbench(
    job_id: UUID, user: CurrentUser, db: Db,
    website_type: WebsiteType | None = None,
    review: Literal["pending", "confirmed", "rejected", "needs_review"] | None = None,
    analysis: Literal["not_analyzed", "completed", "failed", "needs_review", "invalidated",
                      "insufficient_evidence"] | None = None,
    has_evidence: bool | None = None, duplicate: bool | None = None,
    product_match: Literal["high", "medium", "low", "unknown"] | None = None,
    customer_type: Literal["manufacturer", "distributor", "importer", "wholesaler", "retailer",
                           "service_provider", "trading_company", "other", "unknown"] | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    min_identity: int | None = Query(default=None, ge=0, le=100),
    sort: Literal["score", "identity", "discovered", "reviewed"] = "discovered",
    page: int = Query(default=1, ge=1, le=100000),
    page_size: int = Query(default=10, ge=1, le=50),
):
    job = get_job(job_id, user, db)
    rows = result_rows(db, user, job, _scope(db, user, job_id))
    states = dict(db.execute(select(SearchJob.status, func.count()).where(
        SearchJob.organization_id == user.organization_id,
    ).group_by(SearchJob.status)).all())
    stages = db.scalars(select(SearchStageRun).where(
        SearchStageRun.organization_id == user.organization_id, SearchStageRun.job_id == job_id,
    )).all()
    stages.sort(key=lambda stage: STAGES.index(stage.stage_name))
    summary = {
        "job_count": sum(states.values()), "completed_jobs": states.get("completed", 0),
        "partial_jobs": states.get("partial", 0), "candidate_count": len(rows),
        "query_count": db.scalar(select(func.count()).select_from(SearchQuery).where(
            SearchQuery.organization_id == user.organization_id, SearchQuery.search_job_id == job_id,
        )),
        "pending_review": sum((item["review"] or {}).get("decision") in (None, "needs_review") for item in rows),
        "with_evidence": sum(item["has_evidence"] for item in rows),
        "valid_analysis": sum(item["analysis_status"] == "completed" for item in rows),
        "imported": len({item["company_id"] for item in rows if item["company_id"]}),
    }

    def identity(item):
        return (item["assessment"] or {}).get("confidence_score")

    matching = [
        item for item in rows
        if (website_type is None or item["website_type"] == website_type)
        and (review is None or (item["review"] or {}).get("decision", "pending") == review)
        and (analysis is None or item["analysis_status"] == analysis)
        and (has_evidence is None or item["has_evidence"] == has_evidence)
        and (duplicate is None or bool(item["relationships"] or (item["review"] or {}).get("potential_duplicate")) == duplicate)
        and (product_match is None or item["product_match"] == product_match)
        and (customer_type is None or customer_type in item["customer_types"])
        and (min_score is None or (item["match_score"] is not None and item["match_score"] >= min_score))
        and (min_identity is None or (identity(item) is not None and identity(item) >= min_identity))
    ]
    fields = {
        "score": lambda item: item["match_score"], "identity": identity,
        "discovered": lambda item: item["discovered_at"],
        "reviewed": lambda item: (item["review"] or {}).get("reviewed_at"),
    }
    rank = fields[sort]
    matching.sort(key=lambda item: (rank(item) is not None, rank(item), item["id"]), reverse=True)
    offset = (page - 1) * page_size
    return {"items": matching[offset:offset + page_size], "total": len(matching),
            "page": page, "page_size": page_size, "summary": summary,
            "stages": [{"name": stage.stage_name, "status": stage.status, "error": stage.error_code}
                       for stage in stages]}
