import csv
import json
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from itertools import islice
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_, select

from .auth import CurrentUser, Db
from .catalog_import import source_digest
from .catalog_quality import DatasetPermission
from .catalog_models import CatalogCompany, CatalogImport
from .catalog_routes import admin, usable_trade
from .companies import lock_company_writes
from .deepseek import DEFAULT_MODEL, DeepSeekError, complete_json
from .deepseek_usage import usage_recorder
from .industry_scoring import SCORING_VERSION, scorer
from .security import require_write_header
from .trade_import import HS, read_rows
from .trade_models import TradeAlert, TradeBatch, TradeEvidence, TradeIdentity, TradeRecord, TradeSubscription

router = APIRouter(prefix="/trade", tags=["Trade"])
WRITE = [Depends(require_write_header)]
Scope = Literal["authorized_dataset", "synthetic"]
Direction = Literal["import", "export"]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    scope: Scope = "authorized_dataset"
    hs_code: str | None = Field(None, pattern=HS)
    hs_version: str | None = Field(None, pattern=r"^[A-Z0-9._-]{1,24}$")
    keyword: str | None = Field(None, max_length=120, pattern=r"^[^\x00]*$")
    country: str | None = Field(None, pattern=r"^[A-Z]{2}$")
    direction: Direction | None = None
    start: date | None = None
    end: date | None = None
    party: str | None = Field(None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def valid_dates(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("Invalid date range")
        return self


class RecordFilters(Filters):
    page: int = Field(1, ge=1, le=10000)


class ImportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    source_type: Scope
    source_label: str = Field(min_length=1, max_length=200, pattern=r"^[^\x00]+$")
    source_namespace: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,79}$")
    usage_authorized: Literal[True]
    require_review: bool = False
    content: str = Field(min_length=1, max_length=4_000_000)
    format: Literal["native", "cleaning_engine"] = "native"
    permission: DatasetPermission | None = None
    hs_code: str | None = Field(None, pattern=HS)
    hs_version: str | None = Field(None, pattern=r"^[A-Z0-9._-]{1,24}$")
    direction: Direction | None = None

    def source(self):
        if not self.source_label.strip() or (self.format == "cleaning_engine" and
                not all((self.hs_code, self.hs_version, self.direction))):
            raise HTTPException(422, "Source label and cleaning-engine classification are required")
        source = {"type": self.source_type, "label": self.source_label.strip(), "namespace": self.source_namespace,
                "format": self.format, "hs_code": self.hs_code, "hs_version": self.hs_version,
                "direction": self.direction, "sha256": source_digest(self.content), "usage_authorized": True}
        if self.require_review:
            source["require_review"] = True
        if self.permission:
            if not self.permission.current():
                raise HTTPException(422, "Dataset permission expired")
            source["permission"] = self.permission.model_dump(mode="json")
            source["require_review"] = True
        return source


class TradeReview(BaseModel):
    decision: Literal["approve", "reject"]


class IdentityInput(BaseModel):
    catalog_id: UUID
    evidence: str = Field(min_length=12, max_length=1000, pattern=r"^[^\x00]+$")


class ScoreInput(BaseModel):
    product: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00]+$")
    role: Literal["importer", "exporter"]
    explain_with_deepseek: bool = False


def query(org, filters):
    row = TradeRecord
    stmt = select(row).where(row.organization_id == org, row.scope == filters.scope)
    if filters.scope == "authorized_dataset":
        stmt = stmt.where(usable_trade(org))
    if filters.hs_code:
        stmt = stmt.where(row.hs_code.startswith(filters.hs_code))
    if filters.hs_version:
        stmt = stmt.where(row.hs_version == filters.hs_version)
    if filters.keyword:
        stmt = stmt.where(row.product.icontains(filters.keyword, autoescape=True))
    if filters.country:
        stmt = stmt.where(or_(row.origin == filters.country, row.destination == filters.country))
    if filters.direction:
        stmt = stmt.where(row.direction == filters.direction)
    if filters.start:
        stmt = stmt.where(row.trade_date >= filters.start)
    if filters.end:
        stmt = stmt.where(row.trade_date <= filters.end)
    if filters.party:
        stmt = stmt.where(or_(*(row.details[f"{role}_key"].as_string() == filters.party
                                for role in ("importer", "exporter"))))
    return stmt


def row_data(row):
    return {**{key: getattr(row, key) for key in ("id", "scope", "hs_code", "hs_version", "product",
                                                 "origin", "destination", "direction", "trade_date")},
            **row.details}


def batch_data(batch):
    return {key: getattr(batch, key) for key in ("id", "status", "source", "summary", "created_at")}


def inspect_import(body):
    source = body.source()
    try:
        rows = list(read_rows(body.content, source))
        if not rows:
            raise ValueError("empty_import")
    except (ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else "malformed_csv") from None
    return source, rows


@router.post("/imports/preview", dependencies=WRITE)
def preview(body: ImportInput, user: CurrentUser):
    admin(user)
    source, rows = inspect_import(body)
    return {"source": source, "count": len(rows), "sample": [fields for _, (_, _, fields) in rows[:10]]}


@router.post("/imports", dependencies=WRITE, status_code=202)
def submit(body: ImportInput, user: CurrentUser, db: Db):
    admin(user)
    source, rows = inspect_import(body)
    org = user.organization_id
    lock_company_writes(db, org)
    old = db.scalar(select(TradeBatch).where(TradeBatch.organization_id == org, TradeBatch.request_id == body.request_id))
    if old:
        if old.source != source or old.actor_id != user.id:
            raise HTTPException(409, "Import request conflict")
        return batch_data(old)
    if db.scalar(select(func.count()).select_from(TradeBatch).where(
            TradeBatch.organization_id == org, TradeBatch.status == "queued")) >= 5:
        raise HTTPException(429, "Trade import queue is full")
    batch = TradeBatch(organization_id=org, actor_id=user.id, request_id=body.request_id,
                       source=source, payload=body.content, status="review" if source.get("require_review") else "queued",
                       summary={"valid": len(rows)} if source.get("require_review") else {})
    db.add(batch)
    db.commit()
    return batch_data(batch)


@router.get("/imports")
def imports(user: CurrentUser, db: Db):
    admin(user)
    return [batch_data(row) for row in db.scalars(select(TradeBatch).where(
        TradeBatch.organization_id == user.organization_id).order_by(TradeBatch.created_at.desc()).limit(50))]


def owned_import(db, user, import_id):
    statement = select(TradeBatch).where(TradeBatch.organization_id == user.organization_id,
                                        TradeBatch.id == import_id)
    row = db.scalar(statement)
    if row is None:
        raise HTTPException(404, "Import not found")
    return row


@router.get("/imports/{import_id}")
def import_detail(import_id: UUID, user: CurrentUser, db: Db):
    admin(user)
    row = owned_import(db, user, import_id)
    sample = []
    if row.status == "review" and row.payload:
        sample = [fields for _, (_, _, fields) in islice(read_rows(row.payload, row.source), 10)]
    return {**batch_data(row), "sample": sample}


@router.post("/imports/{import_id}/review", dependencies=WRITE)
def review_import(import_id: UUID, body: TradeReview, user: CurrentUser, db: Db):
    admin(user)
    if owned_import(db, user, import_id).status != "review":
        raise HTTPException(409, "Import is not awaiting review")
    lock_company_writes(db, user.organization_id)
    row = db.scalar(select(TradeBatch).where(TradeBatch.organization_id == user.organization_id,
                                            TradeBatch.id == import_id, TradeBatch.status == "review")
                    .with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise HTTPException(409, "Import is not awaiting review")
    if body.decision == "approve":
        if db.scalar(select(func.count()).select_from(TradeBatch).where(
                TradeBatch.organization_id == user.organization_id, TradeBatch.status == "queued")) >= 5:
            raise HTTPException(429, "Trade import queue is full")
        row.status = "queued"
    else:
        row.status, row.payload = "rejected", None
    row.summary = {**row.summary, "reviewer_id": str(user.id), "decision": body.decision}
    db.commit()
    return batch_data(row)


@router.get("/records")
def records(user: CurrentUser, db: Db, filters: Annotated[RecordFilters, Query()]):
    stmt = query(user.organization_id, filters)
    rows = db.scalars(stmt.order_by(TradeRecord.trade_date.desc(), TradeRecord.id)
                      .offset((filters.page - 1) * 50).limit(51)).all()
    return {"items": [row_data(row) for row in rows[:50]], "has_more": len(rows) > 50}


def owned_record(db, org, trade_id):
    row = db.scalar(select(TradeRecord).where(TradeRecord.organization_id == org, TradeRecord.id == trade_id))
    if row is None:
        raise HTTPException(404, "Trade record not found")
    return row


@router.get("/records/{trade_id}/evidence")
def evidence(trade_id: UUID, user: CurrentUser, db: Db):
    org = user.organization_id
    owned_record(db, org, trade_id)
    return [{"batch_id": batch.id, "source": batch.source, "line": item.line, "locator": item.locator,
             "ingested_at": batch.created_at} for item, batch in db.execute(
        select(TradeEvidence, TradeBatch).join(TradeBatch, TradeBatch.id == TradeEvidence.batch_id).where(
            TradeEvidence.organization_id == org, TradeEvidence.trade_id == trade_id)
        .order_by(TradeEvidence.created_at.desc()).limit(100))]


def bounded_rows(db, org, filters):
    rows = db.scalars(query(org, filters).order_by(TradeRecord.trade_date.desc(), TradeRecord.id).limit(5001)).all()
    if len(rows) > 5000:
        raise HTTPException(422, "Narrow the trade filters to analyze at most 5,000 records")
    return rows


@router.get("/relationships")
def relationships(user: CurrentUser, db: Db, filters: Annotated[Filters, Query()]):
    rows = bounded_rows(db, user.organization_id, filters)
    nodes, edges = {}, defaultdict(int)
    for row in rows:
        product = f"{row.hs_version}:{row.hs_code}"
        nodes[product] = {"id": product, "label": row.hs_code, "kind": "product", "version": row.hs_version}
        importer, exporter = (row.details[f"{role}_key"] for role in ("importer", "exporter"))
        for role, key, country in (("importer", importer, row.destination), ("exporter", exporter, row.origin)):
            node = nodes.setdefault(key, {"id": key, "label": row.details[role], "kind": "company", "country": country,
                                          "roles": []})
            if role not in node["roles"]:
                node["roles"].append(role)
        edges[exporter, importer, product] += 1
    links = {}
    if filters.scope == "authorized_dataset" and nodes:
        links = dict(db.execute(select(TradeIdentity.party_key, TradeIdentity.catalog_id).where(
            TradeIdentity.organization_id == user.organization_id, TradeIdentity.party_key.in_(nodes))).all())
    for key, catalog_id in links.items():
        nodes[key]["catalog_id"] = catalog_id
    return {"nodes": list(nodes.values()), "records": len(rows),
            "edges": [{"exporter": origin, "importer": destination, "product": product, "records": count}
                      for (origin, destination, product), count in sorted(edges.items(), key=lambda item: -item[1])]}


@router.get("/trends")
def trends(user: CurrentUser, db: Db, filters: Annotated[Filters, Query()]):
    months = {}
    for row in bounded_rows(db, user.organization_id, filters):
        month = row.trade_date.isoformat()[:7]
        bucket = months.setdefault(month, {"month": month, "records": 0, "quantity": {}, "amount": {}})
        bucket["records"] += 1
        for metric, dimension in (("quantity", "quantity_unit"), ("amount", "currency")):
            group, value = row.details[dimension], row.details[metric]
            if group and value is not None:
                bucket[metric][group] = bucket[metric].get(group, Decimal(0)) + Decimal(value)
    previous = None
    for month in sorted(months):
        bucket = months[month]
        adjacent = previous and (int(month[:4])*12 + int(month[5:]) - int(previous["month"][:4])*12
                                 - int(previous["month"][5:]) == 1)
        bucket["change"] = None
        if adjacent:
            bucket["change"] = {"records": bucket["records"] - previous["records"]}
            for metric in ("quantity", "amount"):
                bucket["change"][metric] = {key: value - previous[metric][key]
                                            for key, value in bucket[metric].items() if key in previous[metric]}
        previous = bucket
    return [months[key] for key in sorted(months)]


@router.post("/records/{trade_id}/identity/{role}", dependencies=WRITE)
def identity(trade_id: UUID, role: Literal["importer", "exporter"], body: IdentityInput, user: CurrentUser, db: Db):
    admin(user)
    org = user.organization_id
    lock_company_writes(db, org)
    trade = owned_record(db, org, trade_id)
    if trade.scope != "authorized_dataset":
        raise HTTPException(422, "Synthetic parties cannot link to the company catalog")
    company = approved_company(db, org, body.catalog_id)
    if not company:
        raise HTTPException(404, "Approved catalog company not found")
    key = trade.details[f"{role}_key"]
    link = db.scalar(select(TradeIdentity).where(TradeIdentity.organization_id == org, TradeIdentity.party_key == key))
    if link and link.catalog_id != company.id:
        raise HTTPException(409, "Party already linked to a different catalog company")
    if link is None:
        db.add(TradeIdentity(organization_id=org, actor_id=user.id, party_key=key,
                             catalog_id=company.id, evidence=body.evidence))
    db.commit()
    return {"party_key": key, "catalog_id": company.id}


def approved_company(db, org, identity_id):
    return db.scalar(select(CatalogCompany).join(CatalogImport, CatalogImport.id == CatalogCompany.import_id).where(
        CatalogCompany.organization_id == org, CatalogCompany.id == identity_id, CatalogCompany.error.is_(None),
        CatalogImport.status == "approved", CatalogImport.source["type"].as_string() == "authorized_dataset"))


@router.post("/records/{trade_id}/score", dependencies=WRITE)
def score(trade_id: UUID, body: ScoreInput, user: CurrentUser, db: Db):
    org = user.organization_id
    row = owned_record(db, org, trade_id)
    details, role = row.details, body.role
    key = details[f"{role}_key"]
    company = None
    if row.scope == "authorized_dataset":
        link = db.scalar(select(TradeIdentity).where(TradeIdentity.organization_id == org, TradeIdentity.party_key == key))
        if link:
            company = approved_company(db, org, link.catalog_id)
            if company and company.canonical_id:
                company = approved_company(db, org, company.canonical_id) or company
    candidate = {"id": key, "name": company.name if company else details[role],
                 "country": row.destination if role == "importer" else row.origin,
                 "description": " ".join(filter(None, (company.industry, company.notes))) if company else "",
                 "trade_history": [{"id": str(row.id), "hs_code": row.hs_code, "product_desc": row.product,
                                    "direction": row.direction, "importer": details["importer"],
                                    "exporter": details["exporter"], "exporter_country": row.origin,
                                    "date": row.trade_date.isoformat(), "source_type": "customs"}],
                 "evidence": [{"id": str(row.id), "field": "procurement_signal" if role == "importer" else "products",
                               "claim": row.product, "snippet": row.product, "source_type": "customs",
                               "verified": row.scope == "authorized_dataset",
                               "retrieved_at": row.created_at.isoformat()}]}
    result = scorer().score_case({"industry": "industrial_auto_parts",
                                  "user_profile": {"product": {"name": body.product},
                                                   "target_countries": [candidate["country"]]}, "candidate": candidate})

    narrative = None
    if body.explain_with_deepseek:
        try:
            reply = complete_json(
                "Explain the trade qualification scores in plain language. Scores are heuristics, "
                "not factual claims about any company. Return JSON with one string named summary.",
                {"scores": result["scores"], "scope": row.scope, "role": role, "catalog_linked": company is not None},
                output_tokens=300, on_usage=usage_recorder(db, user, "trade_score_explanation", DEFAULT_MODEL),
            )
            payload = json.loads(reply.text)
            text = payload.get("summary") if isinstance(payload, dict) else None
            narrative = {"status": "completed", "summary": text[:1200]} if isinstance(text, str) and text.strip() else {
                "status": "invalid_response"}
        except (DeepSeekError, ValueError):
            narrative = {"status": "unavailable"}
    return {"scores": result["scores"], "explanation": result["explanation"], "scope": row.scope, "ai": narrative,
            "trade_id": row.id, "catalog_id": company.id if company else None, "version": SCORING_VERSION}


@router.post("/subscriptions", dependencies=WRITE, status_code=201)
def subscribe(filters: Filters, user: CurrentUser, db: Db):
    org = user.organization_id
    lock_company_writes(db, org)
    existing = subscriptions(user, db)
    values = filters.model_dump(mode="json", exclude={"scope"}, exclude_none=True)
    for item in existing:
        if item["scope"] == filters.scope and item["filters"] == values:
            return item
    if len(existing) >= 25:
        raise HTTPException(429, "Subscription limit reached")
    sub = TradeSubscription(organization_id=org, user_id=user.id, scope=filters.scope, filters=values)
    db.add(sub)
    db.commit()
    return {"id": sub.id, "scope": sub.scope, "filters": sub.filters}


@router.get("/subscriptions")
def subscriptions(user: CurrentUser, db: Db):
    return [{"id": sub.id, "scope": sub.scope, "filters": sub.filters} for sub in db.scalars(
        select(TradeSubscription).where(TradeSubscription.organization_id == user.organization_id,
                                        TradeSubscription.user_id == user.id))]


@router.delete("/subscriptions/{sub_id}", dependencies=WRITE, status_code=204)
def unsubscribe(sub_id: UUID, user: CurrentUser, db: Db):
    lock_company_writes(db, user.organization_id)
    sub = db.scalar(select(TradeSubscription).where(TradeSubscription.organization_id == user.organization_id,
                    TradeSubscription.user_id == user.id, TradeSubscription.id == sub_id))
    if sub is None:
        raise HTTPException(404, "Subscription not found")
    db.delete(sub)
    db.commit()


def alert_query(user):
    return select(TradeAlert, TradeRecord).join(TradeSubscription, TradeSubscription.id == TradeAlert.subscription_id
        ).join(TradeRecord, TradeRecord.id == TradeAlert.trade_id).where(
        TradeAlert.organization_id == user.organization_id, TradeSubscription.user_id == user.id)


@router.get("/alerts")
def alerts(user: CurrentUser, db: Db, page: int = Query(1, ge=1, le=10000)):
    return [{"id": alert.id, "read_at": alert.read_at, "created_at": alert.created_at, "trade": row_data(row)}
            for alert, row in db.execute(alert_query(user).order_by(TradeAlert.created_at.desc(), TradeAlert.id)
                                        .offset((page - 1) * 50).limit(50))]


@router.post("/alerts/{alert_id}/read", dependencies=WRITE, status_code=204)
def read_alert(alert_id: UUID, user: CurrentUser, db: Db):
    alert = db.scalar(alert_query(user).where(TradeAlert.id == alert_id))
    if alert is None:
        raise HTTPException(404, "Alert not found")
    if alert.read_at is None:
        alert.read_at = datetime.now(timezone.utc)
        db.commit()
