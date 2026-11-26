from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import select

from .auth import CurrentUser, Db
from .catalog_models import CatalogCompany
from .catalog_outreach_models import CatalogOutreach
from .catalog_routes import CrmInput, admin, product_profile, record_crm_review, visible
from .companies import lock_company_writes
from .outreach_routes import RuleBasedDraftProvider, draft_event
from .saas import enforce
from .sales_common import Label, Strict, WRITE, get_owned
from .sales_models import EmailTemplate, OutreachDraft

router = APIRouter(prefix="/catalog/companies/{catalog_id}/outreach", tags=["Catalog outreach"])


class PrepareInput(Strict):
    product_id: UUID
    template_id: UUID
    sender_name: Label
    sender_company: Label
    tone: Literal["professional", "concise"] = "professional"


class ReviewInput(Strict):
    decision: Literal["approve", "reject"]
    link_company_id: UUID | None = None


class DraftContext(Strict):
    product_name: str
    product_description: str
    tone: str
    contact_id: None = None


def owned_company(catalog_id, user, db):
    company = db.scalar(visible(user).where(CatalogCompany.id == catalog_id, CatalogCompany.canonical_id.is_(None)))
    if company is None:
        raise HTTPException(404, "Reviewed canonical company not found")
    return company


def read(row):
    return {"id": row.id, "status": row.status, "draft": row.draft, "result": row.result}


@router.get("")
def list_drafts(catalog_id: UUID, user: CurrentUser, db: Db):
    admin(user)
    owned_company(catalog_id, user, db)
    return [read(row) for row in db.scalars(select(CatalogOutreach).where(
        CatalogOutreach.organization_id == user.organization_id, CatalogOutreach.catalog_id == catalog_id,
    ).order_by(CatalogOutreach.created_at.desc(), CatalogOutreach.id).limit(30))]


@router.post("", dependencies=WRITE, status_code=201)
def prepare(catalog_id: UUID, body: PrepareInput, user: CurrentUser, db: Db):
    admin(user)
    enforce(db, user.organization_id, "drafts")
    company = owned_company(catalog_id, user, db)
    profile = product_profile(db, user, body.product_id)
    template = get_owned(db, user, EmailTemplate, body.template_id, lock=True)
    if template.archived:
        raise HTTPException(409, "Template is archived")
    context = DraftContext(product_name=profile.name, product_description=profile.details["specifications"], tone=body.tone)
    values = {"company_name": company.name, "product_name": profile.name,
              "product_category": profile.details["category"], "target_market": company.country,
              "sender_name": body.sender_name, "sender_company": body.sender_company}
    try:
        output = RuleBasedDraftProvider().render(template, values, context, [])
    except ValueError:
        raise HTTPException(422, "Rendered draft is invalid") from None
    row = CatalogOutreach(organization_id=user.organization_id, catalog_id=catalog_id, created_by=user.id,
                          template_id=template.id, template_version=template.version, status="review",
                          draft=output.model_dump())
    db.add(row)
    db.commit()
    return read(row)


@router.post("/{draft_id}/review", dependencies=WRITE)
def review(catalog_id: UUID, draft_id: UUID, body: ReviewInput, user: CurrentUser, db: Db):
    admin(user)
    lock_company_writes(db, user.organization_id)
    row = db.scalar(select(CatalogOutreach).where(
        CatalogOutreach.id == draft_id, CatalogOutreach.organization_id == user.organization_id,
        CatalogOutreach.catalog_id == catalog_id,
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Draft not found")
    if row.status != "review":
        if (row.status == "transferred" and body.decision == "approve"
                and row.result["link_company_id"] == (str(body.link_company_id) if body.link_company_id else None)):
            return read(row)
        raise HTTPException(409, "Draft review is already complete")
    row.reviewed_by = user.id
    if body.decision == "reject":
        row.status = "rejected"
    else:
        enforce(db, user.organization_id, "drafts")
        template = get_owned(db, user, EmailTemplate, row.template_id, lock=True)
        if template.archived or template.version != row.template_version:
            raise HTTPException(409, "Template has changed. Generate a new draft for review")
        result = record_crm_review(catalog_id, CrmInput(
            request_id=draft_id, confirmation=True, link_company_id=body.link_company_id,
        ), user, db)
        draft = OutreachDraft(organization_id=user.organization_id, company_id=UUID(result["company_id"]),
                              created_by=row.created_by, template_id=row.template_id,
                              template_version=row.template_version, evidence_references=[],
                              status="draft", **row.draft)
        db.add(draft)
        db.flush()
        draft_event(db, user, draft, "draft_generated")
        row.result = {**result, "draft_id": str(draft.id)}
        row.status = "transferred"
    db.commit()
    return read(row)
