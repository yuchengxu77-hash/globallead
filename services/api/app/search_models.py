from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index,
    Numeric, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record

STAGES = (
    "keyword_planning", "provider_search", "website_identification",
    "website_extraction", "ai_analysis", "result_processing",
)
JOB_STATUSES = ("queued", "running", "completed", "partial", "failed", "cancelled")
TERMINAL_STATUSES = JOB_STATUSES[2:]
MONEY = Numeric(12, 4)


class SearchJob(Record, Base):
    __tablename__ = "search_jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_search_jobs_org_id"),
        UniqueConstraint("organization_id", "request_id", name="uq_search_jobs_org_request"),
        ForeignKeyConstraint(
            ["organization_id", "created_by"], ["users.organization_id", "users.id"],
            name="fk_search_jobs_org_creator",
        ),
        CheckConstraint(f"status IN {JOB_STATUSES}", name="ck_search_jobs_status"),
        CheckConstraint(f"current_stage IN {STAGES}", name="ck_search_jobs_stage"),
        CheckConstraint("progress BETWEEN 0 AND 100", name="ck_search_jobs_progress"),
        CheckConstraint(
            "budget_limit >= 0 AND estimated_cost >= 0 AND actual_cost >= 0 AND reserved_cost >= 0 "
            "AND actual_cost + reserved_cost <= budget_limit "
            "AND external_call_count >= 0 AND fixture_call_count >= 0",
            name="ck_search_jobs_budget",
        ),
        Index("ix_search_jobs_org_created", "organization_id", "created_at", "id"),
        Index("ix_search_jobs_org_status", "organization_id", "status"),
    )

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    created_by: Mapped[UUID] = mapped_column()
    request_id: Mapped[UUID] = mapped_column()
    product_keyword: Mapped[str] = mapped_column(String(160))
    target_countries: Mapped[list[str]] = mapped_column(JSON)
    target_customer_types: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    current_stage: Mapped[str] = mapped_column(String(32), default=STAGES[0])
    progress: Mapped[int] = mapped_column(default=0)
    budget_limit: Mapped[Decimal] = mapped_column(MONEY)
    estimated_cost: Mapped[Decimal] = mapped_column(MONEY, default=0)
    reserved_cost: Mapped[Decimal] = mapped_column(MONEY, default=0)
    actual_cost: Mapped[Decimal] = mapped_column(MONEY, default=0)
    external_call_count: Mapped[int] = mapped_column(default=0)
    fixture_call_count: Mapped[int] = mapped_column(default=0)
    error_summary: Mapped[str | None] = mapped_column(String(240))
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SearchStageRun(Record, Base):
    __tablename__ = "search_stage_runs"
    __table_args__ = (
        UniqueConstraint("organization_id", "job_id", "id", name="uq_search_stages_scope"),
        UniqueConstraint("organization_id", "job_id", "stage_name", name="uq_search_stages_name"),
        ForeignKeyConstraint(
            ["organization_id", "job_id"], ["search_jobs.organization_id", "search_jobs.id"],
            ondelete="CASCADE", name="fk_search_stages_job",
        ),
        CheckConstraint(f"stage_name IN {STAGES}", name="ck_search_stages_name"),
        CheckConstraint(
            "status IN ('pending', 'running', 'retry_wait', 'completed', 'failed', 'cancelled') "
            "AND attempt_count >= 0",
            name="ck_search_stages_state",
        ),
        Index("ix_search_stages_recovery", "status", "lease_expires_at"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    stage_name: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    attempt_count: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40))
    last_heartbeat: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SearchStageAttempt(Record, Base):
    __tablename__ = "search_stage_attempts"
    __table_args__ = (
        UniqueConstraint("organization_id", "job_id", "stage_id", "number", name="uq_search_attempt_number"),
        ForeignKeyConstraint(
            ["organization_id", "job_id", "stage_id"],
            ["search_stage_runs.organization_id", "search_stage_runs.job_id", "search_stage_runs.id"],
            ondelete="CASCADE", name="fk_search_attempt_stage",
        ),
        CheckConstraint(
            "status IN ('running', 'completed', 'failed', 'cancelled', 'expired') AND number > 0",
            name="ck_search_attempt_state",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    stage_id: Mapped[UUID] = mapped_column()
    number: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(String(16), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40))


class SearchOutbox(Record, Base):
    __tablename__ = "search_outbox"
    __table_args__ = (
        UniqueConstraint("stage_id", name="uq_search_outbox_stage"),
        ForeignKeyConstraint(
            ["organization_id", "job_id", "stage_id"],
            ["search_stage_runs.organization_id", "search_stage_runs.job_id", "search_stage_runs.id"],
            ondelete="CASCADE", name="fk_search_outbox_stage",
        ),
        Index("ix_search_outbox_due", "active", "next_dispatch_at"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    stage_id: Mapped[UUID] = mapped_column()
    active: Mapped[bool] = mapped_column(default=True)
    next_dispatch_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    dispatch_count: Mapped[int] = mapped_column(default=0)
    failure_count: Mapped[int] = mapped_column(default=0)
    last_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(64))


class SearchUsage(Record, Base):
    __tablename__ = "search_usage"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "job_id", "stage_id", "attempt_number", "operation_key",
            name="uq_search_usage_operation",
        ),
        ForeignKeyConstraint(
            ["organization_id", "job_id", "stage_id", "attempt_number"],
            ["search_stage_attempts.organization_id", "search_stage_attempts.job_id",
             "search_stage_attempts.stage_id", "search_stage_attempts.number"],
            ondelete="CASCADE", name="fk_search_usage_attempt",
        ),
        CheckConstraint(
            "status IN ('reserved', 'settled', 'released') AND kind IN ('fixture', 'external') "
            "AND reserved_amount >= 0 AND actual_amount >= 0 AND actual_amount <= reserved_amount "
            "AND (kind <> 'fixture' OR actual_amount = 0)",
            name="ck_search_usage_amount",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    stage_id: Mapped[UUID] = mapped_column()
    attempt_number: Mapped[int] = mapped_column()
    operation_key: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(16), default="fixture")
    status: Mapped[str] = mapped_column(String(16), default="reserved")
    reserved_amount: Mapped[Decimal] = mapped_column(MONEY)
    actual_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)


class SearchCandidate(Record, Base):
    __tablename__ = "search_candidates"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_search_candidates_org_id"),
        UniqueConstraint("organization_id", "job_id", "id", name="uq_search_candidates_job_id"),
        UniqueConstraint("organization_id", "job_id", "website_url", name="uq_search_candidates_url"),
        ForeignKeyConstraint(
            ["organization_id", "job_id"], ["search_jobs.organization_id", "search_jobs.id"],
            ondelete="CASCADE", name="fk_search_candidates_job",
        ),
        ForeignKeyConstraint(
            ["organization_id", "company_id"], ["companies.organization_id", "companies.id"],
            ondelete="SET NULL (company_id)", name="fk_search_candidates_company",
        ),
        CheckConstraint("source_type <> 'fixture' OR company_id IS NULL", name="ck_search_candidates_fixture"),
        CheckConstraint("review_status IN ('pending', 'verified', 'rejected')", name="ck_search_candidates_review"),
        Index("ix_search_candidates_org_company", "organization_id", "company_id"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    job_id: Mapped[UUID] = mapped_column()
    website_url: Mapped[str] = mapped_column(String(2048))
    normalized_host: Mapped[str] = mapped_column(String(253))
    registrable_domain: Mapped[str | None] = mapped_column(String(253))
    company_name: Mapped[str | None] = mapped_column(String(160))
    candidate_type: Mapped[str] = mapped_column(String(32))
    source_type: Mapped[str] = mapped_column(String(32))
    review_status: Mapped[str] = mapped_column(String(16), default="pending")
    company_id: Mapped[UUID | None] = mapped_column()
    identity_assessment: Mapped[dict | None] = mapped_column(JSON)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extraction_summary: Mapped[dict | None] = mapped_column(JSON)


class FetchSnapshot(Record, Base):
    __tablename__ = "fetch_snapshots"
    __table_args__ = (
        UniqueConstraint("organization_id", "candidate_id", "id", name="uq_fetch_snapshots_scope"),
        UniqueConstraint("organization_id", "candidate_id", "ingest_key", name="uq_fetch_snapshots_ingest"),
        Index("ix_fetch_snapshots_retention", "source_type", "retain_until"),
        ForeignKeyConstraint(
            ["organization_id", "candidate_id"], ["search_candidates.organization_id", "search_candidates.id"],
            ondelete="CASCADE", name="fk_fetch_snapshots_candidate",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    source_url: Mapped[str] = mapped_column(String(2048))
    source_type: Mapped[str] = mapped_column(String(32))
    permission_basis: Mapped[str] = mapped_column(String(240))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retain_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    content_sha256: Mapped[str] = mapped_column(String(64))
    extractor_version: Mapped[str] = mapped_column(String(80))
    ingest_key: Mapped[str | None] = mapped_column(String(64))
    page_details: Mapped[dict | None] = mapped_column(JSON)


class CompanyEvidence(Record, Base):
    __tablename__ = "company_evidence"
    __table_args__ = (
        UniqueConstraint("organization_id", "candidate_id", "id", name="uq_company_evidence_scope"),
        ForeignKeyConstraint(
            ["organization_id", "candidate_id", "snapshot_id"],
            ["fetch_snapshots.organization_id", "fetch_snapshots.candidate_id", "fetch_snapshots.id"],
            ondelete="CASCADE", name="fk_company_evidence_snapshot",
        ),
        CheckConstraint(
            "verification_status IN ('observed', 'verified', 'rejected')", name="ck_company_evidence_status",
        ),
        Index("ix_company_evidence_snapshot", "organization_id", "candidate_id", "snapshot_id"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    snapshot_id: Mapped[UUID] = mapped_column()
    field_name: Mapped[str] = mapped_column(String(80))
    source_locator: Mapped[str] = mapped_column(String(240))
    excerpt: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(16), default="observed")


class LeadAssessment(Record, Base):
    __tablename__ = "lead_assessments"
    __table_args__ = (
        UniqueConstraint("organization_id", "candidate_id", "id", name="uq_lead_assessments_scope"),
        Index("uq_lead_assessments_live_input", "organization_id", "candidate_id", "input_hash",
              unique=True, postgresql_where=text("invalidated_at IS NULL AND input_hash IS NOT NULL")),
        CheckConstraint("total_score BETWEEN 0 AND 100", name="ck_lead_assessments_score"),
        CheckConstraint("analysis_status IN ('completed','insufficient_evidence','needs_review','failed')",
                        name="ck_lead_assessments_analysis_status"),
        ForeignKeyConstraint(
            ["organization_id", "candidate_id"], ["search_candidates.organization_id", "search_candidates.id"],
            ondelete="CASCADE", name="fk_lead_assessments_candidate",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column()
    candidate_id: Mapped[UUID] = mapped_column()
    model_version: Mapped[str] = mapped_column(String(80))
    rules_version: Mapped[str] = mapped_column(String(80))
    inference: Mapped[dict] = mapped_column(JSON)
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidation_reason: Mapped[str | None] = mapped_column(String(40))
    input_hash: Mapped[str | None] = mapped_column(String(64))
    provider: Mapped[str | None] = mapped_column(String(24))
    model_name: Mapped[str | None] = mapped_column(String(80))
    prompt_version: Mapped[str | None] = mapped_column(String(80))
    analysis_status: Mapped[str | None] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(40))
    total_score: Mapped[int | None] = mapped_column()


class AssessmentEvidence(Base):
    __tablename__ = "assessment_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "candidate_id", "assessment_id"],
            ["lead_assessments.organization_id", "lead_assessments.candidate_id", "lead_assessments.id"],
            ondelete="CASCADE", name="fk_assessment_evidence_assessment",
        ),
        ForeignKeyConstraint(
            ["organization_id", "candidate_id", "evidence_id"],
            ["company_evidence.organization_id", "company_evidence.candidate_id", "company_evidence.id"],
            ondelete="CASCADE", name="fk_assessment_evidence_source",
        ),
        Index("ix_assessment_evidence_source", "organization_id", "candidate_id", "evidence_id"),
    )

    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    candidate_id: Mapped[UUID] = mapped_column(primary_key=True)
    assessment_id: Mapped[UUID] = mapped_column(primary_key=True)
    evidence_id: Mapped[UUID] = mapped_column(primary_key=True)
