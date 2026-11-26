from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class CatalogOutreach(Record, Base):
    __tablename__ = "catalog_outreach"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "catalog_id"], ["catalog_companies.organization_id", "catalog_companies.id"]),
        ForeignKeyConstraint(["organization_id", "created_by"], ["users.organization_id", "users.id"]),
        ForeignKeyConstraint(["organization_id", "reviewed_by"], ["users.organization_id", "users.id"]),
        ForeignKeyConstraint(["organization_id", "template_id"], ["email_templates.organization_id", "email_templates.id"]),
        Index("ix_catalog_outreach_company", "organization_id", "catalog_id", "created_at"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    catalog_id: Mapped[UUID] = mapped_column()
    created_by: Mapped[UUID] = mapped_column()
    reviewed_by: Mapped[UUID | None] = mapped_column()
    template_id: Mapped[UUID] = mapped_column()
    template_version: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(String(24))
    draft: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON)
