from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from .auth import CurrentUser, Db
from .models import Company, Organization
from .schemas import CompanyInput, CompanyPage, CompanyRead
from .security import require_write_header

router = APIRouter(prefix="/companies", tags=["Companies"])


def lock_company_writes(db: Db, organization_id: UUID) -> None:
    db.execute(select(Organization.id).where(Organization.id == organization_id).with_for_update()).scalar_one()


def owned_company(company_id: UUID, user: CurrentUser, db: Db) -> Company:
    company = db.scalar(select(Company).where(
        Company.id == company_id, Company.organization_id == user.organization_id
    ))
    if company is None:
        raise HTTPException(404, "企业不存在")
    return company


def save(company: Company, db: Db) -> Company:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint == "uq_companies_org_domain":
            raise HTTPException(409, "该域名已存在于企业库") from None
        raise
    db.refresh(company)
    return company


@router.get("", response_model=CompanyPage)
def list_companies(
    user: CurrentUser, db: Db,
    q: str = Query(default="", max_length=160, pattern=r"^[^\x00]*$"),
    page: int = Query(default=1, ge=1, le=1_000_000),
    page_size: int = Query(default=10, ge=1, le=100),
):
    filters = [Company.organization_id == user.organization_id]
    if q.strip():
        filters.append(or_(*[
            field.icontains(q.strip(), autoescape=True)
            for field in (Company.name, Company.domain, Company.country, Company.industry)
        ]))
    total = db.scalar(select(func.count()).select_from(Company).where(*filters))
    items = db.scalars(
        select(Company).where(*filters).order_by(Company.created_at.desc(), Company.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("", response_model=CompanyRead, status_code=201, dependencies=[Depends(require_write_header)])
def create(data: CompanyInput, user: CurrentUser, db: Db):
    from .saas import enforce
    lock_company_writes(db, user.organization_id)
    enforce(db, user.organization_id, "crm", "companies")
    company = Company(organization_id=user.organization_id, **data.model_dump())
    db.add(company)
    return save(company, db)


@router.get("/{company_id}", response_model=CompanyRead)
def get(company_id: UUID, user: CurrentUser, db: Db):
    return owned_company(company_id, user, db)


@router.put("/{company_id}", response_model=CompanyRead, dependencies=[Depends(require_write_header)])
def update(company_id: UUID, data: CompanyInput, user: CurrentUser, db: Db):
    lock_company_writes(db, user.organization_id)
    company = owned_company(company_id, user, db)
    for key, value in data.model_dump().items():
        setattr(company, key, value)
    return save(company, db)


@router.delete("/{company_id}", status_code=204, dependencies=[Depends(require_write_header)])
def delete(company_id: UUID, user: CurrentUser, db: Db):
    lock_company_writes(db, user.organization_id)
    db.delete(owned_company(company_id, user, db))
    db.commit()
    return Response(status_code=204)
