"""Dispatch and settle signed, isolated approved-test envelopes."""
from datetime import timedelta
import logging
from os import environ
from threading import Event
from signal import SIGINT, SIGTERM, signal
from uuid import UUID

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis_evidence import EvidenceBundleBuilder
from app.analysis_provider import AnalysisInput, MockModelProvider, PROMPT_VERSION, build_report, validate_output
from app.analysis_rules import RULE_VERSION
from app.db import engine
from app.fetch_models import FetchAuthorization, FetchJob
from app.fetch_routes import invalidate_approval
from app.fetch_state import FetchConflict, approval_valid, eligible_candidate, finish, handoff, lease, lock_delivery, recover
from app.saas import decision
from app.search_models import AssessmentEvidence, CompanyEvidence, FetchSnapshot, LeadAssessment, SearchJob
from app.search_state import database_now
from channel import INBOX, OUTBOX, PAYLOAD_LIMIT, discard_stale_temporary_files, read_message, signing_keys, unpack, write_message
from contract import Task, seal, timestamp, verify_result
from crawl_templates import template_for_product
from html_extraction import EXTRACTOR_VERSION, extract_page
from secure_fetch import FetchError
from site_access import POLICY_VERSION

logger = logging.getLogger(__name__)


def message(job, approval, key):
    expires = min(job.lease_until, approval.expires_at, approval.retain_until)
    return seal({
        "task_id": str(job.id), "organization_id": str(job.organization_id),
        "candidate_id": str(job.candidate_id), "authorization_id": str(approval.id),
        "policy_version": POLICY_VERSION, "approved_url": job.url, "approved_host": "globallead-fixture.invalid",
        "allowed_paths": approval.paths, "authorization_basis": approval.basis,
        "approved_by": str(approval.reviewer_id), "approved_at": approval.approved_at.isoformat(),
        "approval_expires_at": approval.expires_at.isoformat(), "expires_at": expires.isoformat(),
        "maximum_pages": 1, "maximum_duration": 10, "maximum_requests": job.request_limit,
        "maximum_bytes": job.byte_limit,
    }, key, "fetch-task-v1")


def persist_mock(db, row, candidate):
    if decision(db, row.organization_id, "analysis"):
        return
    search = db.get(SearchJob, candidate.job_id)
    provider = MockModelProvider()
    bundle = EvidenceBundleBuilder().build(db, candidate)
    if not bundle.items:
        return
    request = AnalysisInput(bundle, search.product_keyword, tuple(search.target_countries),
                            tuple(search.target_customer_types))
    digest = request.digest(provider.version)
    if db.scalar(select(LeadAssessment.id).where(
        LeadAssessment.organization_id == row.organization_id, LeadAssessment.candidate_id == row.candidate_id,
        LeadAssessment.input_hash == digest, LeadAssessment.invalidated_at.is_(None),
    )):
        return
    report = build_report(validate_output(provider.analyze(request, lambda: False), request), request)
    assessment = LeadAssessment(
        organization_id=row.organization_id, candidate_id=row.candidate_id, input_hash=digest,
        provider=provider.name, model_name=provider.model_name, model_version=provider.version,
        prompt_version=PROMPT_VERSION, rules_version=RULE_VERSION, analysis_status="completed",
        total_score=report.get("total_score"), inference={
            **report, "source_mode": "approved_test",
            "usage": {"mock_calls": 1, "external_calls": 0, "actual_cost_usd": "0.0000"},
        },
    )
    db.add(assessment)
    db.flush()
    db.add_all(AssessmentEvidence(
        organization_id=row.organization_id, candidate_id=row.candidate_id,
        assessment_id=assessment.id, evidence_id=item.evidence_id,
    ) for item in bundle.items)


def settle(db, identity, token, input_bytes, signed, body, task_key, result_key):
    row, approval, now = lock_delivery(db, identity, token, "running")
    if not approval_valid(approval, now) or decision(db, row.organization_id, "search"):
        finish(row, "outcome_unknown", now, "eligibility_changed")
        return
    try:
        task = Task.verify(input_bytes, task_key, now=now)
        if input_bytes != message(row, approval, task_key):
            raise FetchError("task_mismatch")
        result = verify_result(signed, body, result_key, task)
        at = timestamp(result["fetched_at"])
        if not row.handed_off_at <= at <= now + timedelta(seconds=2):
            raise FetchError("result_timestamp_invalid")
        if result["fetch_status"] in ("blocked", "failed"):
            finish(row, result["fetch_status"], now, "collector_refused")
            return
        if result["fetch_status"] != "approved_test":
            raise FetchError("no_approved_test_html")
    except (FetchError, ValueError, TypeError, KeyError):
        finish(row, "outcome_unknown", now, "result_refused")
        return
    candidate = eligible_candidate(db, approval)
    if candidate is None:
        finish(row, "blocked", now, "candidate_ineligible")
        return
    search = db.get(SearchJob, candidate.job_id)
    template = template_for_product(search.product_keyword if search else "")
    page = extract_page(body, "homepage", template=template, source_url=result["final_url"])
    snapshot = FetchSnapshot(
        organization_id=row.organization_id, candidate_id=row.candidate_id, source_url=result["final_url"],
        source_type="approved_test_html", permission_basis="approved_test_fixture",
        fetched_at=at, retain_until=min(approval.retain_until, approval.expires_at), content_sha256=page.sha256,
        extractor_version=EXTRACTOR_VERSION, ingest_key=str(row.id),
        page_details={"status": page.status, "page_type": "homepage", "language": page.language,
                      "template_version": page.template_version,
                      "template_review_fields": page.template_review_fields},
    )
    db.add(snapshot)
    db.flush()
    row.snapshot_id = snapshot.id
    db.add_all(CompanyEvidence(
        organization_id=row.organization_id, candidate_id=row.candidate_id, snapshot_id=snapshot.id,
        field_name=item.field, source_locator=item.locator, excerpt=item.excerpt, verification_status="observed",
    ) for item in page.observations if item.field in approval.fields)
    finish(row, "completed", now)
    db.flush()
    persist_mock(db, row, candidate)


def cycle(task_key, result_key, redis):
    discard_stale_temporary_files(INBOX)
    with Session(engine) as db, db.begin():
        now = database_now(db)
        for approval in db.scalars(select(FetchAuthorization).where(
            FetchAuthorization.status == "approved", FetchAuthorization.expires_at <= now,
        ).with_for_update(skip_locked=True)):
            approval.status = "expired"
            invalidate_approval(db, approval, now)
        recover(db)
    for path in INBOX.glob("*.task"):
        try:
            identity = UUID(path.stem)
            with Session(engine) as db, db.begin():
                row = db.get(FetchJob, identity)
                if row is not None and row.status == "running":
                    result_path = OUTBOX / (path.stem + ".result")
                    if not result_path.exists():
                        continue
                    signed, body = unpack(read_message(result_path, PAYLOAD_LIMIT))
                    settle(db, identity, row.lease_token, read_message(path, 16384),
                           signed, body, task_key, result_key)
            path.unlink(missing_ok=True)
        except (FetchConflict, ValueError, OSError, FetchError):
            continue
    try:
        if not redis.ping():
            return
    except RedisError:
        return
    with Session(engine) as db, db.begin():
        job = lease(db)
        item = (job.id, job.lease_token) if job else None
    if item is None:
        return
    with Session(engine) as db, db.begin():
        approved = handoff(db, *item)
        envelope = message(*approved, task_key) if approved else None
    if envelope is not None:
        with Session(engine) as db, db.begin():
            row, approval, now = lock_delivery(db, *item, "running")
            if approval_valid(approval, now) and eligible_candidate(db, approval) is not None:
                write_message(INBOX / (str(row.id) + ".task"), envelope)


def main():
    if environ.get("FETCH_APPROVED_TEST_ENABLED") != "true":
        raise SystemExit("approved test mode disabled")
    keys = signing_keys()
    redis = Redis.from_url(environ["CELERY_BROKER_URL"], socket_timeout=1, socket_connect_timeout=1)
    stop = Event()
    for sig in (SIGINT, SIGTERM):
        signal(sig, lambda *_args: stop.set())
    try:
        while not stop.is_set():
            try:
                cycle(*keys, redis)
            except Exception as error:
                logger.error("fetch dispatcher cycle failed: %s", type(error).__name__)
            stop.wait(.2)
    finally:
        redis.close()


if __name__ == "__main__":
    main()
