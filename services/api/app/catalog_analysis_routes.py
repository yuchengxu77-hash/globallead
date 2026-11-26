"""Company-list AI analysis reuses reviewed evidence, model accounting and cache."""
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from .auth import CurrentUser, Db
from .catalog_models import CatalogCompany, CatalogImport
from .catalog_routes import admin, company_research, visible
from .catalog_quality import DatasetPermission
from .sales_common import WRITE

router = APIRouter(prefix="/catalog", tags=["Company list analysis"])


class ListAnalysisInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[UUID] = Field(min_length=1, max_length=20)
    model: Literal["deepseek-flash", "deepseek-v4-pro", "auto"] = "auto"


class ResearchSeedInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    product: str = Field(min_length=2, max_length=120, pattern=r"^[^\x00]+$")


@router.post("/companies/{identity}/research-seed", dependencies=WRITE, status_code=201)
def research_seed(identity: UUID, body: ResearchSeedInput, user: CurrentUser, db: Db):
    from .companies import lock_company_writes
    from .search_models import SearchCandidate, SearchJob
    from .saas_models import SaaSAudit

    admin(user)
    lock_company_writes(db, user.organization_id)
    company = db.scalar(visible(user).where(CatalogCompany.id == identity, CatalogCompany.canonical_id.is_(None)))
    if company is None:
        raise HTTPException(404, "Company not found")
    if not company.domain:
        raise HTTPException(409, "Reviewed company domain required")
    prior = db.scalar(select(SearchJob).where(SearchJob.organization_id == user.organization_id,
                                             SearchJob.request_id == body.request_id))
    if prior:
        candidate = db.scalar(select(SearchCandidate).where(SearchCandidate.organization_id == user.organization_id,
                                                            SearchCandidate.job_id == prior.id))
        if (prior.created_by != user.id or prior.product_keyword != body.product or candidate is None
                or (candidate.identity_assessment or {}).get("catalog_id") != str(identity)):
            raise HTTPException(409, "Research seed request conflict")
    else:
        prior = SearchJob(organization_id=user.organization_id, created_by=user.id, request_id=body.request_id,
                          product_keyword=body.product, target_countries=[company.country] if company.country else [],
                          target_customer_types=[], budget_limit=0, status="completed",
                          current_stage="result_processing", progress=100)
        db.add(prior)
        db.flush()
        candidate = SearchCandidate(organization_id=user.organization_id, job_id=prior.id,
            website_url=f"https://{company.domain}/", normalized_host=company.domain,
            company_name=company.name, candidate_type="unknown", source_type="catalog_seed",
            identity_assessment={"catalog_id": str(identity), "import_id": str(company.import_id),
                                 "source_line": company.line, "identity_verified": False})
        db.add(candidate)
        db.flush()
        db.add(SaaSAudit(organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
            action="catalog_research_seed", details={"catalog_id": str(identity), "candidate_id": str(candidate.id)}))
        db.commit()
    return {"job_id": prior.id, "candidate_id": candidate.id, "search_calls": 0,
            "collection_status": "website_permission_and_evidence_review_required"}


@router.post("/analyze-list", dependencies=WRITE)
def analyze_list(body: ListAnalysisInput, user: CurrentUser, db: Db):
    from .analysis_routes import ModelAnalysisInput, preview_deepseek
    from .deepseek import credential_owner
    from .saas_models import SaaSAudit

    admin(user)
    if credential_owner() and user.email != credential_owner():
        raise HTTPException(403, "此 DeepSeek 凭据仅供指定管理员使用")
    ids = list(dict.fromkeys(body.ids))
    companies = db.scalars(visible(user).where(CatalogCompany.id.in_(ids),
                                              CatalogCompany.canonical_id.is_(None))).all()
    if len(companies) != len(ids):
        raise HTTPException(404, "Reviewed organization company not found")
    research = company_research(db, user.organization_id, ids)
    sources = {batch.id: batch.source for batch in db.scalars(select(CatalogImport).where(
        CatalogImport.organization_id == user.organization_id,
        CatalogImport.id.in_([row.import_id for row in companies])))}
    results = []
    for row in companies:
        permission = sources[row.import_id].get("permission")
        links = research.get(row.id, [])
        if permission is None or not DatasetPermission.model_validate(permission).current() or not permission["ai_allowed"]:
            result = {"status": "blocked", "reason": "dataset_ai_permission_required"}
        elif not links:
            result = {"status": "blocked", "reason": "reviewed_company_evidence_required"}
        else:
            candidate, _ = links[0]
            try:
                result = {"status": "completed", **preview_deepseek(candidate.job_id, candidate.id,
                          ModelAnalysisInput(model=body.model), user, db)}
            except HTTPException as error:
                db.rollback()
                result = {"status": "blocked", "reason": str(error.detail)}
        results.append({"id": str(row.id), **result})
    operation_id = uuid4()
    db.add(SaaSAudit(organization_id=user.organization_id, actor_id=user.id, operation_id=operation_id,
                     action="catalog_list_analysis", details={"companies": [
                         {"id": item["id"], "status": item["status"], "reason": item.get("reason")}
                         for item in results]}))
    db.commit()
    return {"operation_id": operation_id, "items": results, "search_calls": 0}
