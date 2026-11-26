"""Catalog outreach review before CRM transfer."""
from alembic import op

from app.catalog_outreach_models import CatalogOutreach

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade():
    CatalogOutreach.__table__.create(op.get_bind())


def downgrade():
    CatalogOutreach.__table__.drop(op.get_bind())
