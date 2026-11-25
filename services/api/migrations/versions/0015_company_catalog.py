"""Tenant-scoped company catalog and import review."""
from alembic import op

from app.catalog_models import CatalogCompany, CatalogImport

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    CatalogImport.__table__.create(connection)
    CatalogCompany.__table__.create(connection)



def downgrade():
    CatalogCompany.__table__.drop(op.get_bind())
    CatalogImport.__table__.drop(op.get_bind())
