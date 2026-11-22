from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, ForeignKeyConstraint, Index, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Record


def user_key(column):
    return ForeignKeyConstraint(["organization_id", column], ["users.organization_id", "users.id"])


def company_key():
    return ForeignKeyConstraint(
        ["organization_id", "company_id"], ["companies.organization_id", "companies.id"], ondelete="CASCADE",
    )


def related_key(table, field):
    return ForeignKeyConstraint(
        ["organization_id", "company_id", field], [f"{table}.organization_id", f"{table}.company_id", f"{table}.id"],
        ondelete="CASCADE",
    )


class CompanyRecord:
    organization_id: Mapped[UUID] = mapped_column()
    company_id: Mapped[UUID] = mapped_column()
    created_by: Mapped[UUID] = mapped_column()


class Versioned:
    version: Mapped[int] = mapped_column(default=1)


class Contact(CompanyRecord, Versioned, Record, Base):
    __tablename__ = "contacts"
    __table_args__ = (company_key(), user_key("created_by"),
                      UniqueConstraint("organization_id", "company_id", "id", name="uq_contacts_scope"),
                      Index("ix_contacts_org_created", "organization_id", "created_at", "id"))
    full_name: Mapped[str] = mapped_column(String(160))
    job_title: Mapped[str] = mapped_column(String(160))
    department: Mapped[str] = mapped_column(String(120))
    business_email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str] = mapped_column(String(60))
    country: Mapped[str] = mapped_column(String(80))
    preferred_language: Mapped[str] = mapped_column(String(24))
    source_type: Mapped[str] = mapped_column(String(32))
    source_reference: Mapped[str] = mapped_column(String(500))
    collection_purpose: Mapped[str] = mapped_column(String(300))
    lawful_basis_reference: Mapped[str] = mapped_column(String(500))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verification_status: Mapped[str] = mapped_column(String(16))
    verification_reference: Mapped[str] = mapped_column(String(500))
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    anonymized: Mapped[bool] = mapped_column(Boolean, default=False)


class ContactPreference(CompanyRecord, Record, Base):
    __tablename__ = "contact_communication_preferences"
    __table_args__ = (related_key("contacts", "contact_id"), user_key("created_by"),
                      Index("ix_contact_preferences_scope", "organization_id", "company_id", "contact_id", "channel", "created_at"))
    contact_id: Mapped[UUID] = mapped_column()
    channel: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    basis: Mapped[str] = mapped_column(String(500))
    reason: Mapped[str] = mapped_column(String(500))
    endpoint_digest: Mapped[str | None] = mapped_column(String(64))


class ContactSuppression(Record, Base):
    __tablename__ = "contact_suppressions"
    __table_args__ = (user_key("created_by"),
                      UniqueConstraint("organization_id", "channel", "endpoint_digest", name="uq_contact_suppressions_endpoint"))
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    created_by: Mapped[UUID] = mapped_column()
    channel: Mapped[str] = mapped_column(String(16))
    endpoint_digest: Mapped[str] = mapped_column(String(64))


class EmailTemplate(Versioned, Record, Base):
    __tablename__ = "email_templates"
    __table_args__ = (user_key("created_by"), UniqueConstraint("organization_id", "id", name="uq_email_templates_org"),
                      Index("ix_email_templates_org_created", "organization_id", "created_at", "id"))
    organization_id: Mapped[UUID] = mapped_column()
    created_by: Mapped[UUID] = mapped_column()
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(32))
    subject_template: Mapped[str] = mapped_column(String(240))
    body_template: Mapped[str] = mapped_column(Text)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)


class OutreachDraft(CompanyRecord, Versioned, Record, Base):
    __tablename__ = "outreach_drafts"
    __table_args__ = (company_key(), user_key("created_by"), user_key("reviewed_by"),
                      related_key("contacts", "contact_id"),
                      ForeignKeyConstraint(["organization_id", "template_id"], ["email_templates.organization_id", "email_templates.id"]),
                      UniqueConstraint("organization_id", "company_id", "id", name="uq_outreach_drafts_scope"),
                      Index("ix_outreach_drafts_org_created", "organization_id", "created_at", "id"))
    contact_id: Mapped[UUID | None] = mapped_column()
    template_id: Mapped[UUID] = mapped_column()
    template_version: Mapped[int] = mapped_column()
    subject: Mapped[str] = mapped_column(String(240))
    body_text: Mapped[str] = mapped_column(Text)
    generation_method: Mapped[str] = mapped_column(String(32))
    evidence_references: Mapped[list] = mapped_column(JSON)
    missing_information: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(24))
    reviewed_by: Mapped[UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_recipient_digest: Mapped[str | None] = mapped_column(String(64))


class SalesFollowUpTask(CompanyRecord, Versioned, Record, Base):
    __tablename__ = "sales_followup_tasks"
    __table_args__ = (company_key(), user_key("created_by"), user_key("assigned_to"),
                      related_key("contacts", "contact_id"), related_key("outreach_drafts", "outreach_draft_id"),
                      UniqueConstraint("organization_id", "company_id", "id", name="uq_sales_task_scope"),
                      Index("ix_sales_followup_scope", "organization_id", "company_id", "due_at", "id"))
    contact_id: Mapped[UUID | None] = mapped_column()
    outreach_draft_id: Mapped[UUID | None] = mapped_column()
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    task_type: Mapped[str] = mapped_column(String(32))
    priority: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_to: Mapped[UUID | None] = mapped_column()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CustomerActivity(CompanyRecord, Record, Base):
    __tablename__ = "customer_activities"
    __table_args__ = (company_key(), user_key("created_by"), related_key("contacts", "contact_id"),
                      related_key("outreach_drafts", "related_draft_id"),
                      Index("ix_customer_activities_scope", "organization_id", "company_id", "activity_at", "id"))
    contact_id: Mapped[UUID | None] = mapped_column()
    related_draft_id: Mapped[UUID | None] = mapped_column()
    activity_type: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(16))
    activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revision: Mapped[dict | None] = mapped_column(JSON)


class EmailTemplateRevision(Record, Base):
    __tablename__ = "email_template_revisions"
    __table_args__ = (user_key("created_by"),
                      ForeignKeyConstraint(["organization_id", "template_id"],
                                           ["email_templates.organization_id", "email_templates.id"], ondelete="CASCADE"),
                      UniqueConstraint("organization_id", "template_id", "version", name="uq_email_template_version"))
    organization_id: Mapped[UUID] = mapped_column()
    template_id: Mapped[UUID] = mapped_column()
    created_by: Mapped[UUID] = mapped_column()
    version: Mapped[int] = mapped_column()
    content: Mapped[dict] = mapped_column(JSON)
