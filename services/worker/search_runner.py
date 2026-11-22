import logging
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.models import Organization
from app.search_budget import can_reserve, close_reservation
from app.search_models import (
    STAGES, TERMINAL_STATUSES, SearchCandidate, SearchJob, SearchStageAttempt, SearchStageRun, SearchUsage,
)
from app.search_state import (
    RUNNING_LIMIT, current_stage, database_now, finish_job, job_outbox, job_stages, lock_job, queue_stage,
)
from search_provider import ProviderCandidate, SearchInput, SearchProvider, TemporarySearchError

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
LEASE = timedelta(seconds=60)


@dataclass(frozen=True)
class StageWork:
    organization_id: UUID
    job_id: UUID
    stage_id: UUID
    attempt_id: UUID
    number: int
    name: str
    request: SearchInput


class SearchRunner:
    multi_query = False
    stage_attempt_limit = MAX_ATTEMPTS
    def __init__(self, engine: Engine, provider: SearchProvider):
        self.engine = engine
        self.provider = provider

    def claim(self, organization_id: UUID, job_id: UUID, stage_id: UUID) -> StageWork | None:
        with Session(self.engine) as db, db.begin():
            # The organization lock serializes admission into the running set.
            org = db.scalar(select(Organization.id).where(Organization.id == organization_id).with_for_update())
            job = lock_job(db, organization_id, job_id) if org else None
            if job is None or job.status in TERMINAL_STATUSES:
                return None
            stage = current_stage(db, job)
            now = database_now(db)
            if stage.id != stage_id or stage.status not in ("pending", "retry_wait"):
                return None
            if stage.next_retry_at and stage.next_retry_at > now:
                return None
            if job.cancel_requested:
                finish_job(db, job, "cancelled", now)
                return None
            if job.status == "queued":
                running = db.scalar(select(func.count()).select_from(SearchJob).where(
                    SearchJob.organization_id == organization_id, SearchJob.status == "running",
                ))
                if running >= RUNNING_LIMIT:
                    return None

            request = SearchInput(job.product_keyword, tuple(job.target_countries), tuple(job.target_customer_types))
            is_provider_call = stage.stage_name == "provider_search" and not self.multi_query
            try:
                estimate = self.provider.estimate(request) if is_provider_call else Decimal("0")
                error_code = None if can_reserve(job, estimate) else "budget_exceeded"
            except Exception:
                logger.exception("Budget estimation failed for job %s", job.id)
                error_code = "budget_estimate_failed"
            if error_code:
                stage.status = "failed"
                stage.error_code = error_code
                stage.finished_at = now
                stage.next_retry_at = None
                finish_job(db, job, "failed", now, error_code)
                return None

            # Deactivate dispatch in the same transaction as the durable claim.
            db.execute(job_outbox(job).values(active=False))
            job.status = "running"
            job.started_at = job.started_at or now
            job.error_summary = None
            stage.status = "running"
            stage.started_at = stage.started_at or now
            stage.last_heartbeat = now
            stage.lease_expires_at = now + LEASE
            stage.next_retry_at = None
            stage.error_code = None
            stage.attempt_count += 1
            attempt = SearchStageAttempt(
                organization_id=organization_id, job_id=job.id, stage_id=stage.id,
                number=stage.attempt_count, started_at=now,
            )
            db.add(attempt)
            db.flush()
            if is_provider_call:
                job.estimated_cost = estimate
                job.reserved_cost += estimate
                db.add(SearchUsage(
                    organization_id=organization_id, job_id=job.id, stage_id=stage.id,
                    attempt_number=attempt.number, operation_key="fixture_search", reserved_amount=estimate,
                ))
            return StageWork(organization_id, job.id, stage.id, attempt.id, attempt.number, stage.stage_name, request)

    def run(self, organization_id: UUID, job_id: UUID, stage_id: UUID):
        work = self.claim(organization_id, job_id, stage_id)
        if work is None:
            return
        candidates = ()
        invoked = False
        if work.name == "provider_search":
            try:
                if self.checkpoint(work):
                    invoked = True
                    candidates = self.provider.search(work.request, work.attempt_id)
            except TemporarySearchError:
                self.complete(work, invoked, error_code="temporary_provider_failure", retry=True)
                return
            except Exception:
                logger.exception("Fixture stage failed for job %s", work.job_id)
                self.complete(work, invoked, error_code="stage_failed")
                return
        self.complete(work, invoked, candidates)

    def checkpoint(self, work: StageWork) -> bool:
        """Renew a valid lease and check cancellation before work outside PostgreSQL."""
        with Session(self.engine) as db, db.begin():
            job = lock_job(db, work.organization_id, work.job_id)
            if job is None or job.status != "running" or job.cancel_requested:
                return False
            stage = current_stage(db, job)
            now = database_now(db)
            if not self._owns(stage, work, now):
                return False
            stage.last_heartbeat = now
            stage.lease_expires_at = now + LEASE
            return True

    def complete(
        self, work: StageWork, invoked: bool = False, candidates: tuple[ProviderCandidate, ...] = (),
        *, error_code: str | None = None, retry: bool = False,
    ):
        with Session(self.engine) as db, db.begin():
            job = lock_job(db, work.organization_id, work.job_id)
            if job is None or job.status != "running":
                return
            stage = current_stage(db, job)
            now = database_now(db)
            if not self._owns(stage, work, now):
                return
            attempt = self._attempt(db, stage)
            self._close_usage(db, job, stage, invoked)
            if job.cancel_requested:
                self._end_attempt(stage, attempt, "cancelled", now)
                finish_job(db, job, "cancelled", now)
            elif error_code:
                self._retry_or_fail(db, job, stage, attempt, now, error_code, retry)
            else:
                for candidate in candidates:
                    db.add(SearchCandidate(
                        organization_id=job.organization_id, job_id=job.id,
                        source_type="fixture", candidate_type="unknown",
                        website_url=candidate.website_url, normalized_host=candidate.normalized_host,
                        company_name=candidate.company_name,
                    ))
                self._end_attempt(stage, attempt, "completed", now)
                position = STAGES.index(stage.stage_name) + 1
                job.progress = position * 100 // len(STAGES)
                if position == len(STAGES):
                    status, error = self.outcome(db, job)
                    finish_job(db, job, status, now, error)
                else:
                    job.current_stage = STAGES[position]
                    queue_stage(db, current_stage(db, job), now)

    def outcome(self, db, job):
        return "completed", None

    def recover_expired(self, limit: int = 100):
        with Session(self.engine) as db:
            expired = db.execute(select(SearchStageRun.organization_id, SearchStageRun.job_id, SearchStageRun.id)
                .where(SearchStageRun.status == "running", SearchStageRun.lease_expires_at <= func.clock_timestamp())
                .order_by(SearchStageRun.lease_expires_at, SearchStageRun.id).limit(limit)).all()
        for organization_id, job_id, stage_id in expired:
            with Session(self.engine) as db, db.begin():
                job = lock_job(db, organization_id, job_id)
                if job is None or job.status != "running":
                    continue
                stage = current_stage(db, job)
                now = database_now(db)
                if stage.id != stage_id or stage.status != "running" or stage.lease_expires_at > now:
                    continue
                attempt = self._attempt(db, stage)
                # Fixtures never incur a real charge. A paid adapter must retain unknown spend for reconciliation.
                self._close_usage(db, job, stage, invoked=False)
                error_code = "lease_expired"
                if job.cancel_requested:
                    self._end_attempt(stage, attempt, "cancelled", now, error_code, attempt_status="expired")
                    finish_job(db, job, "cancelled", now)
                else:
                    self._retry_or_fail(db, job, stage, attempt, now, error_code, True, expired=True)

    @staticmethod
    def _owns(stage: SearchStageRun, work: StageWork, now) -> bool:
        return (stage.id == work.stage_id and stage.status == "running"
                and stage.attempt_count == work.number and stage.lease_expires_at > now)

    @staticmethod
    def _attempt(db: Session, stage: SearchStageRun) -> SearchStageAttempt:
        return db.scalars(select(SearchStageAttempt).where(
            SearchStageAttempt.organization_id == stage.organization_id,
            SearchStageAttempt.job_id == stage.job_id,
            SearchStageAttempt.stage_id == stage.id, SearchStageAttempt.number == stage.attempt_count,
        )).one()

    @staticmethod
    def _close_usage(db: Session, job: SearchJob, stage: SearchStageRun, invoked: bool):
        usage = db.scalar(select(SearchUsage).where(
            SearchUsage.organization_id == job.organization_id, SearchUsage.job_id == job.id,
            SearchUsage.stage_id == stage.id, SearchUsage.attempt_number == stage.attempt_count,
            SearchUsage.operation_key == "fixture_search", SearchUsage.status == "reserved",
        ))
        if usage:
            close_reservation(job, usage, Decimal("0") if invoked else None)

    @staticmethod
    def _end_attempt(stage, attempt, status, now, error_code=None, *, attempt_status=None):
        stage.status = status
        stage.finished_at = now
        stage.error_code = error_code
        stage.lease_expires_at = None
        attempt.status = attempt_status or status
        attempt.finished_at = now
        attempt.error_code = error_code

    def _retry_or_fail(self, db, job, stage, attempt, now, error_code, retry, *, expired=False, delay=None):
        self._end_attempt(stage, attempt, "failed", now, error_code,
                          attempt_status="expired" if expired else "failed")
        if retry and stage.attempt_count < self.stage_attempt_limit:
            retry_at = now + timedelta(seconds=delay if delay is not None else min(30, 2 ** stage.attempt_count))
            job.error_summary = error_code
            stage.status = "retry_wait"
            stage.finished_at = None
            stage.next_retry_at = retry_at
            queue_stage(db, stage, retry_at)
        else:
            finish_job(db, job, "failed", now, error_code)
