from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from test_search_jobs import clients, login  # noqa: F401
from test_workbench import authorized_candidate, confirm

API = "/api/v1"
CONTACTS = API + "/contacts"
TEMPLATES = API + "/email-templates"
DRAFTS = API + "/outreach-drafts"
TASKS = API + "/follow-up-tasks"


def company(client):
    return client.post(API + "/companies", json={"name": "QA Sales Enterprise"}).json()["id"]


def contact_fields(**fields):
    return {"full_name": "QA Buyer", "job_title": "Sourcing Specialist", "business_email": "QA@example.com",
            "source_type": "authorized_business", "source_reference": "QA business card",
            "collection_purpose": "Product inquiry", "lawful_basis_reference": "QA approval record", **fields}


def contact(client, company_id, **fields):
    result = client.post(CONTACTS, json={"company_id": company_id, **contact_fields(**fields)})
    assert result.status_code == 201, result.text
    return result.json()


def template(client, **fields):
    data = {"name": "Introduction", "category": "first_contact", "subject_template": "Introduction to {{product_name}}",
            "body_template": "Hello {{contact_name}},\nCould we discuss {{product_name}} for {{company_name}}?", **fields}
    result = client.post(TEMPLATES, json=data)
    assert result.status_code == 201, result.text
    return result.json()


def draft_input(company_id, template_id, contact_id=None, **values):
    return {"company_id": company_id, "contact_id": contact_id, "template_id": template_id,
            "product_name": "Industrial valves", "sender_company": "QA Sender", "sender_name": "QA Agent", **values}


def test_contact_validation_isolation_and_concurrent_edits(clients, app_with_accounts):
    alpha, beta = clients["alpha"], clients["beta"]
    company_id = company(alpha)
    with TestClient(app_with_accounts, base_url="https://testserver") as plain:
        assert plain.get(CONTACTS).status_code == 401
        login(plain, "alpha")
        assert plain.post(CONTACTS, json={"company_id": company_id, **contact_fields()}).status_code == 403
    for update in ({"business_email": "invalid"}, {"source_reference": ""}, {"company_id": str(uuid4())}):
        result = alpha.post(CONTACTS, json={"company_id": company_id, **contact_fields(), **update})
        assert result.status_code == (404 if "company_id" in update else 422)
    row = contact(alpha, company_id)
    assert row["business_email"] == "QA@example.com"
    path = CONTACTS + "/" + row["id"]
    assert beta.get(path).status_code == 404
    assert beta.post(CONTACTS, json={"company_id": company_id, **contact_fields()}).status_code == 404
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(lambda name: alpha.patch(path, json=contact_fields(
            full_name=name, version=row["version"])).status_code, ("First", "Second")))
    assert sorted(codes) == [200, 409]
    assert alpha.get(CONTACTS, params={"company_id": company_id, "job_title": "Sourcing"}).json()["total"] == 1


def test_permission_verification_and_suppression_survive_archive(clients):
    alpha = clients["alpha"]
    company_id = company(alpha)
    row = contact(alpha, company_id)
    path = CONTACTS + "/" + row["id"]
    get = lambda: alpha.get(path).json()
    assert get()["email_eligibility"] == "permission_unknown"
    allowed = {"channel": "email", "status": "allowed", "basis": "QA reference", "reason": "QA authorization"}
    assert alpha.post(path + "/preference", json={**allowed, "version": 1}).status_code == 200
    assert get()["email_eligibility"] == "unverified"
    assert alpha.post(path + "/verification", json={"version": 2, "status": "verified"}).status_code == 422
    verified = alpha.post(path + "/verification", json={
        "version": 2, "status": "verified", "reference": "Manual QA confirmation",
    })
    assert verified.status_code == 200
    assert get()["email_eligibility"] == "allowed"
    assert alpha.post(path + "/preference", json={**allowed, "version": 3, "status": "opted_out"}).status_code == 200
    assert get()["email_eligibility"] == "suppressed"
    assert alpha.post(path + "/preference", json={**allowed, "version": 4, "status": "unknown"}).status_code == 409
    assert alpha.post(path + "/archive", json={"version": 4}).status_code == 200
    assert alpha.post(path + "/anonymize", json={"version": 5}).json()["business_email"] is None
    replacement = contact(alpha, company_id)
    new_path = CONTACTS + "/" + replacement["id"]
    assert alpha.get(new_path).json()["email_eligibility"] == "suppressed"
    assert alpha.post(new_path + "/preference", json={**allowed, "version": 1}).status_code == 409


@pytest.mark.parametrize("expression", ["{{unknown}}", "{{company_name.__class__}}", "{% if true %}", "{{ product_name | safe }}"])
def test_invalid_templates(clients, expression):
    result = clients["alpha"].post(TEMPLATES, json={
        "name": "QA invalid", "category": "custom", "subject_template": "QA", "body_template": expression,
    })
    assert result.status_code == 422


def test_templates_drafts_and_reapproval(clients, setup_database):
    alpha, beta = clients["alpha"], clients["beta"]
    company_id = company(alpha)
    t = template(alpha)
    template_path = TEMPLATES + "/" + t["id"]
    assert beta.get(template_path).status_code == 404
    assert alpha.post(template_path + "/copy", json={"version": 1}).status_code == 200
    change = {key: t[key] for key in ("name", "category", "subject_template", "body_template")}
    assert alpha.patch(template_path, json={**change, "version": 1, "name": "QA v2"}).json()["version"] == 2
    assert alpha.get(template_path).json()["history"]["total"] == 2
    body = draft_input(company_id, t["id"])
    preview = alpha.post(DRAFTS + "/generate?preview=true", json=body).json()
    assert preview["body_text"].startswith("Hello there")
    assert "Industrial valves" in preview["subject"]
    assert "ISO" not in preview["body_text"]
    assert preview["generation_method"] == "rule_based"
    assert set(preview["missing_information"]) >= {"company_evidence", "product_description"}
    assert alpha.get(DRAFTS).json()["total"] == 0
    assert alpha.post(DRAFTS + "/generate", json={**body, "selected_evidence_ids": [str(uuid4())]}).status_code == 422
    draft = alpha.post(DRAFTS + "/generate", json=body).json()
    path = DRAFTS + "/" + draft["id"]
    assert beta.get(path).status_code == 404
    assert alpha.post(path + "/submit-review", json={"version": 1}).json()["status"] == "needs_review"
    with Session(setup_database) as db, db.begin():
        user = db.scalar(select(User).where(User.email == "alpha@example.com"))
        user.role = "member"
    assert alpha.post(path + "/approve", json={"version": 2}).status_code == 403
    with Session(setup_database) as db, db.begin():
        user = db.scalar(select(User).where(User.email == "alpha@example.com"))
        user.role = "admin"
    approved = alpha.post(path + "/approve", json={"version": 2}).json()
    assert approved["approved_at"]
    edited = alpha.patch(path, json={"version": 3, "subject": "Revised", "body_text": "<script>literal</script>"}).json()
    assert edited["status"] == "needs_review" and edited["approved_at"] is None
    assert edited["body_text"] == "<script>literal</script>"
    assert alpha.get(path).json()["history"]["total"] == 4


def test_authorized_and_expired_evidence(clients, setup_database):
    from app.search_models import CompanyEvidence, FetchSnapshot, SearchCandidate
    from app.search_state import database_now

    alpha = clients["alpha"]
    path = authorized_candidate(alpha, setup_database)
    preview = alpha.get(path + "/import-preview").json()
    crm = alpha.post(path + "/import", json=confirm(preview)).json()["company_id"]
    candidate_id = UUID(path.rsplit("/", 1)[1])
    with Session(setup_database) as db, db.begin():
        candidate = db.get(SearchCandidate, candidate_id)
        now = database_now(db)
        page = FetchSnapshot(
            organization_id=candidate.organization_id, candidate_id=candidate_id, source_url=candidate.website_url,
            source_type="authorized_html", permission_basis="outreach_draft_authorized", fetched_at=now,
            retain_until=now + timedelta(days=1), content_sha256="c" * 64, extractor_version="test",
            ingest_key="d" * 64, page_details={"status": "success"},
        )
        db.add(page)
        db.flush()
        evidence = CompanyEvidence(
            organization_id=candidate.organization_id, candidate_id=candidate_id, snapshot_id=page.id,
            field_name="product_category_observed", source_locator="visible_product_block_exact",
            excerpt="Industrial components", verification_status="observed",
        )
        db.add(evidence)
        db.flush()
        evidence_id, page_id = evidence.id, page.id
    t = template(alpha)
    body = draft_input(crm, t["id"], selected_evidence_ids=[str(evidence_id)])
    draft = alpha.post(DRAFTS + "/generate", json=body).json()
    assert "Industrial components" in draft["body_text"]
    with Session(setup_database) as db, db.begin():
        db.get(FetchSnapshot, page_id).retain_until = database_now(db) - timedelta(seconds=1)
    assert alpha.post(DRAFTS + "/generate", json=body).status_code == 422
    detail = DRAFTS + "/" + draft["id"]
    assert alpha.get(detail).json()["evidence_current"] is False
    assert alpha.post(detail + "/submit-review", json={"version": 1}).status_code == 200
    assert alpha.post(detail + "/approve", json={"version": 2}).status_code == 409


def test_followup_and_manual_activity(clients):
    alpha, beta = clients["alpha"], clients["beta"]
    company_id = company(alpha)
    row = contact(alpha, company_id)
    owner = alpha.get(API + "/sales-assignees").json()["items"][0]["id"]
    other = beta.get(API + "/sales-assignees").json()["items"][0]["id"]
    values = {"title": "Prepare pricing", "contact_id": row["id"],
              "due_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(), "assigned_to": owner}
    assert alpha.post(TASKS, json={**values, "company_id": company_id, "assigned_to": other}).status_code == 404
    task = alpha.post(TASKS, json={**values, "company_id": company_id}).json()
    path = TASKS + "/" + task["id"]
    assert beta.get(path).status_code == 404
    assert alpha.get(TASKS, params={"overdue": True, "assigned_to": owner}).json()["total"] == 1
    assert alpha.patch(path, json={**values, "status": "in_progress", "version": 1}).json()["status"] == "in_progress"
    assert alpha.post(path + "/complete", json={"version": 2}).json()["status"] == "completed"
    assert alpha.get(TASKS, params={"overdue": True}).json()["total"] == 0
    second = alpha.post(TASKS, json={"company_id": company_id, "title": "Other QA action"}).json()
    assert alpha.post(TASKS + "/" + second["id"] + "/cancel", json={"version": 1}).json()["status"] == "cancelled"
    endpoint = API + "/companies/" + company_id + "/activities"
    note = alpha.post(endpoint, json={"activity_type": "external_contact", "description": "Manual record only"}).json()
    assert note["source_type"] == "manual"
    assert beta.get(endpoint).status_code == 404
    history = alpha.get(endpoint).json()["items"]
    assert {item["activity_type"] for item in history} >= {"task_completed", "task_cancelled", "external_contact"}
