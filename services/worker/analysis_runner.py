from decimal import Decimal
from time import monotonic

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis_evidence import EvidenceBundleBuilder
from app.analysis_provider import AnalysisError, AnalysisInput, PROMPT_VERSION, build_report, validate_output
from app.analysis_rules import RULE_VERSION
from app.search_budget import can_reserve, close_reservation
from app.saas import decision, lock_organization
from app.search_models import AssessmentEvidence, LeadAssessment, SearchCandidate, SearchUsage
from app.search_state import current_stage, database_now

MAX_CANDIDATES = 8
MAX_SECONDS = 25
TIMEOUT_SECONDS = 8


def _request(db, job, candidate, *, lock=False):
    return AnalysisInput(EvidenceBundleBuilder().build(db, candidate, lock=lock),
                         job.product_keyword, tuple(job.target_countries), tuple(job.target_customer_types))


def run_analysis(runner, work, provider):
    if provider.name != "mock":
        raise AnalysisError("external_model_disabled")
    with Session(runner.engine) as db, db.begin():
        job = runner._active(db, work)
        if job is None or job.cancel_requested:
            return
        candidates = db.scalars(runner._candidates(job).order_by(None).order_by(
            (SearchCandidate.extraction_summary.is_(None)), SearchCandidate.id,
        )).all()
        # Use the web extraction ranking only to allocate the work budget; scoring uses evidence exclusively.
        candidates.sort(key=lambda row: (row.extraction_summary or {}).get("status") not in ("success", "partial"))
        ids = [row.id for row in candidates]

    deadline = monotonic() + MAX_SECONDS
    for index, candidate_id in enumerate(ids):
        if not runner.checkpoint(work):
            return
        with Session(runner.engine) as db, db.begin():
            lock_organization(db, work.organization_id)
            job = runner._active(db, work)
            if job is None or job.cancel_requested:
                return
            candidate = db.scalars(runner._candidates(job).where(SearchCandidate.id == candidate_id)).one()
            request = _request(db, job, candidate)
            digest = request.digest(provider.version)
            operation_key = f"analysis:{digest}"
            history = select(LeadAssessment.id).where(
                LeadAssessment.organization_id == job.organization_id,
                LeadAssessment.candidate_id == candidate.id,
                LeadAssessment.input_hash == digest, LeadAssessment.invalidated_at.is_(None),
            )
            if db.scalar(history):
                continue
            error_code = None
            usage_id = None
            status = "insufficient_evidence"
            if request.bundle.items:
                status = "failed"
                if index >= MAX_CANDIDATES or monotonic() >= deadline:
                    error_code = "analysis_limit_reached"
                else:
                    try:
                        amount = provider.estimate(request)
                        if not can_reserve(job, amount):
                            error_code = "budget_exceeded"
                        elif code := decision(db, job.organization_id, "analysis", "ai_analyses", operation_key):
                            error_code = code
                        else:
                            job.reserved_cost += amount
                            job.estimated_cost += amount
                            usage = SearchUsage(
                                organization_id=job.organization_id, job_id=job.id, stage_id=work.stage_id,
                                attempt_number=work.number, operation_key=operation_key,
                                reserved_amount=amount,
                            )
                            db.add(usage)
                            db.flush()
                            usage_id = usage.id
                    except (AnalysisError, ValueError, ArithmeticError, TypeError):
                        error_code = "invalid_cost_estimate"

        report = {}
        invoked = False
        retryable = False
        if usage_id is not None:
            try:
                if not runner.checkpoint(work):
                    raise AnalysisError("cancelled")
                invoked = True
                start = monotonic()
                raw = provider.analyze(request, lambda: monotonic() >= deadline or not runner.checkpoint(work))
                if monotonic() - start > TIMEOUT_SECONDS:
                    raise AnalysisError("model_timeout", retryable=True)
                output = validate_output(raw, request)
                report = build_report(output, request)
                status = "completed"
            except (AnalysisError, TimeoutError) as error:
                retryable = isinstance(error, TimeoutError) or error.retryable
                error_code = error.code if isinstance(error, AnalysisError) else "model_timeout"
                allowed = {"model_timeout", "invalid_model_output", "output_scope_mismatch",
                           "invalid_evidence_reference", "unsupported_claim", "model_refused", "cancelled"}
                error_code = error_code if error_code in allowed else "model_error"
                status = "needs_review" if error_code in {"unsupported_claim", "invalid_evidence_reference",
                                                           "output_scope_mismatch"} else "failed"
            except Exception:
                error_code = "model_error"
                status = "failed"

        with Session(runner.engine) as db, db.begin():
            job = runner._active(db, work)
            if job is None:
                return
            if usage_id is not None:
                close_reservation(job, db.get(SearchUsage, usage_id), Decimal("0") if invoked else None,
                                  count_fixture=False)
            if job.cancel_requested:
                return
            if retryable and work.number == 1:
                stage = current_stage(db, job)
                runner._retry_or_fail(db, job, stage, runner._attempt(db, stage),
                                      database_now(db), error_code, True)
                return
            candidate = db.scalars(runner._candidates(job).where(SearchCandidate.id == candidate_id)).one()
            current = _request(db, job, candidate, lock=True)
            now = database_now(db)
            if current.digest(provider.version) != digest:
                # Preserve an auditable attempt, without storing content or keeping a live score.
                status, error_code, report = "needs_review", "evidence_changed", {}
            assessment = LeadAssessment(
                organization_id=job.organization_id, candidate_id=candidate.id,
                input_hash=digest, provider=provider.name, model_name=provider.model_name,
                model_version=provider.version, prompt_version=PROMPT_VERSION, rules_version=RULE_VERSION,
                analysis_status=status, error_code=error_code, total_score=report.get("total_score"),
                invalidated_at=now if error_code == "evidence_changed" else None,
                invalidation_reason=error_code if error_code == "evidence_changed" else None,
                inference={**report, "usage": {"mock_calls": int(invoked), "external_calls": 0,
                                               "actual_cost_usd": "0.0000"}},
            )
            db.add(assessment)
            db.flush()
            if status == "completed":
                # Bind all admitted evidence: report and score depend on contradictions and coverage too.
                db.add_all(AssessmentEvidence(
                    organization_id=job.organization_id, candidate_id=candidate.id,
                    assessment_id=assessment.id, evidence_id=item.evidence_id,
                ) for item in current.bundle.items)
