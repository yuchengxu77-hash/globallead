import csv
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Integer, cast, delete, func, literal, literal_column, or_, select, tuple_, union_all
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from .analysis_evidence import EvidenceBundleBuilder
from .auth import CurrentUser, Db
from .autonomous_search import application_terms, contains_product, product_terms
from .candidate_review_models import CandidateReview
from .catalog_import import RELATED_FIELDS, csv_rows, local_score, normalize_row, source_digest, source_row
from .catalog_models import CatalogCompany as Entry, CatalogFavorite, CatalogImport as Batch, CatalogSourceRow
from .catalog_quality import DatasetPermission, permitted_source
from .companies import lock_company_writes
from .industry_scoring import EVIDENCE_FIELDS, scorer
from .models import Company
from .product_models import ProductProfile
from .saas_models import SaaSAudit
from .search_models import SearchCandidate
from .security import require_write_header
from .trade_models import TradeBatch, TradeEvidence, TradeIdentity, TradeRecord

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
    source_namespace: str | None = Field(None, pattern=r"^[a-z0-9][a-z0-9._-]{0,79}$")
    kind: Literal["companies", "contacts", "products", "leads"] = "companies"
    permission: DatasetPermission | None = None


class ReviewInput(BaseModel):
    decision: Literal["approve", "reject"]


class MatchInput(BaseModel):
    product: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00]+$")
    include_applications: bool = False
    ids: list[UUID] = Field(default_factory=list, max_length=100)
    country: str = Field(default="", max_length=80, pattern=r"^[^\x00]*$")
    product_id: UUID | None = None
    language: Literal["zh", "en"] = "zh"


class HSCandidate(BaseModel):
    code: str = Field(pattern=r"^(?:[0-9]{2}|[0-9]{4}|[0-9]{6}|[0-9]{8}|[0-9]{10})$")
    version: str = Field(min_length=1, max_length=24)
    conditions: str = Field(min_length=1, max_length=500)
    source: str = Field(min_length=1, max_length=500)


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00]+$")
    specifications: str = Field(default="", max_length=2000)
    applications: str = Field(default="", max_length=1000)
    process: str = Field(default="", max_length=600)
    category: str = Field(default="", max_length=160)
    hs_candidates: list[HSCandidate] = Field(default_factory=list, max_length=20)


class CrmInput(BaseModel):
    request_id: UUID
    confirmation: Literal[True]
    link_company_id: UUID | None = None


class IdentityInput(BaseModel):
    canonical_id: UUID
    evidence: str = Field(min_length=12, max_length=1000, pattern=r"^[^\x00]+$")


class ResearchIdentityInput(BaseModel):
    candidate_id: UUID
    evidence_id: UUID
    rationale: str = Field(min_length=12, max_length=1000, pattern=r"^[^\x00]+$")


class QualityReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    evidence: str = Field(min_length=12, max_length=1000, pattern=r"^[^\x00]+$")
    registration_id: str = Field(default="", max_length=200)
    address: str = Field(default="", max_length=1000)


def admin(user):
    if user.role != "admin":
        raise HTTPException(403, "Administrator required")


def import_rows(body):
    try:
        if len(body.content.encode("utf-8")) > 4_000_000 or "\0" in body.content or not body.source_label.strip():
            raise ValueError
        columns, reader = csv_rows(body.content)
        if body.source_type == "authorized_dataset" and (
            body.kind == "leads" or "identity_status" in columns
        ) and (body.permission is None or not body.permission.current()):
            raise ValueError("Missing current dataset permission")
        if body.permission and not body.permission.current():
            raise ValueError("Expired dataset permission")
        if body.kind != "companies":
            if body.mapping or not body.source_namespace or not {"company_id", *RELATED_FIELDS[body.kind]} <= set(columns):
                raise ValueError
        elif ("name" not in body.mapping or not body.mapping.keys() <= FIELDS
                or not set(body.mapping.values()) <= set(columns)
                or len(set(body.mapping.values())) != len(body.mapping)):
            raise ValueError
        if body.source_namespace and "company_id" not in columns:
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
             "canonical_id", "identity_review", "identity_status", "quality_details", "updated_at")}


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
                fields = normalize_row(row, body.mapping) if body.kind == "companies" else {}
                if body.source_namespace:
                    fields.update(source_row(row, body.kind))
                rows.append({"line": line, "fields": fields})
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
    if body.source_namespace:
        source.update(kind=body.kind, namespace=body.source_namespace, contract_version=2)
    if body.permission:
        source["permission"] = body.permission.model_dump(mode="json")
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
    kind = batch.source.get("kind", "companies")
    if kind != "companies":
        statement = select(CatalogSourceRow).where(CatalogSourceRow.organization_id == user.organization_id,
                                                     CatalogSourceRow.import_id == identity, CatalogSourceRow.line > after)
        if failed:
            statement = statement.where(CatalogSourceRow.details["validation_error"].as_string().is_not(None))
        rows = db.scalars(statement.order_by(CatalogSourceRow.line).limit(101)).all()
        return {**batch_data(batch), "rows": [
            {"id": row.id, "line": row.line, "kind": kind, "fields": row.details,
             "external_company_id": row.external_company_id, "error": row.details.get("validation_error")}
            for row in rows[:100]], "next": rows[99].line if len(rows) > 100 else None}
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


def visible(user, *, include_leads=False):
    return select(Entry).join(Batch, (Entry.import_id == Batch.id) & (Entry.organization_id == Batch.organization_id)).where(
        Entry.organization_id == user.organization_id, Batch.status == "approved", Entry.error.is_(None),
        Batch.source["type"].as_string() == "authorized_dataset",
        permitted_source(Batch.source),
        *([] if include_leads else [Entry.identity_status != "lead"]),
    )


@router.get("/quality-records")
def quality_records(user: CurrentUser, db: Db, kind: Literal["leads", "contacts"] = "leads",
                    after: UUID | None = None):
    admin(user)
    row = CatalogSourceRow
    query = select(row).join(Batch, (Batch.id == row.import_id) & (Batch.organization_id == row.organization_id)).where(
        row.organization_id == user.organization_id, row.kind == kind, row.scope == "authorized_dataset",
        Batch.status == "approved", permitted_source(Batch.source),
        row.details["validation_error"].as_string().is_(None))
    if after:
        query = query.where(row.id > after)
    rows = db.scalars(query.order_by(row.id).limit(51)).all()
    return {"items": [{"id": item.id, "import_id": item.import_id, "line": item.line,
                       "namespace": item.namespace, "company_id": item.external_company_id or None,
                       "details": item.details, "counts_as_company": False} for item in rows[:50]],
            "next": rows[49].id if len(rows) > 50 else None}


@router.post("/companies/{identity}/quality-review", dependencies=WRITE)
def review_quality(identity: UUID, body: QualityReviewInput, user: CurrentUser, db: Db):
    from .catalog_quality import identity_quality
    admin(user)
    lock_company_writes(db, user.organization_id)
    row = db.scalar(visible(user).where(Entry.id == identity, Entry.canonical_id.is_(None)))
    if row is None:
        raise HTTPException(404, "Company not found")
    details = {**row.quality_details, "registration_id": body.registration_id,
               "address": body.address, "review_evidence": body.evidence, "reviewer_id": str(user.id)}
    # Re-evaluate signals after human review, preserving branch restrictions.
    status = identity_quality(row.name, row.domain, row.country, {**details, "identity_status": ""})
    if status != "confirmed":
        raise HTTPException(409, "Independent company identity signal required")
    row.identity_status, row.quality_details = status, details
    db.add(SaaSAudit(organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
                     action="catalog_quality_review", details={"catalog_id": str(identity), **details}))
    db.commit()
    return entry_data(row)


@router.get("/overview")
def overview(user: CurrentUser, db: Db):
    approved = visible(user).with_only_columns(
        Entry.id, Entry.canonical_id, Entry.domain, Entry.country, Entry.industry).subquery()
    root = approved.c.canonical_id.is_(None)
    totals = db.execute(select(
        func.count(), func.count().filter(root),
        func.count().filter(root, approved.c.domain.is_not(None), approved.c.domain != "",
                            approved.c.country != "", approved.c.industry != ""),
    ).select_from(approved)).one()
    org = user.organization_id
    trades = db.execute(select(TradeRecord.scope, func.count()).where(
        TradeRecord.organization_id == org).group_by(TradeRecord.scope)).all()
    distributions = {}
    for field in ("country", "industry"):
        column = approved.c[field]
        count = func.count()
        distributions[field] = [dict(value=value, count=n) for value, n in db.execute(
            select(column, count).where(root).group_by(column).order_by(count.desc(), column).limit(20))]
    imports = {}
    sources = {}
    pending_review_rows = 0
    for label, model in (("catalog", Batch), ("trade", TradeBatch)):
        scope = model.source["type"].as_string()
        imports[label] = [dict(scope=source, status=status, count=n) for source, status, n in db.execute(
            select(scope, model.status, func.count()).where(model.organization_id == org)
            .group_by(scope, model.status))]
        name = model.source["label"].as_string()
        count = func.count()
        sources[label] = [dict(scope=source, label=title, batches=n) for source, title, n in db.execute(
            select(scope, name, count).where(model.organization_id == org)
            .group_by(scope, name).order_by(count.desc(), name).limit(20))]
        pending_review_rows += db.scalar(select(func.coalesce(func.sum(
            cast(model.summary["valid"].as_string(), Integer)), 0)).where(
                model.organization_id == org, model.status == "review"))
    tiers = visible(user, include_leads=True).with_only_columns(Entry.id, Entry.identity_status).where(
        Entry.canonical_id.is_(None)).subquery()
    identity_tiers = dict(db.execute(select(tiers.c.identity_status, func.count()).group_by(tiers.c.identity_status)).all())
    return {"company_count": totals[1], "company_rows": totals[0], "identity_tiers": identity_tiers,
            "valid_enterprises": identity_tiers.get("confirmed", 0),
            "complete_companies": totals[2], "merged_duplicate_rows": totals[0] - totals[1],
            "trades": dict(trades), "distributions": distributions, "imports": imports,
            "sources": sources, "pending_review_rows": pending_review_rows}


def product_query(user):
    return select(ProductProfile).where(ProductProfile.organization_id == user.organization_id,
                                        ProductProfile.owner_id == user.id)


def product_data(row):
    return {"id": row.id, "name": row.name, **row.details}


@router.get("/products")
def products(user: CurrentUser, db: Db, after: UUID | None = None):
    statement = product_query(user)
    if after is not None:
        statement = statement.where(ProductProfile.id > after)
    rows = db.scalars(statement.order_by(ProductProfile.id).limit(51)).all()
    return {"items": [product_data(row) for row in rows[:50]], "next": rows[49].id if len(rows) > 50 else None}


@router.post("/products", dependencies=WRITE, status_code=201)
def create_product(body: ProductInput, user: CurrentUser, db: Db):
    row = ProductProfile(organization_id=user.organization_id, owner_id=user.id, name=body.name,
                         details=body.model_dump(exclude={"name"}))
    db.add(row)
    db.commit()
    return product_data(row)


def product_profile(db, user, product_id):
    row = db.scalar(product_query(user).where(ProductProfile.id == product_id))
    if row is None:
        raise HTTPException(404, "Product not found")
    return row


@router.put("/products/{product_id}", dependencies=WRITE)
def update_product(product_id: UUID, body: ProductInput, user: CurrentUser, db: Db):
    row = product_profile(db, user, product_id)
    row.name = body.name
    row.details = body.model_dump(exclude={"name"})
    db.commit()
    return product_data(row)


def usable_trade(org):
    return select(TradeEvidence.id).join(TradeBatch, (TradeBatch.id == TradeEvidence.batch_id)
        & (TradeBatch.organization_id == TradeEvidence.organization_id)).where(
            TradeEvidence.organization_id == org, TradeEvidence.trade_id == TradeRecord.id,
            TradeBatch.source["type"].as_string() == "authorized_dataset", TradeBatch.status == "completed",
            permitted_source(TradeBatch.source)).correlate(TradeRecord).exists()


def company_trades(db, org, companies):
    if not companies:
        return {}
    keys = select(func.coalesce(Entry.canonical_id, Entry.id).label("company_id"), TradeIdentity.party_key).join(
        TradeIdentity, (TradeIdentity.organization_id == Entry.organization_id)
        & (TradeIdentity.catalog_id == Entry.id)).where(
        Entry.organization_id == org,
        or_(Entry.id.in_(companies), Entry.canonical_id.in_(companies)),
    ).subquery()
    statements = []
    for role in ("importer", "exporter"):
        matches = select(TradeRecord.id, TradeRecord.hs_code, TradeRecord.product, TradeRecord.direction,
                         TradeRecord.origin, TradeRecord.trade_date, TradeRecord.details).where(
            TradeRecord.organization_id == org, TradeRecord.scope == "authorized_dataset",
            usable_trade(org),
            TradeRecord.details.op("->>")(literal_column(f"'{role}_key'")) == keys.c.party_key,
        ).order_by(TradeRecord.trade_date.desc(), TradeRecord.id).limit(10).lateral()
        statements.append(select(keys.c.company_id, literal(role).label("party_role"), matches).join_from(
            keys, matches, literal_column("true")))
    matches = union_all(*statements).subquery()
    result = {}
    for row in db.execute(select(matches).order_by(matches.c.trade_date.desc(), matches.c.id)).mappings():
        records = result.setdefault(row["company_id"], {})
        current = records.get(row["id"])
        direction = "import" if row["party_role"] == "importer" else "export"
        if current is not None and current["direction"] != direction:
            current["direction"] = "unknown"
        elif current is None and len(records) < 20:
            records[row["id"]] = {
                "id": str(row["id"]), "hs_code": row["hs_code"], "product_desc": row["product"],
                "direction": direction, "importer": row["details"]["importer"],
                "exporter": row["details"]["exporter"], "exporter_country": row["origin"],
                "date": row["trade_date"].isoformat(), "source_type": "customs", "scope": "authorized_dataset",
            }
    return result


def company_research(db, org, company_ids):
    if not company_ids:
        return {}
    links = db.scalars(select(SaaSAudit).where(
        SaaSAudit.organization_id == org, SaaSAudit.action == "catalog_research_link",
        SaaSAudit.details["catalog_id"].as_string().in_([str(identity) for identity in company_ids]),
    ).order_by(SaaSAudit.created_at.desc()).limit(300)).all()
    lookup = {UUID(link.details["candidate_id"]): link.details for link in links}
    decision = select(CandidateReview.decision).where(
        CandidateReview.organization_id == org, CandidateReview.candidate_id == SearchCandidate.id,
        CandidateReview.job_id == SearchCandidate.job_id, CandidateReview.fixture.is_(False),
    ).order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1).scalar_subquery()
    candidates = db.scalars(select(SearchCandidate).where(
        SearchCandidate.organization_id == org, SearchCandidate.id.in_(lookup), decision == "confirmed")).all()
    bundles = EvidenceBundleBuilder().build_many(db, org, candidates, {})
    linked = {}
    for candidate in candidates:
        bundle = bundles.get(candidate.id)
        link = lookup[candidate.id]
        if bundle and any(str(item.evidence_id) == link["evidence_id"] for item in bundle.items):
            linked.setdefault(UUID(link["catalog_id"]), []).append((candidate, bundle))
    return linked


def company_products(db, org, ids):
    if not ids:
        return {}
    row = CatalogSourceRow
    keys = select(func.coalesce(Entry.canonical_id, Entry.id).label("company_id"),
                  row.namespace, row.external_company_id).join(
        row, (row.catalog_id == Entry.id) & (row.organization_id == Entry.organization_id),
    ).where(Entry.organization_id == org, row.scope == "authorized_dataset",
            or_(Entry.id.in_(ids), Entry.canonical_id.in_(ids))).distinct().subquery()
    products = select(row.details["product_name"].as_string().label("name")).join(
        Batch, (Batch.id == row.import_id) & (Batch.organization_id == row.organization_id),
    ).where(row.organization_id == org, row.scope == "authorized_dataset", row.kind == "products",
            Batch.status == "approved", permitted_source(Batch.source), row.namespace == keys.c.namespace,
            row.external_company_id == keys.c.external_company_id,
            row.details["product_name"].as_string().is_not(None),
    ).distinct().order_by("name").limit(20).lateral()
    result = {}
    for company_id, name in db.execute(select(keys.c.company_id, products.c.name).join_from(
        keys, products, literal_column("true"),
    )):
        result.setdefault(company_id, set()).add(name)
    return result


def related_product_match(org, terms):
    """Correlate approved product occurrences to a canonical company before LIMIT."""
    identity = aliased(CatalogSourceRow)
    occurrence = aliased(CatalogSourceRow)
    member = aliased(Entry)
    source = aliased(Batch)
    return select(occurrence.id).select_from(member).join(
        identity, (identity.catalog_id == member.id) & (identity.organization_id == member.organization_id),
    ).join(occurrence, (occurrence.namespace == identity.namespace)
           & (occurrence.external_company_id == identity.external_company_id)
           & (occurrence.organization_id == identity.organization_id)).join(
        source, (source.id == occurrence.import_id) & (source.organization_id == occurrence.organization_id),
    ).where(member.organization_id == org, func.coalesce(member.canonical_id, member.id) == Entry.id,
            identity.kind == "companies", identity.scope == "authorized_dataset",
            occurrence.kind == "products", occurrence.scope == "authorized_dataset", source.status == "approved",
            permitted_source(source.source),
            or_(*(occurrence.details["product_name"].as_string().icontains(term, autoescape=True)
                  for term in terms))).correlate(Entry).exists()


@router.get("/companies")
def companies(user: CurrentUser, db: Db, q: str = Query("", max_length=160, pattern=r"^[^\x00]*$"),
              country: str = Query("", max_length=80, pattern=r"^[^\x00]*$"),
              industry: str = Query("", max_length=100, pattern=r"^[^\x00]*$"),
              domain: str = Query("", max_length=253, pattern=r"^[^\x00]*$"),
              favorites: bool = False, page: int = Query(1, ge=1, le=100000),
              identity_status: Literal["confirmed", "candidate", "lead"] | None = None):
    query = visible(user, include_leads=identity_status == "lead").where(Entry.canonical_id.is_(None))
    if identity_status:
        query = query.where(Entry.identity_status == identity_status)
    saved = select(func.coalesce(Entry.canonical_id, Entry.id)).join(
        CatalogFavorite, (CatalogFavorite.organization_id == Entry.organization_id)
        & (CatalogFavorite.company_id == Entry.id),
    ).where(CatalogFavorite.organization_id == user.organization_id, CatalogFavorite.user_id == user.id)
    if favorites:
        query = query.where(Entry.id.in_(saved))
    if q.strip():
        query = query.where(or_(Entry.search_vector.op("@@")(func.websearch_to_tsquery(CONFIG, q)),
                                Entry.name.icontains(q.strip(), autoescape=True),
                                Entry.domain.icontains(q.strip(), autoescape=True),
                                related_product_match(user.organization_id, [q.strip()])))
    if country:
        query = query.where(func.lower(Entry.country) == country.lower())
    if industry:
        query = query.where(func.lower(Entry.industry) == industry.lower())
    if domain:
        query = query.where(Entry.domain == domain.lower())
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.execute(query.add_columns(Entry.id.in_(saved).label("favorite"))
                      .order_by(Entry.name, Entry.id).offset((page - 1) * 25).limit(25))
    return {"items": [{**entry_data(row), "favorite": favorite} for row, favorite in rows],
            "total": total, "page": page, "page_size": 25}


@router.put("/companies/{identity}/favorite", dependencies=WRITE)
def favorite(identity: UUID, user: CurrentUser, db: Db, saved: bool):
    # Serialize with identity merges so the selected root remains valid.
    lock_company_writes(db, user.organization_id)
    row = db.scalar(visible(user).where(Entry.id == identity))
    if row is None:
        raise HTTPException(404, "Catalog company not found")
    root = row.canonical_id or row.id
    if saved:
        db.execute(insert(CatalogFavorite).values(
            organization_id=user.organization_id, user_id=user.id, company_id=root,
        ).on_conflict_do_nothing())
    else:
        companies = select(Entry.id).where(Entry.organization_id == user.organization_id,
                                          or_(Entry.id == root, Entry.canonical_id == root))
        db.execute(delete(CatalogFavorite).where(
            CatalogFavorite.organization_id == user.organization_id, CatalogFavorite.user_id == user.id,
            CatalogFavorite.company_id.in_(companies),
        ))
    db.commit()
    return {"favorite": saved}


@router.post("/match", dependencies=WRITE)
def match(body: MatchInput, user: CurrentUser, db: Db):
    profile = product_profile(db, user, body.product_id) if body.product_id else None
    product = profile.name if profile else body.product
    terms = product_terms(product)
    query = visible(user).where(Entry.canonical_id.is_(None))
    if body.country:
        query = query.where(func.lower(Entry.country) == body.country.lower())
    if body.ids:
        query = query.where(Entry.id.in_(body.ids))
    else:
        searchable = (*terms, *(application_terms(product) if body.include_applications else ()))
        phrases = [Entry.search_vector.op("@@")(func.phraseto_tsquery(CONFIG, term)) for term in searchable]
        phrases.append(related_product_match(user.organization_id, terms))
        if body.include_applications:
            party_company = aliased(Entry)
            descriptions = [func.to_tsvector(CONFIG, TradeRecord.product).op("@@")(
                func.phraseto_tsquery(CONFIG, term)) for term in terms]
            trade_companies = select(func.coalesce(party_company.canonical_id, party_company.id)).join(
                TradeIdentity, TradeIdentity.catalog_id == party_company.id,
            ).join(
                TradeRecord, (TradeRecord.organization_id == TradeIdentity.organization_id)
                & (TradeRecord.details.op("->>")(literal_column("'importer_key'")) == TradeIdentity.party_key),
            ).where(party_company.organization_id == user.organization_id,
                    TradeIdentity.organization_id == user.organization_id,
                    TradeRecord.scope == "authorized_dataset", usable_trade(user.organization_id), or_(*descriptions))
            phrases.insert(0, Entry.id.in_(trade_companies))
        query = query.where(or_(*phrases)).order_by(phrases[0].desc())
    rows = db.scalars(query.order_by(Entry.id).limit(100)).all()
    trade = company_trades(db, user.organization_id, [row.id for row in rows])
    research = company_research(db, user.organization_id, [row.id for row in rows])
    products = company_products(db, user.organization_id, [row.id for row in rows])
    engine = scorer()
    results = []
    for row in rows:
        local = local_score(row, product)
        target_country = body.country or engine.kb.normalize_country(row.country) or "DE"
        history = list(trade.get(row.id, {}).values())
        relevant_history = [record for record in history if record["direction"] != "unknown"
                            and contains_product(record["product_desc"], terms)]
        purchasing_records = [record["id"] for record in relevant_history if record["direction"] == "import"]
        items = [item for _, bundle in research.get(row.id, []) for item in bundle.items][:32]
        evidence = [{"id": str(item.evidence_id), "field": EVIDENCE_FIELDS[item.field], "claim": item.excerpt,
                     "source_url": item.source_url, "source_type": "company_website",
                     "verified": item.verification_status == "verified", "retrieved_at": item.fetched_at.isoformat()}
                    for item in items]
        result = engine.score_case({
            "industry": "industrial_auto_parts",
            "language": body.language,
            "user_profile": {"product": {"name": product, **({
                "specifications": [profile.details["specifications"]],
                "applications": [profile.details["applications"]],
                "description": " ".join((profile.details["category"], profile.details["process"])),
            } if profile else {})},
                             "target_countries": [target_country]},
            "candidate": {"id": str(row.id), "name": row.name, "country": row.country,
                          "description": " ".join(filter(None, (row.industry, row.notes))),
                          "trade_history": relevant_history,
                          "evidence": evidence,
                          "main_products": list(dict.fromkeys(
                              [item.excerpt for item in items if item.field == "product_category_observed"]
                              + sorted(products.get(row.id, ()))[:20]
                          ))},
        })
        classification = result["classification"]
        relationship = classification["relationship"]
        website_purchase = any(item.field == "procurement_statement_observed"
                               and item.verification_status == "verified" and contains_product(item.excerpt, terms)
                               for item in items)
        recommended = (row.identity_status == "confirmed" and (bool(purchasing_records) or website_purchase)
                       and relationship not in {"competitor", "supplier"})
        if recommended and relationship in {"unrelated", "unknown"}:
            relationship = "customer"
        applications = [term for term in application_terms(product)
                        if contains_product(f"{row.industry} {row.notes}", [term])]
        acquisition_classification = "verified_buyer" if recommended else (
            "competitor" if relationship in {"competitor", "supplier"} else (
                "high_potential" if row.identity_status == "confirmed" and applications
                and relationship in {"customer", "channel_customer"} else "needs_validation"))
        results.append({**local, "scores": result["scores"], "trade_history": history,
                        "acquisition_classification": acquisition_classification,
                        "classification": classification, "relationship": relationship,
                        "summary": result["explanation"]["summary"] if relationship == classification["relationship"] else (
                            "产品采购线索来自已关联进口记录或已核验的官网采购声明。"
                            if body.language == "zh" else
                            "Purchase evidence comes from linked import records or a verified website procurement statement."
                        ),
                        "recommended": recommended, "purchase_record_ids": purchasing_records,
                        "website_purchase_evidence": website_purchase, "reviewed_evidence_count": len(items),
                        "identity_status": row.identity_status,
                        "evidence_layers": {
                            "purchase_facts": {"trade_record_ids": purchasing_records,
                                               "website_evidence_ids": [str(item.evidence_id) for item in items
                                                if item.field == "procurement_statement_observed"
                                                and item.verification_status == "verified"
                                                and contains_product(item.excerpt, terms)]},
                            "company_products": sorted(products.get(row.id, ())),
                            "application_matches": applications,
                            "inference": {"relationship": relationship, "scores": result["scores"]},
                        },
                        "target_market": target_country, "market_explicit": bool(body.country)})
    return sorted(results, key=lambda row: (not row["recommended"], -row["scores"]["priority"], str(row["id"])))


@router.get("/companies/{identity}")
def detail(identity: UUID, user: CurrentUser, db: Db):
    query = visible(user, include_leads=True)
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
        SearchCandidate.source_type.in_(("authorized", "wikidata", "deepseek_search", "catalog_seed")),
    ).distinct().order_by(SearchCandidate.normalized_host, SearchCandidate.job_id).limit(25)).mappings()
    locator = CatalogSourceRow
    keys = select(locator.namespace, locator.external_company_id).where(
        locator.organization_id == user.organization_id, locator.scope == "authorized_dataset",
        locator.catalog_id.in_(item["id"] for item in entries),
    ).distinct().subquery()
    sources = db.execute(select(locator, Batch.source).join(Batch, (locator.import_id == Batch.id)
        & (locator.organization_id == Batch.organization_id)).where(
        locator.organization_id == user.organization_id, locator.scope == "authorized_dataset",
        locator.kind.in_(("contacts", "products") if user.role == "admin" else ("products",)),
        Batch.status == "approved",
        tuple_(locator.namespace, locator.external_company_id).in_(select(keys.c.namespace, keys.c.external_company_id)),
    ).order_by(locator.id).limit(100)).all()
    reviewed = company_research(db, user.organization_id, [root]).get(root, [])
    return {**entry_data(row), "identity_records": entries, "possible_duplicates": [entry_data(item) for item in matches],
            "research_jobs": [dict(candidate) for candidate in research],
            "reviewed_research": [{"job_id": candidate.job_id, "candidate_id": candidate.id,
                                   "normalized_host": candidate.normalized_host} for candidate, _ in reviewed],
            "sources": [{"id": batch.id, **batch.source} for batch in batches],
            "related_records": [{"id": item.id, "kind": item.kind, "external_id": item.external_id,
                                 "line": item.line, "source": source, "fields": item.details}
                                for item, source in sources]}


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
    conflicts = {field: {"canonical": getattr(target, field), "source": getattr(row, field)}
                 for field in ("name", "domain", "country", "industry", "notes")
                 if getattr(target, field) and getattr(row, field)
                 and getattr(row, field) != getattr(target, field)}
    row.identity_review = {"actor_id": str(user.id), "evidence": body.evidence.strip(), "conflicts": conflicts}
    db.add(SaaSAudit(organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
                     action="catalog_identity_merge",
                     details={"source_id": str(row.id), "canonical_id": str(target.id), **row.identity_review}))
    db.commit()
    return entry_data(row)


@router.post("/companies/{identity}/research", dependencies=WRITE)
def link_research(identity: UUID, body: ResearchIdentityInput, user: CurrentUser, db: Db):
    admin(user)
    lock_company_writes(db, user.organization_id)
    catalog = db.scalar(visible(user).where(Entry.id == identity, Entry.canonical_id.is_(None)))
    candidate = db.scalar(select(SearchCandidate).where(
        SearchCandidate.organization_id == user.organization_id, SearchCandidate.id == body.candidate_id,
        SearchCandidate.source_type.in_(("authorized", "wikidata", "deepseek_search", "catalog_seed")),
    ))
    if catalog is None or candidate is None:
        raise HTTPException(404, "Company or research candidate not found")
    decision = db.scalar(select(CandidateReview.decision).where(
        CandidateReview.organization_id == user.organization_id, CandidateReview.candidate_id == candidate.id,
        CandidateReview.job_id == candidate.job_id, CandidateReview.fixture.is_(False),
    ).order_by(CandidateReview.created_at.desc(), CandidateReview.id.desc()).limit(1))
    if decision != "confirmed":
        raise HTTPException(409, "Confirm the research candidate first")
    bundle = EvidenceBundleBuilder().build(db, candidate, lock=True)
    if not any(item.evidence_id == body.evidence_id and item.field == "company_name_observed"
               for item in bundle.items):
        raise HTTPException(409, "Select current company-name evidence")
    prior = db.scalar(select(SaaSAudit).where(
        SaaSAudit.organization_id == user.organization_id, SaaSAudit.action == "catalog_research_link",
        SaaSAudit.details["candidate_id"].as_string() == str(candidate.id),
    ).limit(1))
    if prior:
        if prior.details["catalog_id"] != str(identity):
            raise HTTPException(409, "Research candidate already linked")
        return prior.details
    record = {"catalog_id": str(catalog.id), "candidate_id": str(candidate.id), "job_id": str(candidate.job_id),
              "evidence_id": str(body.evidence_id), "rationale": body.rationale.strip()}
    db.add(SaaSAudit(organization_id=user.organization_id, actor_id=user.id, operation_id=uuid4(),
                     action="catalog_research_link", details=record))
    db.commit()
    return record


@router.post("/companies/{identity}/crm", dependencies=WRITE)
def publish_crm(identity: UUID, body: CrmInput, user: CurrentUser, db: Db):
    result = record_crm_review(identity, body, user, db)
    db.commit()
    return result


def record_crm_review(identity, body, user, db):
    from .saas import enforce

    admin(user)
    org = user.organization_id
    lock_company_writes(db, org)
    row = db.scalar(visible(user).where(Entry.id == identity, Entry.canonical_id.is_(None)))
    if row is None:
        raise HTTPException(404, "Canonical company not found")
    if row.identity_status != "confirmed":
        raise HTTPException(409, "Reliable company identity required before CRM review")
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
    return record
