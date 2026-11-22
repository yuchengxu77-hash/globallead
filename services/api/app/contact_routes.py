from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from email_validator import validate_email
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, field_validator, model_validator
from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert

from .auth import CurrentUser, Db
from .companies import owned_company
from .sales_common import WRITE, Page, PageSize, Reference, Short, Strict, activity, admin, current, get_owned, page_of
from .sales_models import Contact, ContactPreference, ContactSuppression
from .search_state import database_now

router = APIRouter(prefix="/contacts", tags=["Sales contacts"])
Verification = Literal["unknown", "unverified", "verified", "invalid", "opted_out"]


class ContactFields(Strict):
    full_name: Short = ""
    job_title: Short = ""
    department: Annotated[Short, Field(max_length=120)] = ""
    business_email: str | None = Field(default=None, max_length=254)
    phone: Annotated[Short, Field(max_length=60)] = ""
    country: Annotated[Short, Field(max_length=80)] = ""
    preferred_language: Annotated[Short, Field(max_length=24)] = ""
    source_type: Literal["manual", "authorized_business", "authorized_material"]
    source_reference: Reference
    collection_purpose: Annotated[Reference, Field(max_length=300)]
    lawful_basis_reference: Reference = ""

    @field_validator("business_email")
    @classmethod
    def normalize(cls, address):
        if not address:
            return None
        return validate_email(address.strip(), check_deliverability=False).normalized

    @model_validator(mode="after")
    def require_source(self):
        if not self.source_reference or not self.collection_purpose:
            raise ValueError("请填写联系人来源和用途")
        return self


class ContactCreate(ContactFields):
    company_id: UUID


class ContactEdit(ContactFields):
    version: int = Field(ge=1)


class PreferenceInput(Strict):
    version: int = Field(ge=1)
    channel: Literal["email", "phone"]
    status: Literal["unknown", "allowed", "blocked", "opted_out"]
    basis: Reference
    reason: Reference


class VerificationInput(Strict):
    version: int = Field(ge=1)
    status: Literal["unknown", "unverified", "verified", "invalid"]
    reference: Reference = ""


class VersionInput(Strict):
    version: int = Field(ge=1)


def endpoint_digest(contact, channel):
    endpoint = contact.business_email if channel == "email" else "".join(c for c in contact.phone if c.isdigit())
    return sha256(endpoint.encode()).hexdigest() if endpoint else None


def permission_digest(contact, digest):
    if not digest:
        return None
    context = "\0".join((digest, contact.source_type, contact.source_reference,
                         contact.collection_purpose, contact.lawful_basis_reference))
    return sha256(context.encode()).hexdigest()


def contact_gate(db, contact, channel="email"):
    if not contact:
        return "no_contact"
    if contact.archived:
        return "archived"
    digest = endpoint_digest(contact, channel)
    rule = db.scalar(select(ContactPreference).where(
        ContactPreference.organization_id == contact.organization_id, ContactPreference.company_id == contact.company_id,
        ContactPreference.contact_id == contact.id, ContactPreference.channel == channel,
    ).order_by(ContactPreference.created_at.desc(), ContactPreference.id.desc()).limit(1))
    suppressed = digest and db.scalar(select(ContactSuppression.id).where(
        ContactSuppression.organization_id == contact.organization_id, ContactSuppression.channel == channel,
        ContactSuppression.endpoint_digest == digest,
    ))
    return _gate_status(contact, channel, digest, rule, suppressed)


def _gate_status(contact, channel, digest, rule, suppressed):
    if contact.archived:
        return "archived"
    if suppressed or (rule and rule.status in ("blocked", "opted_out")):
        return "suppressed"
    if (not digest or not contact.lawful_basis_reference or not rule or rule.status != "allowed"
            or rule.endpoint_digest != permission_digest(contact, digest)):
        return "permission_unknown"
    if channel == "email" and contact.verification_status != "verified":
        return "unverified"
    return "allowed"


@router.get("")
def list_contacts(user: CurrentUser, db: Db, company_id: UUID | None = None,
                  q: str = Query("", max_length=160, pattern=r"^[^\x00]*$"),
                  job_title: str = Query("", max_length=160, pattern=r"^[^\x00]*$"),
                  verification: Verification | None = None, archived: bool = False,
                  page: Page = 1, page_size: PageSize = 20):
    query = select(Contact).where(Contact.organization_id == user.organization_id, Contact.archived == archived)
    if company_id:
        owned_company(company_id, user, db)
        query = query.where(Contact.company_id == company_id)
    if q:
        query = query.where(or_(Contact.full_name.icontains(q, autoescape=True),
                                Contact.business_email.icontains(q, autoescape=True)))
    if job_title:
        query = query.where(Contact.job_title.icontains(job_title, autoescape=True))
    if verification:
        query = query.where(Contact.verification_status == verification)
    result = page_of(db, query.order_by(Contact.created_at.desc(), Contact.id.desc()), page, page_size)
    rows = result["items"]
    if not rows:
        return result
    digests = {row.id: endpoint_digest(row, "email") for row in rows}
    current_rules = db.scalars(select(ContactPreference).where(
        ContactPreference.organization_id == user.organization_id,
        ContactPreference.contact_id.in_(digests), ContactPreference.channel == "email",
    ).distinct(ContactPreference.contact_id).order_by(
        ContactPreference.contact_id, ContactPreference.created_at.desc(), ContactPreference.id.desc(),
    )).all()
    rules = {record.contact_id: record for record in current_rules}
    suppressed = set(db.scalars(select(ContactSuppression.endpoint_digest).where(
        ContactSuppression.organization_id == user.organization_id, ContactSuppression.channel == "email",
        ContactSuppression.endpoint_digest.in_({digest for digest in digests.values() if digest}),
    )))
    result["items"] = [
        {**{column.name: getattr(row, column.name) for column in Contact.__table__.columns},
         "email_eligibility": _gate_status(row, "email", digests[row.id], rules.get(row.id), digests[row.id] in suppressed)}
        for row in rows
    ]
    return result


@router.post("", dependencies=WRITE, status_code=201)
def create_contact(body: ContactCreate, user: CurrentUser, db: Db):
    from .saas import enforce, lock_organization
    lock_organization(db, user.organization_id)
    enforce(db, user.organization_id, "crm", "contacts")
    owned_company(body.company_id, user, db)
    row = Contact(organization_id=user.organization_id, created_by=user.id, collected_at=database_now(db),
                  verification_status="unverified" if body.business_email else "unknown",
                  verification_reference="", **body.model_dump())
    db.add(row)
    db.flush()
    activity(db, user, row.company_id, "contact_created", contact_id=row.id)
    db.commit()
    db.refresh(row)
    return row


@router.get("/{identity}")
def contact_detail(identity: UUID, user: CurrentUser, db: Db):
    row = get_owned(db, user, Contact, identity)
    history = db.scalars(select(ContactPreference).where(
        ContactPreference.organization_id == user.organization_id, ContactPreference.company_id == row.company_id,
        ContactPreference.contact_id == identity,
    ).order_by(ContactPreference.created_at.desc(), ContactPreference.id.desc()).limit(50)).all()
    return {"contact": row, "email_eligibility": contact_gate(db, row),
            "phone_eligibility": contact_gate(db, row, "phone"),
            "preferences": [{"id": p.id, "channel": p.channel, "status": p.status, "basis": p.basis,
                             "reason": p.reason, "actor_id": p.created_by, "created_at": p.created_at} for p in history]}


@router.patch("/{identity}", dependencies=WRITE)
def edit_contact(identity: UUID, body: ContactEdit, user: CurrentUser, db: Db):
    row = get_owned(db, user, Contact, identity, lock=True)
    current(row, body.version)
    if row.archived:
        raise HTTPException(409, "联系人已归档")
    if row.business_email != body.business_email:
        row.verification_status = "unverified" if body.business_email else "unknown"
        row.verification_reference = ""
        row.last_verified_at = None
    for field, value in body.model_dump(exclude={"version"}).items():
        setattr(row, field, value)
    row.version += 1
    activity(db, user, row.company_id, "contact_updated", contact_id=row.id)
    db.commit()
    db.refresh(row)
    return row


@router.post("/{identity}/preference", dependencies=WRITE)
def preference(identity: UUID, body: PreferenceInput, user: CurrentUser, db: Db):
    admin(user)
    row = get_owned(db, user, Contact, identity, lock=True)
    current(row, body.version)
    digest = endpoint_digest(row, body.channel)
    if row.anonymized or not body.reason or not body.basis:
        raise HTTPException(422, "请填写有效的联系偏好依据与原因")
    if body.status in ("allowed", "unknown") and (row.archived or contact_gate(db, row, body.channel) == "suppressed"):
        raise HTTPException(409, "当前联系限制不可通过修改偏好解除")
    if body.status == "allowed" and (
        not row.lawful_basis_reference or not digest
    ):
        raise HTTPException(409, "当前联系方式无法设为允许联系")
    if digest and body.status in ("opted_out", "blocked"):
        db.execute(insert(ContactSuppression).values(
            organization_id=user.organization_id, created_by=user.id, channel=body.channel, endpoint_digest=digest,
        ).on_conflict_do_nothing(constraint="uq_contact_suppressions_endpoint"))
    if body.channel == "email" and body.status == "opted_out":
        row.verification_status = "opted_out"
    if body.channel == "email" and body.status != "allowed":
        from .mail_workflow import cancel_pending
        cancel_pending(db, user.organization_id, contact_id=row.id, code="contact_permission_changed")
    db.add(ContactPreference(
        organization_id=user.organization_id, company_id=row.company_id, contact_id=row.id,
        created_by=user.id, endpoint_digest=permission_digest(row, digest), **body.model_dump(exclude={"version"}),
    ))
    row.version += 1
    activity(db, user, row.company_id, "contact_preference", f"{body.channel} · {body.status}", contact_id=row.id)
    db.commit()
    return contact_detail(identity, user, db)


@router.post("/{identity}/verification", dependencies=WRITE)
def verification(identity: UUID, body: VerificationInput, user: CurrentUser, db: Db):
    admin(user)
    row = get_owned(db, user, Contact, identity, lock=True)
    current(row, body.version)
    if row.archived or row.verification_status == "opted_out":
        raise HTTPException(409, "此联系人不可修改邮箱核验")
    if body.status == "verified" and (not row.business_email or not body.reference):
        raise HTTPException(422, "已核验需要邮箱及人工核验证明")
    row.verification_status, row.verification_reference = body.status, body.reference
    row.last_verified_at = database_now(db) if body.status == "verified" else None
    row.version += 1
    activity(db, user, row.company_id, "contact_verification", body.status, contact_id=row.id)
    db.commit()
    db.refresh(row)
    return row


@router.post("/{identity}/{action}", dependencies=WRITE)
def archive_contact(identity: UUID, action: Literal["archive", "anonymize"], body: VersionInput,
                    user: CurrentUser, db: Db):
    admin(user)
    row = get_owned(db, user, Contact, identity, lock=True)
    current(row, body.version)
    row.archived = True
    from .mail_workflow import cancel_pending
    cancel_pending(db, user.organization_id, contact_id=row.id, code="contact_archived")
    if action == "anonymize":
        from .mail_models import EmailSendJob
        from .sales_models import OutreachDraft

        row.anonymized = True
        for field in ("full_name", "job_title", "department", "phone", "country", "preferred_language",
                      "source_reference", "lawful_basis_reference", "collection_purpose", "verification_reference"):
            setattr(row, field, "")
        row.business_email = None
        row.last_verified_at = None
        db.execute(update(EmailSendJob).where(
            EmailSendJob.organization_id == user.organization_id, EmailSendJob.contact_id == row.id,
        ).values(recipient_digest=None, approved_digest=None, privacy_review=True))
        db.execute(update(ContactPreference).where(
            ContactPreference.organization_id == user.organization_id, ContactPreference.contact_id == row.id,
        ).values(endpoint_digest=None))
        db.execute(update(OutreachDraft).where(
            OutreachDraft.organization_id == user.organization_id, OutreachDraft.contact_id == row.id,
        ).values(approved_recipient_digest=None))
    row.version += 1
    activity(db, user, row.company_id, "contact_" + action, contact_id=row.id)
    db.commit()
    db.refresh(row)
    return row
