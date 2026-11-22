from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select

from .analysis_evidence import EvidenceBundleBuilder
from .analysis_feedback_models import AnalysisFeedback
from .analysis_provider import AnalysisInput
from .auth import CurrentUser, Db
from .candidate_routes import _find, _scope
from .search_jobs import get_job
from .search_models import AssessmentEvidence, LeadAssessment
from .search_state import database_now, lock_job
from .security import require_write_header

router = APIRouter(prefix="/search-jobs", tags=["Analysis"])
BASE = "/{job_id}/candidates/{candidate_id}/analysis"


class FeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirm_type", "reject_type", "match_accurate", "match_inaccurate",
                      "insufficient_reason", "false_positive", "false_negative"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[^\x00]*$")] = ""


def _records(candidate):
    return select(LeadAssessment).where(
        LeadAssessment.organization_id == candidate.organization_id,
        LeadAssessment.candidate_id == candidate.id, LeadAssessment.provider == "mock",
    )


def _version(row):
    return {"id": row.id, "provider": row.provider, "model_name": row.model_name,
            "model_version": row.model_version, "prompt_version": row.prompt_version,
            "rule_version": row.rules_version, "input_hash": row.input_hash,
            "analysis_status": row.analysis_status, "created_at": row.created_at,
            "invalidated_at": row.invalidated_at, "invalidation_reason": row.invalidation_reason}


def _feedback(row):
    return {"id": row.id, "decision": row.decision, "note": row.note, "reviewer_id": row.reviewer_id,
            "created_at": row.created_at}


def _request_bundle(db, job, candidate, *, lock=False):
    return AnalysisInput(EvidenceBundleBuilder().build(db, candidate, lock=lock),
                         job.product_keyword, tuple(job.target_countries), tuple(job.target_customer_types))


def _valid_report(row, request):
    return row.invalidated_at is None and request.digest(row.model_version) == row.input_hash


def _has_complete_links(db, row, request):
    refs = set(db.scalars(select(AssessmentEvidence.evidence_id).where(
        AssessmentEvidence.organization_id == row.organization_id,
        AssessmentEvidence.candidate_id == row.candidate_id, AssessmentEvidence.assessment_id == row.id,
    )))
    return refs == {item.evidence_id for item in request.bundle.items}


@router.get(BASE)
def get_analysis(job_id: UUID, candidate_id: UUID, user: CurrentUser, db: Db):
    job = get_job(job_id, user, db)
    candidate = _find(_scope(db, user, job_id), candidate_id)
    rows = db.scalars(_records(candidate).order_by(
        LeadAssessment.created_at.desc(), LeadAssessment.id.desc(),
    ).limit(20)).all()
    if not rows:
        return {"status": "not_analyzed", "provider": "mock", "analysis": None}
    row = rows[0]
    request = _request_bundle(db, job, candidate)
    response = {**_version(row), "history": [_version(record) for record in rows[1:]],
                "status": row.analysis_status, "analysis": None, "evidence": [], "feedback": []}
    if not _valid_report(row, request):
        return {**response, "status": "invalidated",
                "invalidation_reason": row.invalidation_reason or "evidence_changed"}
    if row.analysis_status != "completed":
        return {**response, "error_code": row.error_code}
    if not _has_complete_links(db, row, request):
        return {**response, "status": "invalidated", "invalidation_reason": "evidence_links_incomplete"}
    feedback = db.scalars(select(AnalysisFeedback).where(
        AnalysisFeedback.organization_id == candidate.organization_id,
        AnalysisFeedback.candidate_id == candidate.id, AnalysisFeedback.assessment_id == row.id,
    ).order_by(AnalysisFeedback.created_at.desc(), AnalysisFeedback.id.desc()).limit(20)).all()
    return {
        **response, "analysis": row.inference,
        "evidence": [{"id": item.evidence_id, "source_url": item.source_url, "excerpt": item.excerpt,
                      "verification_status": item.verification_status, "language": item.language,
                      "snapshot_id": item.snapshot_id, "content_hash": item.content_hash,
                      "extractor_version": item.extractor_version} for item in request.bundle.items],
        "feedback": [_feedback(item) for item in feedback],
    }


@router.post(BASE + "/{assessment_id}/feedback", status_code=201,
             dependencies=[Depends(require_write_header)])
def add_feedback(job_id: UUID, candidate_id: UUID, assessment_id: UUID, body: FeedbackInput,
                 user: CurrentUser, db: Db):
    job = lock_job(db, user.organization_id, job_id)
    if job is None:
        raise HTTPException(404, "搜索任务不存在")
    candidate = _find(_scope(db, user, job_id), candidate_id)
    row = db.scalar(_records(candidate).where(LeadAssessment.id == assessment_id))
    if row is None:
        raise HTTPException(404, "分析版本不存在")
    request = _request_bundle(db, job, candidate, lock=True)
    if row.analysis_status != "completed" or not _valid_report(row, request) or not _has_complete_links(db, row, request):
        raise HTTPException(409, "分析不可审核")
    feedback = AnalysisFeedback(
        organization_id=candidate.organization_id, candidate_id=candidate.id,
        assessment_id=assessment_id, reviewer_id=user.id, created_at=database_now(db), **body.model_dump(),
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return _feedback(feedback)
