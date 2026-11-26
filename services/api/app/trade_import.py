import csv
import json
import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from itertools import islice
from uuid import uuid4

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from .catalog_import import csv_rows
from .companies import lock_company_writes
from .industry_scoring import scorer
from .trade_models import TradeAlert, TradeBatch, TradeEvidence, TradeRecord, TradeSubscription

HS = r"^(?:[0-9]{2}|[0-9]{4}|[0-9]{6}|[0-9]{8}|[0-9]{10})$"
COLUMNS = {"hs_code", "hs_version", "product", "origin", "destination", "direction",
           "trade_date", "importer", "exporter", "record_id"}
CLEANER_COLUMNS = {"company_name", "product_raw", "supplier", "origin_country", "destination_country",
                   "trade_date", "trade_id", "source_record_id"}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def party_key(country, name):
    return digest([country, normalized(name)])


def number(value):
    if not value:
        return None
    result = Decimal(value)
    if not result.is_finite() or not 0 <= result < 10**18 or result.as_tuple().exponent < -8:
        raise ValueError("invalid_number")
    return format(result.normalize(), "f") if result else "0"


def read_rows(content, source):
    if not content or len(content.encode()) > 4_000_000 or "\0" in content:
        raise ValueError("invalid_csv_size")
    columns, rows = csv_rows(content)
    cleaner = source["format"] == "cleaning_engine"
    if not (CLEANER_COLUMNS if cleaner else COLUMNS) <= set(columns):
        raise ValueError("missing_required_columns")
    for count, raw in enumerate(rows, 1):
        if count > 10000:
            raise ValueError("row_limit_exceeded")
        line = rows.line_num
        if None in raw or None in raw.values():
            raise ValueError(f"invalid_columns_at_line_{line}")
        row = {key: value.strip() for key, value in raw.items()}
        if cleaner:
            row.update(importer=row["company_name"], exporter=row["supplier"], product=row["product_raw"],
                       origin=scorer().kb.normalize_country(row["origin_country"]) or "",
                       destination=scorer().kb.normalize_country(row["destination_country"]) or "",
                       direction=source["direction"], hs_code=source["hs_code"], hs_version=source["hs_version"],
                       record_id=row["trade_id"])
        try:
            yield line, normalize_trade(row)
        except (ValueError, InvalidOperation):
            raise ValueError(f"invalid_trade_at_line_{line}") from None


def normalize_trade(row):
    fields = {key: row[key] for key in ("hs_code", "hs_version", "product", "origin", "destination", "direction")}
    for key in ("origin", "destination"):
        fields[key] = fields[key].upper()
        if not re.fullmatch("[A-Z]{2}", fields[key]):
            raise ValueError("invalid_country")
    fields["hs_version"] = fields["hs_version"].upper()
    if (not re.fullmatch(HS, fields["hs_code"]) or not re.fullmatch("[A-Z0-9._-]{1,24}", fields["hs_version"])
            or fields["direction"] not in {"import", "export"} or not 1 <= len(fields["product"]) <= 500):
        raise ValueError("invalid_trade")
    fields["trade_date"] = date.fromisoformat(row["trade_date"])
    for key in ("importer", "exporter", "record_id"):
        if not 1 <= len(row[key]) <= 200:
            raise ValueError("invalid_party_or_record")
    quantity, amount = number(row.get("quantity")), number(row.get("amount"))
    unit = row.get("quantity_unit", "").upper()
    currency = row.get("currency", "").upper()
    if len(unit) > 24 or (currency and not re.fullmatch("[A-Z]{3}", currency)):
        raise ValueError("invalid_unit")
    fields["details"] = {
        "importer": row["importer"], "exporter": row["exporter"],
        "importer_key": party_key(fields["destination"], row["importer"]),
        "exporter_key": party_key(fields["origin"], row["exporter"]),
        "quantity": quantity, "amount": amount, "quantity_unit": unit or None, "currency": currency or None,
    }
    return row["record_id"], row.get("source_record_id") or row["record_id"], fields


def trade_matches(row, filters):
    return (
        (not filters.get("hs_code") or row.hs_code.startswith(filters["hs_code"]))
        and (not filters.get("hs_version") or row.hs_version == filters["hs_version"])
        and (not filters.get("keyword") or filters["keyword"].lower() in row.product.lower())
        and (not filters.get("country") or filters["country"] in {row.origin, row.destination})
        and (not filters.get("direction") or row.direction == filters["direction"])
        and (not filters.get("start") or row.trade_date.isoformat() >= filters["start"])
        and (not filters.get("end") or row.trade_date.isoformat() <= filters["end"])
        and (not filters.get("party") or filters["party"] in
             (row.details["importer_key"], row.details["exporter_key"]))
    )


def process_batch(db, job):
    from .catalog_quality import DatasetPermission
    if job.source.get("permission") and not DatasetPermission.model_validate(job.source["permission"]).current():
        raise ValueError("dataset_permission_expired")
    org = job.organization_id
    lock_company_writes(db, org)
    scope = job.source["type"]
    subscriptions = db.scalars(select(TradeSubscription).where(
        TradeSubscription.organization_id == org, TradeSubscription.scope == scope)).all()
    added = duplicates = 0
    rows = read_rows(job.payload, job.source)
    while chunk := list(islice(rows, 500)):
        indexed = []
        for line, (record_id, locator, fields) in chunk:
            fingerprint = digest([job.source["namespace"], record_id, fields["direction"], fields["hs_code"],
                                  fields["hs_version"], fields["trade_date"].isoformat(),
                                  fields["origin"], fields["destination"],
                                  fields["details"]["importer_key"], fields["details"]["exporter_key"]])
            indexed.append((fingerprint, line, locator, fields))
        existing = dict(db.execute(select(TradeRecord.fingerprint, TradeRecord.id).where(
            TradeRecord.organization_id == org, TradeRecord.scope == scope,
            TradeRecord.fingerprint.in_({row[0] for row in indexed}))).all())
        records, evidence, alerts = [], [], []
        for fingerprint, line, locator, fields in indexed:
            trade_id = existing.get(fingerprint)
            if trade_id is None:
                trade_id = existing[fingerprint] = uuid4()
                records.append(dict(id=trade_id, organization_id=org, scope=scope, fingerprint=fingerprint, **fields))
                trade = TradeRecord(**records[-1])
                alerts.extend(dict(organization_id=org, subscription_id=sub.id, trade_id=trade_id)
                              for sub in subscriptions if trade_matches(trade, sub.filters))
            evidence.append(dict(organization_id=org, batch_id=job.id, trade_id=trade_id,
                                 line=line, locator=locator[:250]))
        if records:
            db.execute(insert(TradeRecord), records)
        db.execute(insert(TradeEvidence), evidence)
        if alerts:
            db.execute(insert(TradeAlert), alerts)
        added += len(records)
        duplicates += len(evidence) - len(records)
    if not (added or duplicates):
        raise ValueError("empty_import")
    return {"added": added, "duplicates": duplicates}


def run_trade_import(engine):
    with Session(engine) as db, db.begin():
        job = db.scalar(select(TradeBatch).where(TradeBatch.status == "queued")
                        .order_by(TradeBatch.created_at).limit(1).with_for_update(skip_locked=True))
        if job is None:
            return False
        try:
            with db.begin_nested():
                summary = process_batch(db, job)
        except (ValueError, csv.Error) as exc:
            job.status = "failed"
            job.summary = {**job.summary, "error": str(exc) if isinstance(exc, ValueError) else "malformed_csv"}
        else:
            job.status, job.summary = "completed", {**job.summary, **summary}
        job.payload = None
    return True
