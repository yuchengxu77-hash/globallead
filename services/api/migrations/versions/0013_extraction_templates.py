"""Store organization-scoped extraction template drafts."""
import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "extraction_template_revisions",
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("template_id", sa.String(80), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("draft", sa.JSON(), nullable=False),
        sa.CheckConstraint("version > 0", name="ck_extraction_template_revision_positive"),
    )


def downgrade():
    op.drop_table("extraction_template_revisions")
