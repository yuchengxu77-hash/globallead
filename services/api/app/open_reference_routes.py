"""Open-data discovery using the same organization-scoped job and evidence records."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
from urllib.error import URLError
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException

from .auth import CurrentUser, Db
from .candidate_routes import _find, _scope
from .deepseek import DeepSeekError
from .open_reference import GleifProvider, WikidataProvider
from .sales_common import admin
from .saas import enforce
from .search_jobs import get_job
from .search_models import CompanyEvidence, FetchSnapshot, SearchCandidate, SearchJob
from .search_state import database_now
from .security import require_write_header

router = APIRouter(tags=["Open business data"])
ERRORS = (URLError, TimeoutError, ValueError, DeepSeekError, KeyError, TypeError)


@router.post("/open-reference/german-auto-parts", dependencies=[Depends(require_write_header)])
def discover(user: CurrentUser, db: Db):
    admin(user)
    enforce(db, user.organization_id, "search")
    try:
        companies = WikidataProvider().discover()
    except ERRORS:
        raise HTTPException(503, "Wikidata 暂时不可用") from None
    now = database_now(db)
    job = SearchJob(organization_id=user.organization_id, created_by=user.id, request_id=uuid4(),
                    product_keyword="Automotive Parts", target_countries=["DE"], target_customer_types=[],
                    status="completed" if companies else "partial", current_stage="result_processing",
                    progress=100, budget_limit=0, external_call_count=1, started_at=now, completed_at=now)
    db.add(job)
    db.flush()
    for company in companies:
        row = SearchCandidate(organization_id=user.organization_id, job_id=job.id,
                              website_url=company["website"], normalized_host=company["domain"],
                              company_name=company["name"], candidate_type="official_candidate",
                              source_type="wikidata", evaluated_at=now,
                              identity_assessment={"source_url": company["source"],
                                                   "explanation": ("Wikidata CC0 快照" if company["retrieved_at"] else "Wikidata CC0 即时查询")
                                                   + " · 德国汽车零部件候选，待人工核验"})
        db.add(row)
        db.flush()
        fields = {"company_name_observed": company["name"], "location_statement_observed": "Germany",
                  "business_activity_observed": "Automotive supplier (Wikidata Q3477381)"}
        if company["description"]:
            fields["business_description_observed"] = company["description"]
        digest = sha256(json.dumps(company, sort_keys=True).encode()).hexdigest()
        retrieved = datetime.fromisoformat(company["retrieved_at"]) if company["retrieved_at"] else now
        snapshot = FetchSnapshot(organization_id=user.organization_id, candidate_id=row.id,
                                 source_url=company["source"], source_type="wikidata_cc0",
                                 permission_basis="wikidata_cc0_structured_data", fetched_at=retrieved,
                                 retain_until=now + timedelta(days=365), content_sha256=digest,
                                 extractor_version="wikidata-query-v1", ingest_key=digest,
                                 page_details={"status": "partial", "page_type": "structured_reference", "language": "de",
                                               "retrieval": "snapshot" if company["retrieved_at"] else "live"})
        db.add(snapshot)
        db.flush()
        db.add_all(CompanyEvidence(organization_id=user.organization_id, candidate_id=row.id,
                                   snapshot_id=snapshot.id, field_name=field, excerpt=value,
                                   source_locator="structured_reference_exact", verification_status="observed")
                   for field, value in fields.items())
    db.commit()
    return {"id": job.id, "count": len(companies), "description_count": sum(bool(row["description"]) for row in companies),
            "retrieval": "snapshot" if any(row["retrieved_at"] for row in companies) else "live"}


@router.post("/search-jobs/{job_id}/candidates/{candidate_id}/gleif", dependencies=[Depends(require_write_header)])
def verify(job_id: UUID, candidate_id: UUID, user: CurrentUser, db: Db):
    admin(user)
    get_job(job_id, user, db)
    row = _find(_scope(db, user, job_id), candidate_id)
    if row.source_type != "wikidata":
        raise HTTPException(409, "仅支持 Wikidata 开放数据候选")
    try:
        match = GleifProvider().verify(row.company_name)
    except ERRORS:
        raise HTTPException(503, "GLEIF 暂时不可用") from None
    if match:
        row.identity_assessment = {**(row.identity_assessment or {}), "gleif": match}
        db.commit()
    return {"match": match}
