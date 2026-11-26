"""Tenant-scoped trade records, evidence and monitoring."""
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, JSON, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


class TradeBatch(Record, Base):
    __tablename__ = "trade_batches"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "request_id"),
        ForeignKeyConstraint(["organization_id", "actor_id"], ["users.organization_id", "users.id"]),
        Index("ix_trade_queue", "status", "created_at"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    actor_id: Mapped[UUID] = mapped_column()
    request_id: Mapped[UUID] = mapped_column()
    source: Mapped[dict] = mapped_column(JSON)
    payload: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))
    summary: Mapped[dict] = mapped_column(JSON, default=dict)


class TradeRecord(Record, Base):
    __tablename__ = "trade_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "scope", "fingerprint"),
        Index("ix_trade_filters", "organization_id", "scope", "hs_code", "trade_date"),
        Index("ix_trade_importer_date", "organization_id", "scope", text("(details ->> 'importer_key')"),
              text("trade_date DESC"), "id"),
        Index("ix_trade_exporter_date", "organization_id", "scope", text("(details ->> 'exporter_key')"),
              text("trade_date DESC"), "id"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    scope: Mapped[str] = mapped_column(String(20))
    fingerprint: Mapped[str] = mapped_column(String(64))
    hs_code: Mapped[str] = mapped_column(String(10))
    hs_version: Mapped[str] = mapped_column(String(24))
    product: Mapped[str] = mapped_column(String(500))
    origin: Mapped[str] = mapped_column(String(2))
    destination: Mapped[str] = mapped_column(String(2))
    direction: Mapped[str] = mapped_column(String(6))
    trade_date: Mapped[date] = mapped_column(Date)
    details: Mapped[dict] = mapped_column(JSON)


class TradeEvidence(Record, Base):
    __tablename__ = "trade_evidence"
    __table_args__ = (
        UniqueConstraint("organization_id", "batch_id", "line"),
        ForeignKeyConstraint(["organization_id", "batch_id"], ["trade_batches.organization_id", "trade_batches.id"]),
        ForeignKeyConstraint(["organization_id", "trade_id"], ["trade_records.organization_id", "trade_records.id"]),
        Index("ix_trade_evidence_record", "organization_id", "trade_id"),
    )
    organization_id: Mapped[UUID] = mapped_column()
    batch_id: Mapped[UUID] = mapped_column()
    trade_id: Mapped[UUID] = mapped_column()
    line: Mapped[int] = mapped_column()
    locator: Mapped[str] = mapped_column(String(250))


class TradeIdentity(Record, Base):
    __tablename__ = "trade_identities"
    __table_args__ = (
        UniqueConstraint("organization_id", "party_key"),
        ForeignKeyConstraint(["organization_id", "catalog_id"], ["catalog_companies.organization_id", "catalog_companies.id"]),
        ForeignKeyConstraint(["organization_id", "actor_id"], ["users.organization_id", "users.id"]),
    )
    organization_id: Mapped[UUID] = mapped_column()
    party_key: Mapped[str] = mapped_column(String(64))
    catalog_id: Mapped[UUID] = mapped_column()
    actor_id: Mapped[UUID] = mapped_column()
    evidence: Mapped[str] = mapped_column(Text)


class TradeSubscription(Record, Base):
    __tablename__ = "trade_subscriptions"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        ForeignKeyConstraint(["organization_id", "user_id"], ["users.organization_id", "users.id"]),
    )
    organization_id: Mapped[UUID] = mapped_column()
    user_id: Mapped[UUID] = mapped_column()
    scope: Mapped[str] = mapped_column(String(20))
    filters: Mapped[dict] = mapped_column(JSON)


class TradeAlert(Record, Base):
    __tablename__ = "trade_alerts"
    __table_args__ = (
        UniqueConstraint("organization_id", "subscription_id", "trade_id"),
        ForeignKeyConstraint(["organization_id", "subscription_id"], ["trade_subscriptions.organization_id", "trade_subscriptions.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["organization_id", "trade_id"], ["trade_records.organization_id", "trade_records.id"]),
    )
    organization_id: Mapped[UUID] = mapped_column()
    subscription_id: Mapped[UUID] = mapped_column()
    trade_id: Mapped[UUID] = mapped_column()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
