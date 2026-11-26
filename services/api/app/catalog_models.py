from uuid import UUID

from sqlalchemy import Computed, ForeignKey, ForeignKeyConstraint, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class CatalogImport(Record, Base):
    __tablename__ = "catalog_imports"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "request_id"),
        ForeignKeyConstraint(["organization_id", "actor_id"], ["users.organization_id", "users.id"]),
        ForeignKeyConstraint(["organization_id", "reviewer_id"], ["users.organization_id", "users.id"]),
        Index("ix_catalog_import_queue", "status", "created_at"),
    )

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    actor_id: Mapped[UUID] = mapped_column()
    reviewer_id: Mapped[UUID | None] = mapped_column()
    request_id: Mapped[UUID] = mapped_column()
    source: Mapped[dict] = mapped_column(JSON)
    payload: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))
    summary: Mapped[dict] = mapped_column(JSON, default=dict)


class CatalogCompany(Record, Base):
    __tablename__ = "catalog_companies"
    __table_args__ = (
        UniqueConstraint("organization_id", "import_id", "line"),
        ForeignKeyConstraint(["organization_id", "import_id"], ["catalog_imports.organization_id", "catalog_imports.id"]),
        ForeignKeyConstraint(["organization_id", "canonical_id"], ["catalog_companies.organization_id", "catalog_companies.id"]),
        UniqueConstraint("organization_id", "id"),
        Index("ix_catalog_company_filters", "organization_id", "country", "industry"),
        Index("ix_catalog_company_domain", "organization_id", "domain"),
        Index("ix_catalog_quality", "organization_id", "identity_status"),
        Index("ix_catalog_company_fts", "search_vector", postgresql_using="gin"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    import_id: Mapped[UUID] = mapped_column()
    line: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(160), default="")
    domain: Mapped[str | None] = mapped_column(String(253))
    country: Mapped[str] = mapped_column(String(80), default="")
    industry: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    search_vector: Mapped[str] = mapped_column(TSVECTOR, Computed(
        "to_tsvector('simple'::regconfig, name || ' ' || coalesce(domain, '') || ' ' || "
        "country || ' ' || industry || ' ' || notes)", persisted=True,
    ), deferred=True, nullable=True)
    error: Mapped[str | None] = mapped_column(String(120))
    canonical_id: Mapped[UUID | None] = mapped_column()
    identity_review: Mapped[dict | None] = mapped_column(JSON)
    identity_status: Mapped[str] = mapped_column(String(16), default="candidate", server_default="candidate")
    quality_details: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")


class CatalogSourceRow(Record, Base):
    __tablename__ = "catalog_source_rows"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "import_id"], ["catalog_imports.organization_id", "catalog_imports.id"]),
        ForeignKeyConstraint(["organization_id", "catalog_id"], ["catalog_companies.organization_id", "catalog_companies.id"]),
        UniqueConstraint("organization_id", "import_id", "line"),
        Index("ix_catalog_source_identity", "organization_id", "scope", "namespace", "external_company_id"),
        Index("ix_catalog_source_company", "organization_id", "catalog_id"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    import_id: Mapped[UUID] = mapped_column()
    catalog_id: Mapped[UUID | None] = mapped_column()
    line: Mapped[int] = mapped_column()
    scope: Mapped[str] = mapped_column(String(20))
    namespace: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(12))
    external_company_id: Mapped[str] = mapped_column(String(200))
    external_id: Mapped[str] = mapped_column(String(200))
    details: Mapped[dict] = mapped_column(JSON)


class CatalogFavorite(Base):
    __tablename__ = "catalog_favorites"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "user_id"], ["users.organization_id", "users.id"],
                             ondelete="CASCADE"),
        ForeignKeyConstraint(["organization_id", "company_id"],
                             ["catalog_companies.organization_id", "catalog_companies.id"], ondelete="CASCADE"),
    )

    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    company_id: Mapped[UUID] = mapped_column(primary_key=True)
