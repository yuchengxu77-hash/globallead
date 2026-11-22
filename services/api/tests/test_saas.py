from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.platform_access import set_platform_access
from app.saas import month_bounds
from app.saas_models import Invitation
from test_lead_analysis import complete_analysis
from test_mock_mail import QUEUE, create, prepared  # noqa: F401
from test_sales_workflow import company, contact_fields
from test_search_jobs import PATH, clients, payload  # noqa: F401

API = "/api/v1"


def plan(client, code):
    return next(row for row in client.get(API + "/plans").json() if row["code"] == code)


def request(client, code="free", action="activate", version=0):
    return {"operation_id": str(uuid4()), "plan_id": plan(client, code)["id"],
            "action": action, "version": version, "reason": "Isolated QA"}


def test_subscription_idempotency_and_plan_quota(clients):
    alpha, beta = clients["alpha"], clients["beta"]
    endpoint = API + "/subscriptions/mock"
    assert alpha.get(API + "/subscriptions/current").json()["access"] == "legacy"
    data = request(alpha)
    assert alpha.post(endpoint, json=data).json()["version"] == 1
    assert alpha.post(endpoint, json=data).json()["version"] == 1
    assert alpha.post(endpoint, json={**data, "reason": "Changed"}).status_code == 409
    assert alpha.post(PATH, json=payload()).status_code == 202
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: alpha.post(PATH, json=payload()).status_code, range(2)))
    assert sorted(results) == [202, 429]
    assert alpha.get(API + "/usage/current").json()["metrics"]["search_jobs"]["used"] == 2
    assert alpha.post(endpoint, json=request(alpha, "pro", "change_plan", 1)).status_code == 200
    assert alpha.post(PATH, json=payload()).status_code == 202
    assert beta.get(API + "/usage/current").json()["metrics"]["search_jobs"]["used"] == 0
    history = alpha.get(API + "/subscriptions/current/history").json()
    assert history["total"] == 2
    assert history["items"][0]["details"]["billing"]["actual_amount_cents"] == 0
    changes = [request(alpha, code, "change_plan", 2) for code in ("business", "enterprise")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda change: alpha.post(endpoint, json=change).status_code, changes))
    assert sorted(statuses) == [200, 409]


def test_invitations_reserve_seats_and_are_single_use(clients):
    alpha, beta = clients["alpha"], clients["beta"]
    assert alpha.post(API + "/subscriptions/mock", json=request(alpha)).status_code == 200
    own_id = alpha.get(API + "/auth/me").json()["id"]
    assert alpha.patch(API + "/organizations/current/members/" + own_id,
                       json={"active": False, "role": "member"}).status_code == 409
    endpoint = API + "/organization-invitations"
    result = alpha.post(endpoint, json={"email": "invite-qa@example.com"})
    assert result.status_code == 201, result.text
    row = result.json()
    assert "token" not in alpha.get(endpoint).json()["items"][0]
    assert alpha.post(endpoint, json={"email": "another@example.com"}).status_code == 429
    assert beta.post(endpoint + "/" + row["id"] + "/revoke").status_code == 404
    accept = {"token": row["token"], "email": row["email"], "password": "isolated-qa-password"}
    assert beta.post(endpoint + "/accept", json={**accept, "email": "wrong@example.com"}).status_code == 404
    member = beta.post(endpoint + "/accept", json=accept)
    assert member.status_code == 200, member.text
    assert beta.post(endpoint + "/accept", json=accept).status_code == 404
    assert alpha.get(API + "/usage/current").json()["metrics"]["seats"]["used"] == 2
    assert alpha.patch(API + "/organizations/current/members/" + member.json()["id"],
                       json={"active": False, "role": "member"}).status_code == 200
    assert alpha.post(endpoint, json={"email": "another@example.com"}).status_code == 201


def test_platform_boundary_and_suspension(clients, setup_database):
    alpha, beta = clients["alpha"], clients["beta"]
    overview = API + "/platform-admin/overview"
    assert alpha.get(overview).status_code == 403
    operator = UUID(alpha.get(API + "/auth/me").json()["id"])
    with Session(setup_database) as db, db.begin():
        set_platform_access(db, operator, operator, True, "QA deployment")
    assert alpha.get(overview).json()["organization_count"] == 2
    org = beta.get(API + "/organizations/current").json()["organization"]["id"]
    assert beta.post(API + "/subscriptions/mock", json=request(beta)).status_code == 200
    path = API + "/platform-admin/organizations/" + org + "/subscription"
    assert alpha.post(path, json=request(alpha, action="suspend", version=1)).status_code == 200
    assert beta.post(PATH, json=payload()).status_code == 403
    assert beta.post(API + "/subscriptions/mock", json=request(beta, "enterprise", "activate", 2)).status_code == 403
    assert beta.get(API + "/companies").status_code == 200
    assert alpha.post(path, json=request(alpha, action="resume", version=2)).status_code == 200
    assert beta.post(PATH, json=payload()).status_code == 202
    with Session(setup_database) as db, db.begin():
        set_platform_access(db, operator, operator, False, "QA removal")
    assert alpha.get(overview).status_code == 403


def test_plan_versions_and_operator_adjustments(clients, setup_database):
    alpha, beta = clients["alpha"], clients["beta"]
    endpoint = API + "/subscriptions/mock"
    old = plan(beta, "free")
    assert beta.post(endpoint, json=request(beta)).status_code == 200
    operator = UUID(alpha.get(API + "/auth/me").json()["id"])
    with Session(setup_database) as db, db.begin():
        set_platform_access(db, operator, operator, True, "QA deployment")
    limits = {**old["terms"]["limits"], "companies": 1, "contacts": 0}
    published = alpha.post(API + "/platform-admin/plans", json={
        "code": "free", "name": "QA revised Free", "display_price_cents": 0,
        "features": old["terms"]["features"], "limits": limits,
    })
    assert published.status_code == 200, published.text
    assert published.json()["version"] == 2
    assert beta.get(API + "/usage/current").json()["metrics"]["companies"]["limit"] == 10
    assert beta.post(endpoint, json=request(beta, "free", "change_plan", 1)).status_code == 200
    company_id = company(beta)
    assert beta.post(API + "/companies", json={"name": "Second"}).status_code == 429
    assert beta.post(API + "/contacts", json={"company_id": company_id, **contact_fields()}).status_code == 429
    org = beta.get(API + "/organizations/current").json()["organization"]["id"]
    adjust = {"operation_id": str(uuid4()), "metric": "companies", "delta": 1, "reason": "QA"}
    path = API + "/platform-admin/organizations/" + org + "/quota-adjustments"
    response = alpha.post(path, json=adjust)
    assert response.status_code == 200, response.text
    assert response.json()["new_limit"] == 2
    assert alpha.post(path, json=adjust).json()["new_limit"] == 2
    assert beta.post(API + "/companies", json={"name": "Second"}).status_code == 201


def test_cancelled_mail_plan_releases_reservation(prepared):
    alpha, _, _, payload = prepared
    assert alpha.post(API + "/subscriptions/mock", json=request(alpha)).status_code == 200
    row = create(alpha, payload)
    metric = lambda: alpha.get(API + "/usage/current").json()["metrics"]["mock_mail_plans"]
    assert metric()["reserved"] == 1
    assert alpha.post(QUEUE + "/" + row["id"] + "/cancel").status_code == 200
    assert metric()["reserved"] == 0 and metric()["used"] == 0


def test_invitation_revocation_and_expiry(clients, setup_database):
    alpha = clients["alpha"]
    endpoint = API + "/organization-invitations"
    for suffix in ("revoked", "expired"):
        row = alpha.post(endpoint, json={"email": f"{suffix}@example.com"}).json()
        if suffix == "revoked":
            assert alpha.post(endpoint + "/" + row["id"] + "/revoke").status_code == 200
        else:
            with Session(setup_database) as db, db.begin():
                invite = db.get(Invitation, UUID(row["id"]))
                invite.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        assert alpha.post(endpoint + "/accept", json={"email": row["email"], "token": row["token"],
                          "password": "isolated-password"}).status_code == 404


def test_usage_reuses_query_and_analysis_receipts(clients, setup_database):
    alpha = clients["alpha"]
    assert alpha.post(API + "/subscriptions/mock", json=request(alpha)).status_code == 200
    complete_analysis(clients, setup_database)
    metrics = alpha.get(API + "/usage/current").json()["metrics"]
    assert metrics["search_queries"]["used"] == 4
    assert metrics["ai_analyses"]["used"] == 1
    assert metrics["ai_analyses"]["reserved"] == 0


def test_period_boundary():
    start, end = month_bounds(datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc))
    assert start.isoformat().startswith("2026-12-01")
    assert end.isoformat().startswith("2027-01-01")
