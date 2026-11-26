from uuid import UUID

from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base


class ClaimSelectionCache(Base):
    __tablename__ = "claim_selection_cache"

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), primary_key=True)
    input_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    indices: Mapped[list[int]] = mapped_column(JSON)
