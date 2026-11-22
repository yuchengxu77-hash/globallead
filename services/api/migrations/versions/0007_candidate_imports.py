"""Audited candidate imports."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("candidate_reviews", sa.Column(
        "potential_duplicate", sa.Boolean(), server_default=sa.false(), nullable=False,
    ))
    op.create_table(
        "candidate_imports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("operation_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=True),
        sa.Column("record", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "operation_id", name="uq_candidate_import_operation"),
        sa.UniqueConstraint("organization_id", "candidate_id", name="uq_candidate_import_candidate"),
        sa.ForeignKeyConstraint(
            ["organization_id", "candidate_id"], ["search_candidates.organization_id", "search_candidates.id"],
            name="fk_candidate_import_candidate", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "actor_id"], ["users.organization_id", "users.id"],
            name="fk_candidate_import_actor",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "company_id"], ["companies.organization_id", "companies.id"],
            name="fk_candidate_import_company", ondelete="SET NULL (company_id)",
        ),
    )


def downgrade():
    op.drop_table("candidate_imports")
    op.drop_column("candidate_reviews", "potential_duplicate")
