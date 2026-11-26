"""Index the acquisition queue and tenant-scoped translation lookup."""
from alembic import op
from app.catalog_models import CatalogFavorite

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_acquisition_task_queue", "acquisition_tasks", ["status", "updated_at", "id"])
    op.create_index(
        "ix_acquisition_task_actor_recent", "acquisition_tasks", ["organization_id", "created_by", "updated_at"],
    )
    CatalogFavorite.__table__.create(op.get_bind())


def downgrade():
    op.drop_table("catalog_favorites")
    op.drop_index("ix_acquisition_task_actor_recent", table_name="acquisition_tasks")
    op.drop_index("ix_acquisition_task_queue", table_name="acquisition_tasks")
