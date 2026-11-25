"""Persist scoped fetch approvals and the durable delivery queue."""
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE fetch_authorizations (
            id uuid PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            organization_id uuid NOT NULL, candidate_id uuid NOT NULL,
            origin varchar(512) NOT NULL, paths json NOT NULL, fields json NOT NULL,
            purpose varchar(160) NOT NULL, basis varchar(200) NOT NULL, status varchar(16) NOT NULL,
            reviewer_id uuid, approved_at timestamptz, expires_at timestamptz NOT NULL,
            retain_until timestamptz NOT NULL, request_budget integer NOT NULL, byte_budget integer NOT NULL,
            CONSTRAINT uq_fetch_auth_scope UNIQUE (organization_id, candidate_id, id),
            CONSTRAINT fk_fetch_auth_candidate FOREIGN KEY (organization_id,candidate_id)
                REFERENCES search_candidates(organization_id,id) ON DELETE CASCADE,
            CONSTRAINT fk_fetch_auth_reviewer FOREIGN KEY (organization_id,reviewer_id)
                REFERENCES users(organization_id,id),
            CONSTRAINT ck_fetch_auth_status CHECK (status IN ('pending','approved','rejected','revoked','expired')),
            CONSTRAINT ck_fetch_auth_budget CHECK (request_budget BETWEEN 1 AND 15
                AND byte_budget BETWEEN 1 AND 8388608)
        )
    """)
    op.execute("""
        CREATE TABLE fetch_jobs (
            id uuid PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            organization_id uuid NOT NULL, candidate_id uuid NOT NULL, authorization_id uuid NOT NULL,
            operation_id uuid NOT NULL, url varchar(2048) NOT NULL, status varchar(24) NOT NULL,
            request_limit integer NOT NULL, byte_limit integer NOT NULL, lease_token uuid,
            lease_until timestamptz, handed_off_at timestamptz, finished_at timestamptz,
            snapshot_id uuid, error_code varchar(64),
            CONSTRAINT uq_fetch_job_operation UNIQUE (organization_id,operation_id),
            CONSTRAINT fk_fetch_job_auth FOREIGN KEY (organization_id,candidate_id,authorization_id)
                REFERENCES fetch_authorizations(organization_id,candidate_id,id) ON DELETE CASCADE,
            CONSTRAINT fk_fetch_job_snapshot FOREIGN KEY (organization_id,candidate_id,snapshot_id)
                REFERENCES fetch_snapshots(organization_id,candidate_id,id),
            CONSTRAINT ck_fetch_job_status CHECK (status IN
                ('queued','leased','running','completed','blocked','failed','cancelled','outcome_unknown')),
            CONSTRAINT ck_fetch_job_budget CHECK (request_limit BETWEEN 1 AND 4
                AND byte_limit BETWEEN 1 AND 2097152)
        )
    """)
    op.create_index("ix_fetch_job_dispatch", "fetch_jobs", ["status", "created_at"])


def downgrade():
    op.drop_table("fetch_jobs")
    op.drop_table("fetch_authorizations")
