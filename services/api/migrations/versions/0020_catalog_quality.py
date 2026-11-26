"""Separate identity quality from procurement evidence."""
from alembic import op
import sqlalchemy as sa

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade():
    # 0015 creates the catalog from model metadata on fresh installations.
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("catalog_companies")}
    if "identity_status" not in columns:
        op.add_column("catalog_companies", sa.Column("identity_status", sa.String(16), nullable=False, server_default="candidate"))
    if "quality_details" not in columns:
        op.add_column("catalog_companies", sa.Column("quality_details", sa.JSON(), nullable=False, server_default="{}"))
    op.execute("""UPDATE catalog_companies SET identity_status = CASE
        WHEN lower(trim(name)) IN ('unknown','n/a','none','company','buyer','customer','china','germany','singapore','中国','德国','新加坡')
             OR lower(trim(name)) = lower(trim(country)) THEN 'lead'
        WHEN domain IS NOT NULL AND domain <> '' AND domain NOT IN
             ('gmail.com','hotmail.com','outlook.com','yahoo.com','qq.com','163.com',
              'linkedin.com','facebook.com','alibaba.com','made-in-china.com') THEN 'confirmed'
        ELSE 'candidate' END""")
    if "ix_catalog_quality" not in {index["name"] for index in inspector.get_indexes("catalog_companies")}:
        op.create_index("ix_catalog_quality", "catalog_companies", ["organization_id", "identity_status"])


def downgrade():
    op.drop_index("ix_catalog_quality", table_name="catalog_companies")
    op.drop_column("catalog_companies", "quality_details")
    op.drop_column("catalog_companies", "identity_status")
