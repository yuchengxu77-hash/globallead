"""Tenant-scoped product profiles and trade lookup indexes."""
import sqlalchemy as sa
from alembic import op

from app.analysis_cache_models import ClaimSelectionCache
from app.catalog_models import CatalogSourceRow
from app.opportunity_models import OpportunityAlert, OpportunityWatch
from app.product_models import ProductProfile

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade():
    ProductProfile.__table__.create(op.get_bind())
    ClaimSelectionCache.__table__.create(op.get_bind())
    CatalogSourceRow.__table__.create(op.get_bind())
    OpportunityWatch.__table__.create(op.get_bind())
    OpportunityAlert.__table__.create(op.get_bind())
    # JSON ->> produces the same text keys used by the read paths.
    for role in ("importer", "exporter"):
        op.create_index(f"ix_trade_{role}_date", "trade_records", [
            "organization_id", "scope", sa.text(f"(details ->> '{role}_key')"), sa.text("trade_date DESC"), "id",
        ], if_not_exists=True)


def downgrade():
    for role in ("exporter", "importer"):
        op.drop_index(f"ix_trade_{role}_date", table_name="trade_records")
    ProductProfile.__table__.drop(op.get_bind())
    ClaimSelectionCache.__table__.drop(op.get_bind())
    CatalogSourceRow.__table__.drop(op.get_bind())
    OpportunityAlert.__table__.drop(op.get_bind())
    OpportunityWatch.__table__.drop(op.get_bind())
