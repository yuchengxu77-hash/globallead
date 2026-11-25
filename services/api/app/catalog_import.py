import csv
from hashlib import sha256
from io import StringIO
import re

from pydantic import ValidationError
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from .catalog_models import CatalogCompany, CatalogImport
from .schemas import CompanyInput


def csv_rows(content):
    reader = csv.DictReader(StringIO(content.removeprefix("\ufeff"), newline=""), strict=True)
    columns = reader.fieldnames or []
    if not 1 <= len(columns) <= 100 or len(set(columns)) != len(columns) or any(not field for field in columns):
        raise ValueError("invalid_header")
    return columns, reader


def normalize_row(row, mapping):
    if None in row or any(row.get(column) is None for column in mapping.values()):
        raise ValueError("column_count_mismatch")
    return CompanyInput.model_validate({field: row[column] for field, column in mapping.items()}).model_dump()


def run_catalog_import(engine):
    with Session(engine) as db, db.begin():
        job = db.scalar(select(CatalogImport).where(CatalogImport.status == "queued")
                        .order_by(CatalogImport.created_at).limit(1).with_for_update(skip_locked=True))
        if job is None:
            return False
        accepted = failed = 0
        try:
            with db.begin_nested():
                _, reader = csv_rows(job.payload)
                pending = []
                for line, row in enumerate(reader, 2):
                    if line > 50001:
                        raise ValueError("row_limit_exceeded")
                    record = dict(organization_id=job.organization_id, import_id=job.id, line=line)
                    try:
                        record.update(normalize_row(row, job.source["mapping"]))
                    except (ValidationError, ValueError):
                        record["error"] = "invalid_company_fields"
                        failed += 1
                    else:
                        accepted += 1
                    pending.append(record)
                    if len(pending) == 1000:
                        db.execute(insert(CatalogCompany), pending)
                        pending.clear()
                if pending:
                    db.execute(insert(CatalogCompany), pending)
            job.status = "review"
            job.summary = {"valid": accepted, "failed": failed}
        except (csv.Error, ValueError) as error:
            job.status = "failed"
            job.summary = {"error": "malformed_csv" if isinstance(error, csv.Error) else str(error)}
        job.payload = None
        return True


def local_score(row, product):
    tokens = set(re.findall(r"[^\W_]+", product.casefold()))
    fields = set(re.findall(r"[^\W_]+", f"{row.name} {row.industry} {row.notes}".casefold()))
    matched = sorted(tokens & fields)
    return {"id": row.id, "name": row.name, "domain": row.domain,
            "score": round(100 * len(matched) / max(1, len(tokens))), "matched_terms": matched}


def source_digest(content):
    return sha256(content.encode("utf-8")).hexdigest()
