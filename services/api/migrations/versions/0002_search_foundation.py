"""Add organization-scoped search jobs, delivery, usage and evidence."""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint('uq_companies_org_id', 'companies', ['organization_id', 'id'])
    op.create_unique_constraint('uq_users_org_id', 'users', ['organization_id', 'id'])
    op.create_table(
        'search_jobs',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=False),
        sa.Column('request_id', sa.Uuid(), nullable=False),
        sa.Column('product_keyword', sa.String(length=160), nullable=False),
        sa.Column('target_countries', sa.JSON(), nullable=False),
        sa.Column('target_customer_types', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('current_stage', sa.String(length=32), nullable=False),
        sa.Column('progress', sa.Integer(), nullable=False),
        sa.Column('budget_limit', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('estimated_cost', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('reserved_cost', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('actual_cost', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('external_call_count', sa.Integer(), nullable=False),
        sa.Column('fixture_call_count', sa.Integer(), nullable=False),
        sa.Column('error_summary', sa.String(length=240), nullable=True),
        sa.Column('cancel_requested', sa.Boolean(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("current_stage IN ('keyword_planning', 'provider_search', 'website_identification', 'website_extraction', 'ai_analysis', 'result_processing')", name='ck_search_jobs_stage'),
        sa.CheckConstraint("status IN ('queued', 'running', 'completed', 'partial', 'failed', 'cancelled')", name='ck_search_jobs_status'),
        sa.CheckConstraint('budget_limit >= 0 AND estimated_cost >= 0 AND actual_cost >= 0 AND reserved_cost >= 0 AND actual_cost + reserved_cost <= budget_limit AND external_call_count >= 0 AND fixture_call_count >= 0', name='ck_search_jobs_budget'),
        sa.CheckConstraint('progress BETWEEN 0 AND 100', name='ck_search_jobs_progress'),
        sa.ForeignKeyConstraint(['organization_id', 'created_by'], ['users.organization_id', 'users.id'], name='fk_search_jobs_org_creator'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'id', name='uq_search_jobs_org_id'),
        sa.UniqueConstraint('organization_id', 'request_id', name='uq_search_jobs_org_request'),
    )
    op.create_index('ix_search_jobs_org_created', 'search_jobs', ['organization_id', 'created_at', 'id'], unique=False)
    op.create_index('ix_search_jobs_org_status', 'search_jobs', ['organization_id', 'status'], unique=False)
    op.create_table(
        'search_candidates',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.Uuid(), nullable=False),
        sa.Column('website_url', sa.String(length=2048), nullable=False),
        sa.Column('normalized_host', sa.String(length=253), nullable=False),
        sa.Column('registrable_domain', sa.String(length=253), nullable=True),
        sa.Column('company_name', sa.String(length=160), nullable=True),
        sa.Column('candidate_type', sa.String(length=32), nullable=False),
        sa.Column('source_type', sa.String(length=32), nullable=False),
        sa.Column('review_status', sa.String(length=16), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("review_status IN ('pending', 'verified', 'rejected')", name='ck_search_candidates_review'),
        sa.CheckConstraint("source_type <> 'fixture' OR company_id IS NULL", name='ck_search_candidates_fixture'),
        sa.ForeignKeyConstraint(['organization_id', 'company_id'], ['companies.organization_id', 'companies.id'], name='fk_search_candidates_company', ondelete='SET NULL (company_id)'),
        sa.ForeignKeyConstraint(['organization_id', 'job_id'], ['search_jobs.organization_id', 'search_jobs.id'], name='fk_search_candidates_job', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'id', name='uq_search_candidates_org_id'),
        sa.UniqueConstraint('organization_id', 'job_id', 'normalized_host', name='uq_search_candidates_host'),
    )
    op.create_index('ix_search_candidates_org_company', 'search_candidates', ['organization_id', 'company_id'], unique=False)
    op.create_table(
        'search_stage_runs',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.Uuid(), nullable=False),
        sa.Column('stage_name', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('attempt_count', sa.Integer(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_code', sa.String(length=40), nullable=True),
        sa.Column('last_heartbeat', sa.DateTime(timezone=True), nullable=True),
        sa.Column('lease_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('next_retry_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("stage_name IN ('keyword_planning', 'provider_search', 'website_identification', 'website_extraction', 'ai_analysis', 'result_processing')", name='ck_search_stages_name'),
        sa.CheckConstraint("status IN ('pending', 'running', 'retry_wait', 'completed', 'failed', 'cancelled') AND attempt_count >= 0", name='ck_search_stages_state'),
        sa.ForeignKeyConstraint(['organization_id', 'job_id'], ['search_jobs.organization_id', 'search_jobs.id'], name='fk_search_stages_job', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'job_id', 'id', name='uq_search_stages_scope'),
        sa.UniqueConstraint('organization_id', 'job_id', 'stage_name', name='uq_search_stages_name'),
    )
    op.create_index('ix_search_stages_recovery', 'search_stage_runs', ['status', 'lease_expires_at'], unique=False)
    op.create_table(
        'fetch_snapshots',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('candidate_id', sa.Uuid(), nullable=False),
        sa.Column('source_url', sa.String(length=2048), nullable=False),
        sa.Column('source_type', sa.String(length=32), nullable=False),
        sa.Column('permission_basis', sa.String(length=240), nullable=False),
        sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('retain_until', sa.DateTime(timezone=True), nullable=False),
        sa.Column('content_sha256', sa.String(length=64), nullable=False),
        sa.Column('extractor_version', sa.String(length=80), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['organization_id', 'candidate_id'], ['search_candidates.organization_id', 'search_candidates.id'], name='fk_fetch_snapshots_candidate', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'candidate_id', 'id', name='uq_fetch_snapshots_scope'),
    )
    op.create_table(
        'lead_assessments',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('candidate_id', sa.Uuid(), nullable=False),
        sa.Column('model_version', sa.String(length=80), nullable=False),
        sa.Column('rules_version', sa.String(length=80), nullable=False),
        sa.Column('inference', sa.JSON(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['organization_id', 'candidate_id'], ['search_candidates.organization_id', 'search_candidates.id'], name='fk_lead_assessments_candidate', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'candidate_id', 'id', name='uq_lead_assessments_scope'),
    )
    op.create_table(
        'search_outbox',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.Uuid(), nullable=False),
        sa.Column('stage_id', sa.Uuid(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('next_dispatch_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('dispatch_count', sa.Integer(), nullable=False),
        sa.Column('failure_count', sa.Integer(), nullable=False),
        sa.Column('last_published_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.String(length=64), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['organization_id', 'job_id', 'stage_id'], ['search_stage_runs.organization_id', 'search_stage_runs.job_id', 'search_stage_runs.id'], name='fk_search_outbox_stage', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('stage_id', name='uq_search_outbox_stage'),
    )
    op.create_index('ix_search_outbox_due', 'search_outbox', ['active', 'next_dispatch_at'], unique=False)
    op.create_table(
        'search_stage_attempts',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.Uuid(), nullable=False),
        sa.Column('stage_id', sa.Uuid(), nullable=False),
        sa.Column('number', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_code', sa.String(length=40), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status IN ('running', 'completed', 'failed', 'cancelled', 'expired') AND number > 0", name='ck_search_attempt_state'),
        sa.ForeignKeyConstraint(['organization_id', 'job_id', 'stage_id'], ['search_stage_runs.organization_id', 'search_stage_runs.job_id', 'search_stage_runs.id'], name='fk_search_attempt_stage', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'job_id', 'stage_id', 'number', name='uq_search_attempt_number'),
    )
    op.create_table(
        'company_evidence',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('candidate_id', sa.Uuid(), nullable=False),
        sa.Column('snapshot_id', sa.Uuid(), nullable=False),
        sa.Column('field_name', sa.String(length=80), nullable=False),
        sa.Column('source_locator', sa.String(length=240), nullable=False),
        sa.Column('excerpt', sa.Text(), nullable=False),
        sa.Column('verification_status', sa.String(length=16), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("verification_status IN ('observed', 'verified', 'rejected')", name='ck_company_evidence_status'),
        sa.ForeignKeyConstraint(['organization_id', 'candidate_id', 'snapshot_id'], ['fetch_snapshots.organization_id', 'fetch_snapshots.candidate_id', 'fetch_snapshots.id'], name='fk_company_evidence_snapshot', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'candidate_id', 'id', name='uq_company_evidence_scope'),
    )
    op.create_index('ix_company_evidence_snapshot', 'company_evidence', ['organization_id', 'candidate_id', 'snapshot_id'], unique=False)
    op.create_table(
        'search_usage',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.Uuid(), nullable=False),
        sa.Column('stage_id', sa.Uuid(), nullable=False),
        sa.Column('attempt_number', sa.Integer(), nullable=False),
        sa.Column('operation_key', sa.String(length=80), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('reserved_amount', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('actual_amount', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status IN ('reserved', 'settled', 'released') AND kind IN ('fixture', 'external') AND reserved_amount >= 0 AND actual_amount >= 0 AND actual_amount <= reserved_amount AND (kind <> 'fixture' OR actual_amount = 0)", name='ck_search_usage_amount'),
        sa.ForeignKeyConstraint(['organization_id', 'job_id', 'stage_id', 'attempt_number'], ['search_stage_attempts.organization_id', 'search_stage_attempts.job_id', 'search_stage_attempts.stage_id', 'search_stage_attempts.number'], name='fk_search_usage_attempt', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'job_id', 'stage_id', 'attempt_number', 'operation_key', name='uq_search_usage_operation'),
    )
    op.create_table(
        'assessment_evidence',
        sa.Column('organization_id', sa.Uuid(), nullable=False),
        sa.Column('candidate_id', sa.Uuid(), nullable=False),
        sa.Column('assessment_id', sa.Uuid(), nullable=False),
        sa.Column('evidence_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['organization_id', 'candidate_id', 'assessment_id'], ['lead_assessments.organization_id', 'lead_assessments.candidate_id', 'lead_assessments.id'], name='fk_assessment_evidence_assessment', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id', 'candidate_id', 'evidence_id'], ['company_evidence.organization_id', 'company_evidence.candidate_id', 'company_evidence.id'], name='fk_assessment_evidence_source', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('organization_id', 'candidate_id', 'assessment_id', 'evidence_id'),
    )
    op.create_index('ix_assessment_evidence_source', 'assessment_evidence', ['organization_id', 'candidate_id', 'evidence_id'], unique=False)


def downgrade():
    op.drop_index('ix_assessment_evidence_source', table_name='assessment_evidence')
    op.drop_table('assessment_evidence')
    op.drop_table('search_usage')
    op.drop_index('ix_company_evidence_snapshot', table_name='company_evidence')
    op.drop_table('company_evidence')
    op.drop_table('search_stage_attempts')
    op.drop_index('ix_search_outbox_due', table_name='search_outbox')
    op.drop_table('search_outbox')
    op.drop_table('lead_assessments')
    op.drop_table('fetch_snapshots')
    op.drop_index('ix_search_stages_recovery', table_name='search_stage_runs')
    op.drop_table('search_stage_runs')
    op.drop_index('ix_search_candidates_org_company', table_name='search_candidates')
    op.drop_table('search_candidates')
    op.drop_index('ix_search_jobs_org_status', table_name='search_jobs')
    op.drop_index('ix_search_jobs_org_created', table_name='search_jobs')
    op.drop_table('search_jobs')
    op.drop_constraint('uq_users_org_id', 'users', type_='unique')
    op.drop_constraint('uq_companies_org_id', 'companies', type_='unique')
