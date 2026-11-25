"""Charge network attempts durably before allowing egress."""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "fetch_request_reservations",
        sa.Column("job_id", sa.Uuid(), primary_key=True),
        sa.Column("url_digest", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("authorization_id", sa.Uuid(), nullable=False),
        sa.Column("reserved_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_fetch_reservation_org_time", "fetch_request_reservations",
                    ["organization_id", "reserved_at"])
    op.create_index("ix_fetch_reservation_approval", "fetch_request_reservations",
                    ["authorization_id"])
    # Legacy delivery cannot prove which individual requests were sent.
    op.execute("""
        INSERT INTO fetch_request_reservations
            (job_id, url_digest, organization_id, authorization_id, reserved_at)
        SELECT id, 'legacy:' || slot, organization_id, authorization_id, handed_off_at
        FROM fetch_jobs
        CROSS JOIN LATERAL generate_series(1, request_limit) AS slots(slot)
        WHERE handed_off_at IS NOT NULL
    """)


def downgrade():
    op.drop_table("fetch_request_reservations")
