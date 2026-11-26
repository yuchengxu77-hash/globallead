from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class ProductProfile(Record, Base):
    __tablename__ = "product_profiles"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "owner_id"], ["users.organization_id", "users.id"]),
        Index("ix_product_profiles_owner", "organization_id", "owner_id", "id"),
    )

    organization_id: Mapped[UUID] = mapped_column()
    owner_id: Mapped[UUID] = mapped_column()
    name: Mapped[str] = mapped_column(String(160))
    details: Mapped[dict] = mapped_column(JSON)
