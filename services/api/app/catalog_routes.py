import csv
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, literal_column, or_, select

from .auth import CurrentUser, Db
from .catalog_import import csv_rows, local_score, normalize_row, source_digest
from .catalog_models import CatalogCompany as Entry, CatalogImport as Batch
from .companies import lock_company_writes
from .models import Company
from .saas_models import SaaSAudit
from .search_models import SearchCandidate
from .security import require_write_header

router = APIRouter(prefix="/catalog", tags=["Company catalog"])
WRITE = [Depends(require_write_header)]
FIELDS = {"name", "domain", "country", "industry", "notes"}
CONFIG = literal_column("'simple'::regconfig")


class ImportInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    request_id: UUID
    source_label: str = Field(min_length=1, max_length=200, pattern=r"^[^\x00]+$")
    source_type: Literal["authorized_dataset", "synthetic"]
    usage_authorized: Literal[True]
    content: str = Field(min_length=1, max_length=4_000_000)
    mapping: dict[str, str] = Field(max_length=5)


class ReviewInput(BaseModel):
    decision: Literal["approve", "reject"]


class MatchInput(BaseModel):
    product: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00]+$")
    ids: list[UUID] = Field(default_factory=list, max_length=100)
    country: str = Field(default="", max_length=80, pattern=r"^[^\x00]*$")


class CrmInput(BaseModel):
    request_id: UUID
    confirmation: Literal[True]
    link_company_id: UUID | None = None


class IdentityInput(BaseModel):
    canonical_id: UUID
    evidence: str = Field(min_length=12, max_length=1000, pattern=r"^[^\x00]+$")


def admin(user):
    if user.role != "admin":
        raise HTTPException(403, "Administrator required")


def import_rows(body):
    try:
        if len(body.content.encode("utf-8")) > 4_000_000 or "\0" in body.content or not body.source_label.strip():
            raise ValueError
        columns, reader = csv_rows(body.content)
        if ("name" not in body.mapping or not body.mapping.keys() <= FIELDS
                or not set(body.mapping.values()) <= set(columns)
                or len(set(body.mapping.values())) != len(body.mapping)):
            raise ValueError
        return columns, reader
    except (ValueError, csv.Error):
        raise HTTPException(422, "Invalid CSV, source, or field mapping") from None


def batch_data(batch):
    return {key: getattr(batch, key) for key in
            ("id", "status", "source", "summary", "created_at", "actor_id", "reviewer_id")}


def entry_data(row):
    return {key: getattr(row, key) for key in
            ("id", "line", "import_id", "name", "domain", "country", "industry", "notes", "error",
             "canonical_id", "identity_review", "updated_at")}


def owned_batch(db, user, identity, *, lock=False):
    query = select(Batch).where(Batch.id == identity, Batch.organization_id == user.organization_id)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Import not found")
    return row


@router.post("/imports/preview", dependencies=WRITE)
def preview(body: ImportInput, user: CurrentUser):
    admin(user)
    columns, reader = import_rows(body)
    rows = []
    try:
        for line, row in zip(range(2, 12), reader):
            try:
                rows.append({"line": line, "fields": normalize_row(row, body.mapping)})
            except (ValidationError, ValueError):
                rows.append({"line": line, "error": "invalid_company_fields"})
    except csv.Error:
        raise HTTPException(422, "Malformed CSV") from None
    return {"columns": columns, "rows": rows, "sha256": source_digest(body.content)}


@router.post("/imports", dependencies=WRITE, status_code=202)
def submit(body: ImportInput, user: CurrentUser, db: Db):
    admin(user)
    import_rows(body)
    org = user.organization_id
    source = {"label": body.source_label.strip(), "type": body.source_type,
              "mapping": body.mapping, "sha256": source_digest(body.content), "contract_version": 1}
    lock_company_writes(db, org)
    prior = db.scalar(select(Batch).where(Batch.organization_id == org, Batch.request_id == body.request_id))
    if prior:
        if prior.actor_id != user.id or prior.source != source:
            raise HTTPException(409, "Import request conflict")
        return batch_data(prior)
    pending = db.scalar(select(func.count()).select_from(Batch).where(
        Batch.organization_id == org, Batch.status == "queued"))
    if pending >= 5:
        raise HTTPException(429, "Import queue is full")
    batch = Batch(organization_id=org, actor_id=user.id, request_id=body.request_id,
                  source=source, payload=body.content, status="queued")
    db.add(batch)
    db.commit()
    return batch_data(batch)


@router.get("/imports")
def imports(user: CurrentUser, db: Db):
    admin(user)
    return [batch_data(row) for row in db.scalars(select(Batch).where(
        Batch.organization_id == user.organization_id).order_by(Batch.created_at.desc()).limit(50))]


@router.get("/imports/{identity}")
def import_detail(identity: UUID, user: CurrentUser, db: Db, failed: bool = False,
                  after: int = Query(0, ge=0)):
    admin(user)
    batch = owned_batch(db, user, identity)
    query = select(Entry).where(Entry.organization_id == user.organization_id,
                                Entry.import_id == identity, Entry.line > after)
    if failed:
        query = query.where(Entry.error.is_not(None))
    rows = db.scalars(query.order_by(Entry.line).limit(101)).all()
    return {**batch_data(batch), "rows": [entry_data(row) for row in rows[:100]],
            "next": rows[99].line if len(rows) > 100 else None}


@router.post("/imports/{identity}/review", dependencies=WRITE)
def review(identity: UUID, body: ReviewInput, user: CurrentUser, db: Db):
    admin(user)
    batch = owned_batch(db, user, identity, lock=True)
    if batch.status != "review":
        raise HTTPException(409, "Import is not awaiting review")
    if body.decision == "approve" and not batch.summary["valid"]:
        raise HTTPException(409, "No valid rows")
    batch.status = "approved" if body.decision == "approve" else "rejected"
    batch.reviewer_id = user.id
    db.commit()
    return batch_data(batch)


def visible(user):
    return select(Entry).join(Batch, (Entry.import_id == Batch.id) & (Entry.organization_id == Batch.organization_id)).where(
        Entry.organization_id == user.organization_id, Batch.status == "approved", Entry.error.is_(None),
        Batch.source["type"].as_string() == "authorized_dataset",
    )


@router.get("/companies")
def companies(user: CurrentUser, db: Db, q: str = Query("", max_length=160, pattern=r"^[^\x00]*$"),
              country: str = Query("", max_length=80, pattern=r"^[^\x00]*$"),
              industry: str = Query("", max_length=100, pattern=r"^[^\x00]*$"),
              domain: str = Query("", max_length=253, pattern=r"^[^\x00]*$"),
              page: int = Query(1, ge=1, le=100000)):
    query = visible(user).where(Entry.canonical_id.is_(None))
    if q.strip():
        query = query.where(or_(Entry.search_vector.op("@@")(func.websearch_to_tsquery(CONFIG, q)),
                                Entry.name.icontains(q.strip(), autoescape=True),
                                Entry.domain.icontains(q.strip(), autoescape=True)))
    if country:
        query = query.where(func.lower(Entry.country) == country.lower())
    if industry:
        query = query.where(func.lower(Entry.industry) == industry.lower())
    if domain:
        query = query.where(Entry.domain == domain.lower())
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(query.order_by(Entry.name, Entry.id).offset((page - 1) * 25).limit(25))
    return {"items": [entry_data(row) for row in rows], "total": total, "page": page, "page_size": 25}


@router.post("/match", dependencies=WRITE)
def match(body: MatchInput, user: CurrentUser, db: Db):
    query = visible(user).where(Entry.canonical_id.is_(None))
    if body.country:
        query = query.where(func.lower(Entry.country) == body.country.lower())
    if body.ids:
        query = query.where(Entry.id.in_(body.ids))
    else:
        query = query.where(Entry.search_vector.op("@@")(func.plainto_tsquery(CONFIG, body.product)))
    rows = db.scalars(query.order_by(Entry.id).limit(100))
    return sorted((local_score(row, body.product) for row in rows), key=lambda row: -row["score"])


@router.get("/companies/{identity}")
def detail(identity: UUID, user: CurrentUser, db: Db):
    query = visible(user)
    row = db.scalar(query.where(Entry.id == identity))
    if row is None:
        raise HTTPException(404, "Company not found")
    root = row.canonical_id or row.id
    aliases = db.scalars(query.where(or_(Entry.id == root, Entry.canonical_id == root)).order_by(Entry.id).limit(100))
    entries = [entry_data(item) for item in aliases]
    batches = db.scalars(select(Batch).where(Batch.organization_id == user.organization_id,
                                           Batch.id.in_({item["import_id"] for item in entries})))
    possible = [func.lower(Entry.name) == row.name.lower()]
    if row.domain:
        possible.append(Entry.domain == row.domain)
    matches = db.scalars(query.where(Entry.id != root, Entry.canonical_id.is_(None), or_(*possible))
                         .order_by(Entry.id).limit(25))
    domains = {item["domain"] for item in entries if item["domain"]}
    research = db.execute(select(SearchCandidate.job_id, SearchCandidate.normalized_host).where(
        SearchCandidate.organization_id == user.organization_id,
        SearchCandidate.normalized_host.in_(domains),
        SearchCandidate.source_type.in_(("authorized", "wikidata", "deepseek_search")),
    ).distinct().order_by(SearchCandidate.normalized_host, SearchCandidate.job_id).limit(25)).mappings()
    return {**entry_data(row), "identity_records": entries, "possible_duplicates": [entry_data(item) for item in matches],
            "research_jobs": [dict(candidate) for candidate in research],
            "sources": [{"id": batch.id, **batch.source} for batch in batches]}


@router.post("/companies/{identity}/identity", dependencies=WRITE)
def link_identity(identity: UUID, body: IdentityInput, user: CurrentUser, db: Db):
    admin(user)
    lock_company_writes(db, user.organization_id)
    if body.canonical_id == identity or len(body.evidence.strip()) < 12:
        raise HTTPException(422, "A different company and review evidence are required")
    query = visible(user)
    row = db.scalar(query.where(Entry.id == identity))
    target = db.scalar(query.where(Entry.id == body.canonical_id))
    if row is None or target is None:
        raise HTTPException(404, "Company not found")
    if row.canonical_id or target.canonical_id or db.scalar(query.where(Entry.canonical_id == identity).limit(1)):
        raise HTTPException(409, "Select an unlinked record and a canonical company")
    row.canonical_id = target.id
    row.identity_review = {"actor_id": str(user.id), "evidence": body.evidence.strip()}
    db.commit()
    return entry_data(row)


@router.post("/companies/{identity}/crm", dependencies=WRITE)
def publish_crm(identity: UUID, body: CrmInput, user: CurrentUser, db: Db):
    from .saas import enforce

    admin(user)
    org = user.organization_id
    lock_company_writes(db, org)
    row = db.scalar(visible(user).where(Entry.id == identity, Entry.canonical_id.is_(None)))
    if row is None:
        raise HTTPException(404, "Canonical company not found")
    prior = db.scalar(select(SaaSAudit).where(
        SaaSAudit.organization_id == org, SaaSAudit.operation_id == body.request_id,
    ))
    if prior:
        if (prior.actor_id != user.id or prior.action != "catalog_crm_review"
                or prior.details["catalog_id"] != str(identity)
                or prior.details["link_company_id"] != body.model_dump(mode="json")["link_company_id"]):
            raise HTTPException(409, "CRM review request conflict")
        return prior.details
    linked = db.scalar(select(SaaSAudit).where(
        SaaSAudit.organization_id == org, SaaSAudit.action == "catalog_crm_review",
        SaaSAudit.details["catalog_id"].as_string() == str(identity),
    ).limit(1))
    if linked:
        raise HTTPException(409, "Company already reviewed into CRM")
    criteria = [func.lower(Company.name) == row.name.lower()]
    if row.domain:
        criteria.append(Company.domain == row.domain)
    duplicates = db.scalars(select(Company).where(Company.organization_id == org, or_(*criteria))).all()
    if body.link_company_id is not None:
        company = next((item for item in duplicates if item.id == body.link_company_id), None)
        if company is None:
            raise HTTPException(422, "The CRM record is not a matching organization company")
    elif duplicates:
        raise HTTPException(409, "A CRM match exists. Review and specify its ID")
    else:
        enforce(db, org, "crm", "companies")
        company = Company(organization_id=org, name=row.name, domain=row.domain,
                          country=row.country, industry=row.industry, notes="")
        db.add(company)
        db.flush()
    source = owned_batch(db, user, row.import_id).source
    record = {"catalog_id": str(identity), "company_id": str(company.id), "line": row.line,
              "import_id": str(row.import_id), "source_sha256": source["sha256"],
              "link_company_id": body.model_dump(mode="json")["link_company_id"]}
    db.add(SaaSAudit(organization_id=org, actor_id=user.id, operation_id=body.request_id,
                     action="catalog_crm_review", details=record))
    db.commit()
    return record
