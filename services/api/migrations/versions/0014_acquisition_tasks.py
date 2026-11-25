"""Durable autonomous acquisition plans and website permission reviews."""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("extraction_template_revisions", sa.Column("published_at", sa.DateTime(timezone=True)))
    common = lambda: [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=False),
    ]
    op.create_table(
        "acquisition_tasks", *common(),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("request", sa.JSON(), nullable=False),
        sa.Column("queries", sa.JSON(), nullable=False),
        sa.Column("candidates", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(80)),
        sa.UniqueConstraint("organization_id", "request_id"),
    )
    op.create_table(
        "website_permissions", *common(),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("domain", sa.String(253), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("terms", sa.JSON(), nullable=False),
        sa.UniqueConstraint("organization_id", "domain"),
    )


def downgrade():
    op.drop_table("website_permissions")
    op.drop_table("acquisition_tasks")
    op.drop_column("extraction_template_revisions", "published_at")
