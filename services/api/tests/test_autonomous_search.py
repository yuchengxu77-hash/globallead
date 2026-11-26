from app.autonomous_search import discover_query, product_match_sources, search_plan


def test_multilingual_queries_are_unique_and_include_buyer_market():
    queries = search_plan("Zylinderblock", ["Germany", "Germany"], ["Tier 1"])
    assert len(queries) >= 6
    assert len({row["key"] for row in queries}) == len(queries)
    assert all("Tier 1 Germany" in row["query"] for row in queries if row["round"] == 1)
    assert any("Hersteller" in row["query"] and "site:.de" in row["query"] for row in queries if row["round"] == 2)


def test_search_sources_are_retained_without_inventing_company_or_cost():
    result = discover_query("brake manufacturer Germany", transport=lambda *_: {
        "candidates": [
            {"domain": "parts.example.org", "sources": [
                {"url": "https://parts.example.org/", "title": "Parts supplier", "snippet": "Brake parts"}]},
            {"domain": "parts.example.org", "sources": [
                {"url": "https://parts.example.org/", "title": "Parts supplier", "snippet": "Brake parts"}]},
        ],
        "supplier_reported_results": 2,
    })
    assert len(result["candidates"]) == 1
    assert len(result["candidates"][0]["sources"]) == 1
    assert result["candidates"][0]["company_name"] is None
    assert result["search_cost_cny"] is None
    assert result["cost_status"] == "supplier_cost_not_reported"


def test_pilot_products_have_multilingual_plans():
    for product, german in (
        ("汽车座椅骨架", "Autositzgestelle"), ("汽车冲压件", "Automobil-Stanzteile"),
        ("汽车焊接总成", "Schweißbaugruppen Automobilindustrie"), ("Ring Blower", "Seitenkanalverdichter"),
    ):
        plan = search_plan(product, ["Germany"], ["importer"])
        assert len(plan) >= 6
        assert not any(row.get("kind") == "translation" for row in plan)
        assert any(german in row["query"] for row in plan)
        sources = [{"url": "relevant", "title": german, "snippet": ""},
                   {"url": "irrelevant", "title": "Restaurant", "snippet": ""}]
        assert product_match_sources(product, sources) == ["relevant"]
    assert all("Automobilzulieferer" not in row["query"]
               for row in search_plan("Ring Blower", ["Germany"], ["importer"]))


def test_worker_does_not_double_claim_on_resume(app_with_accounts, setup_database, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from uuid import uuid4

    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.acquisition_runner import run_next
    from app.autonomous_models import AcquisitionTask
    from app.autonomous_routes import control_task
    from app.models import User
    from app.search_models import CompanyEvidence, SearchCandidate

    monkeypatch.delenv("DEEPSEEK_CONFIG_OWNER", raising=False)
    with Session(setup_database) as db, db.begin():
        user = db.scalar(select(User).where(User.email == "alpha@example.com"))
        user_id = user.id
        task = AcquisitionTask(
            organization_id=user.organization_id, created_by=user.id, request_id=uuid4(),
            request={"product": "test", "markets": ["DE"], "buyer_types": ["supplier"]},
            queries=[{"key": key, "query": key, "status": "pending"} for key in ("one", "two")],
        )
        db.add(task)
        db.flush()
        identity = task.id

    began, release = Event(), Event()

    def query(_):
        began.set()
        assert release.wait(8)
        return {
            "supplier_reported_results": 1, "search_cost_cny": None,
            "cost_status": "supplier_cost_not_reported", "content_hash": "fixture",
            "candidates": [{"domain": "parts.example.org", "company_name": None,
                            "sources": [{"url": "https://parts.example.org/", "title": "Parts",
                                         "snippet": "Test evidence"}]}],
        }

    monkeypatch.setattr("app.acquisition_runner.discover_query", query)
    with ThreadPoolExecutor(max_workers=1) as pool:
        worker = pool.submit(run_next, setup_database)
        try:
            assert began.wait(8)
            with Session(setup_database) as db:
                user = db.get(User, user_id)
                assert control_task(identity, "pause", user, db).status == "paused"
                assert control_task(identity, "resume", user, db).status == "running"
            assert run_next(setup_database) is False
        finally:
            release.set()
        assert worker.result(timeout=8)
    assert run_next(setup_database)
    with Session(setup_database) as db:
        task = db.get(AcquisitionTask, identity)
        assert task.status == "needs_review"
        assert [item["attempts"] for item in task.queries] == [1, 1]
        assert db.scalar(select(func.count()).select_from(SearchCandidate).where(
            SearchCandidate.job_id == identity,
        )) == 1
        assert db.scalar(select(func.count()).select_from(CompanyEvidence).where(
            CompanyEvidence.organization_id == task.organization_id,
        )) == 2


def test_public_approval_is_scoped_idempotent_and_revocable(app_with_accounts, setup_database, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from uuid import uuid4

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.autonomous_routes import PermissionInput, review_permission
    from app.fetch_models import FetchAuthorization, FetchJob
    from app.models import User
    from app.search_models import SearchCandidate, SearchJob

    monkeypatch.setenv("FETCH_APPROVED_PUBLIC_ENABLED", "true")
    with Session(setup_database) as db:
        owner = db.scalar(select(User).where(User.email == "alpha@example.com"))
        outside = db.scalar(select(User).where(User.email == "beta@example.com"))
        job = SearchJob(organization_id=owner.organization_id, created_by=owner.id, request_id=uuid4(),
                        product_keyword="seat frames", target_countries=["DE"], target_customer_types=[],
                        status="partial", current_stage="result_processing", budget_limit=0)
        db.add(job)
        db.flush()
        db.add(SearchCandidate(
            organization_id=owner.organization_id, job_id=job.id, normalized_host="parts.example.org",
            website_url="https://parts.example.org/news", candidate_type="unknown", source_type="deepseek_search",
        ))
        db.commit()
        permission = PermissionInput(
            domain="parts.example.org", status="approved", terms_url="https://parts.example.org/terms",
            usage_basis="QA test", expires_at=datetime.now(timezone.utc) + timedelta(days=1),
            website_url="https://www.parts.example.org/", allowed_paths=["/", "/company"],
        )
        outsider = review_permission(permission, outside, db)
        assert outsider.terms["collection_status"] == "candidate_missing"
        approved = review_permission(permission, owner, db)
        assert approved.terms["collection_status"] == "queued"
        repeated = review_permission(permission, owner, db)
        assert approved.terms["fetch_job_id"] == repeated.terms["fetch_job_id"]
        auth = db.scalar(select(FetchAuthorization).where(FetchAuthorization.organization_id == owner.organization_id))
        assert auth.paths == ["/", "/company"]
        queued = db.scalar(select(FetchJob).where(FetchJob.authorization_id == auth.id))
        assert queued.url == "https://www.parts.example.org/"
        review_permission(permission.model_copy(update={"status": "rejected"}), owner, db)
        assert auth.status == "revoked"
        assert queued.status == "cancelled"


def test_precision_plan_uses_equipment_and_local_procurement_language():
    from app.autonomous_search import acquisition_plan

    plan = acquisition_plan("Ring Blower", ["Germany", "France"], ["system integrator"])
    assert {row["application"] for row in plan} == {"vacuum_handling", "aeration"}
    assert len({row["key"] for row in plan}) == len(plan) <= 12
    assert any("Lieferantenportal" in row["query"] for row in plan)
    assert any("portail fournisseurs" in row["query"] for row in plan)
    assert all("Automobilzulieferer" not in row["query"] for row in plan)


def test_precision_assessment_keeps_source_observations_and_role_inference_separate():
    from app.autonomous_search import candidate_assessment

    def evaluate(domain, title, snippet):
        return candidate_assessment("Ring Blower", domain, [
            {"url": "https://" + domain + "/", "title": title, "snippet": snippet},
        ])

    supplier = evaluate("boreal.example.com", "Boreal GmbH", "We manufacture ring blower units.")
    integrator = evaluate("boreal.example.com", "Boreal GmbH", "Vacuum lifting systems for heavy loads.")
    directory = evaluate("boreal.example.com", "Boreal GmbH", "Business directory for vacuum lifting systems.")
    unresolved = evaluate("boreal.example.com", "Boreal GmbH", "Logistics")
    assert supplier["inference"]["classification"] == "competitor"
    assert integrator["inference"]["classification"] == "high_potential"
    assert integrator["inference"]["direct_product_match"] is False
    assert integrator["observations"][0]["source_kind"] == "possible_official_site"
    assert directory["company_name"] is None
    assert directory["inference"]["classification"] == "unrelated"
    assert unresolved["inference"]["classification"] == "needs_validation"
    listing = evaluate("permasale.de",
                       "Gebraucht Gardner Denver Seitenkanalverdichter zum Verkauf bei Permasale GmbH",
                       "Pneumatic conveying systems and used equipment")
    assert listing["observations"][0]["source_kind"] == "supplier_page"
    assert listing["inference"]["classification"] != "high_potential"
    directory = evaluate("portal-nord.de", "PORTAL-NORD.de: Wagner GmbH & Co. KG",
                         "Wastewater aeration systems")
    assert directory["company_name"] is None
    assert directory["inference"]["classification"] == "unrelated"


def test_precision_task_preflights_then_reuses_same_actor_search(app_with_accounts, setup_database, monkeypatch):
    from uuid import uuid4

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.acquisition_runner import run_next
    from app.autonomous_models import AcquisitionTask
    from app.autonomous_routes import TaskInput, create_task
    from app.models import User

    monkeypatch.delenv("DEEPSEEK_CONFIG_OWNER", raising=False)
    monkeypatch.setattr("app.autonomous_routes.configuration", lambda: {"search_enabled": True})
    calls = []

    def search(query):
        calls.append(query)
        return discover_query(query, transport=lambda *_: {
            "candidates": [{"domain": "boreal.example.com", "sources": [{
                "url": "https://boreal.example.com/", "title": "Boreal GmbH",
                "snippet": "Vacuum lifting systems for heavy loads.",
            }]}],
            "supplier_reported_results": 1,
        })

    monkeypatch.setattr("app.acquisition_runner.discover_query", search)
    for _ in range(2):
        with Session(setup_database) as db:
            user = db.scalar(select(User).where(User.email == "alpha@example.com"))
            task = create_task(TaskInput(request_id=uuid4(), product="Ring Blower", markets=["Germany"],
                                         buyer_types=["system integrator"], candidate_target=1, mode="online"), user, db)
            identity = task.id
            assert task.queries[0]["kind"] == "local_evidence"
        assert run_next(setup_database)
        with Session(setup_database) as db:
            task = db.get(AcquisitionTask, identity)
            assert task.status == "needs_review"
            assert task.candidates[0]["inference"]["classification"] == "high_potential"
            assert task.queries[1]["search_cache_hit"] == (_ == 1)
            assert all(item["status"] == "skipped" for item in task.queries[2:])
    assert len(calls) == 1
