import csv
from hashlib import sha256
from io import StringIO
import re
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from .catalog_models import CatalogCompany, CatalogImport, CatalogSourceRow
from .schemas import CompanyInput
from .catalog_quality import identity_quality
from .catalog_quality import DatasetPermission


def csv_rows(content):
    reader = csv.DictReader(StringIO(content.removeprefix("\ufeff"), newline=""), strict=True)
    columns = reader.fieldnames or []
    if not 1 <= len(columns) <= 100 or len(set(columns)) != len(columns) or any(not field for field in columns):
        raise ValueError("invalid_header")
    return columns, reader


def normalize_row(row, mapping):
    if None in row or any(value is None for value in row.values()):
        raise ValueError("column_count_mismatch")
    values = CompanyInput.model_validate({field: row[column] for field, column in mapping.items()}).model_dump()
    details = {key: row.get(key, "").strip() for key in (
        "identity_status", "registration_id", "address", "is_branch", "source_record_id", "quality_score")}
    if any(len(value) > 1000 for value in details.values()):
        raise ValueError("invalid_quality_metadata")
    if details["identity_status"] not in {"", "confirmed", "candidate", "lead"}:
        raise ValueError("invalid_identity_status")
    values.update(identity_status=identity_quality(values["name"], values["domain"], values["country"], details),
                  quality_details=details)
    return values


RELATED_FIELDS = {
    "leads": ("lead_id", "name", "source_record_id", "identity_status"),
    "contacts": ("contact_id", "name", "title", "email", "phone", "source_record_id"),
    "products": ("product_id", "product_name", "evidence_count"),
}


def source_row(raw, kind):
    if None in raw or any(value is None for value in raw.values()):
        raise ValueError("column_count_mismatch")
    company_id = raw.get("company_id", "").strip()
    fields = RELATED_FIELDS.get(kind, ())
    external_id = raw.get(fields[0], "").strip() if fields else company_id
    details = {key: raw[key].strip() for key in fields[1:]}
    if (not company_id and kind not in {"contacts", "leads"}) or len(company_id) > 200 or not 1 <= len(external_id) <= 200 or any(
        len(value) > 500 for value in details.values()
    ):
        raise ValueError("invalid_cleaning_engine_source_row")
    if kind == "products" and not details["product_name"]:
        raise ValueError("missing_product_name")
    if kind == "contacts" and not any(details[key] for key in ("name", "email", "phone")):
        raise ValueError("missing_contact_details")
    return {"external_company_id": company_id, "external_id": external_id, "details": details}


def run_catalog_import(engine):
    with Session(engine) as db, db.begin():
        job = db.scalar(select(CatalogImport).where(CatalogImport.status == "queued")
                        .order_by(CatalogImport.created_at).limit(1).with_for_update(skip_locked=True))
        if job is None:
            return False
        accepted = failed = 0
        kind = job.source.get("kind", "companies")
        namespace = job.source.get("namespace")
        try:
            with db.begin_nested():
                if job.source.get("permission") and not DatasetPermission.model_validate(job.source["permission"]).current():
                    raise ValueError("dataset_permission_expired")
                _, reader = csv_rows(job.payload)
                pending = []
                references = []
                for line, row in enumerate(reader, 2):
                    if line > 50001:
                        raise ValueError("row_limit_exceeded")
                    record = dict(organization_id=job.organization_id, import_id=job.id, line=line)
                    try:
                        if kind == "companies":
                            record.update(normalize_row(row, job.source["mapping"]))
                        if namespace:
                            reference = source_row(row, kind)
                    except (ValidationError, ValueError):
                        record["error"] = "invalid_company_fields"
                        failed += 1
                        if kind != "companies":
                            references.append(dict(organization_id=job.organization_id, import_id=job.id,
                                                   line=line, kind=kind, namespace=namespace, scope=job.source["type"],
                                                   catalog_id=None, external_company_id="", external_id="",
                                                   details={"validation_error": "invalid_cleaning_engine_source_row"}))
                    else:
                        accepted += 1
                        if namespace:
                            catalog_id = uuid4() if kind == "companies" else None
                            if catalog_id:
                                record["id"] = catalog_id
                            references.append(dict(organization_id=job.organization_id, import_id=job.id, line=line,
                                                   kind=kind, namespace=namespace, scope=job.source["type"],
                                                   catalog_id=catalog_id, **reference))
                    if kind == "companies":
                        pending.append(record)
                    if line % 1000 == 0:
                        if pending:
                            db.execute(insert(CatalogCompany), pending)
                        if references:
                            db.execute(insert(CatalogSourceRow), references)
                        pending.clear()
                        references.clear()
                if pending:
                    db.execute(insert(CatalogCompany), pending)
                if references:
                    db.execute(insert(CatalogSourceRow), references)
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
