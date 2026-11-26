from app.procurement_source import NOTICE_PATH, parse_notices


def test_ted_keeps_only_allowed_notice_fields_and_corporate_candidates():
    notices = parse_notices({"notices": [
        {"publication-number": "120-2026", "notice-title": {"deu": "Fahrzeugteile", "eng": "Vehicle parts"},
         "winner-name": {"deu": ["Teile GmbH", "Private Individual", "Sales GmbH user@example.org"]},
         "buyer-country": ["DEU"], "winner-email": "private@example.org",
         "links": {"html": "https://outside.example.org"}},
        {"publication-number": "../../unexpected", "winner-name": {"deu": "Other AG"}},
    ]})
    assert len(notices) == 1
    notice = notices[0]
    assert notice["winner-name"] == ["Teile GmbH"]
    assert notice["buyer-country"] == ["DEU"]
    assert notice["url"] == "https://ted.europa.eu/en/notice/120-2026/html"
    assert not {"winner-email", "links"}.intersection(notice)
    assert NOTICE_PATH.fullmatch("/de/notice/120-2026/html")
    assert not NOTICE_PATH.fullmatch("/de/notice/120-2026/html/other")


def test_ted_search_and_collection_keep_public_notices_out_of_crm(app_with_accounts, setup_database, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from uuid import uuid4

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.autonomous_routes import PermissionInput, ProcurementSearchInput, collect_ted_notice, review_permission, ted_search
    from app.candidate_import_routes import _preview
    from app.fetch_models import FetchAuthorization
    from app.fetch_state import eligible_candidate
    from app.models import User
    from app.search_models import SearchCandidate

    monkeypatch.setenv("FETCH_APPROVED_PUBLIC_ENABLED", "true")
    from app.opportunity_routes import WatchInput, add_watch, alerts, run_watch

    notices = parse_notices({"notices": [{"publication-number": "120-2026", "winner-name": "Teile GmbH",
                                        "notice-title": "Synthetic seat frame contract"}]})
    monkeypatch.setattr("app.autonomous_routes.search_notices", lambda _page: (notices, 1))
    expires = datetime.now(timezone.utc) + timedelta(days=1)
    with Session(setup_database) as db:
        user = db.scalar(select(User).where(User.email == "alpha@example.com"))
        review_permission(PermissionInput(
            domain="api.ted.europa.eu", status="approved", terms_url="https://docs.ted.europa.eu/api/latest/search.html",
            usage_basis="TED public QA test", expires_at=expires, allowed_paths=["/v3/notices/search"],
        ), user, db)
        website = PermissionInput(
            domain="ted.europa.eu", status="approved", terms_url="https://ted.europa.eu/en/legal-notice",
            usage_basis="TED public QA test", expires_at=expires, allowed_patterns=["/en/notice/*/html"],
        )
        review_permission(website, user, db)
        add_watch(WatchInput(keyword="seat frame", sources={"ted"}), user, db)
        request = ProcurementSearchInput(request_id=uuid4())
        result = ted_search(request, user, db)
        candidate = db.scalar(select(SearchCandidate).where(SearchCandidate.job_id == result["job_id"]))
        assert result["count"] == 1
        assert ted_search(request, user, db)["reused"]
        assert run_watch(setup_database)
        assert len(alerts(user, db)) == 1
        assert not run_watch(setup_database)
        other = db.scalar(select(User).where(User.email == "beta@example.com"))
        assert alerts(other, db) == []
        assert not _preview(db, user, candidate)["eligible"]
        queued = collect_ted_notice(candidate.id, user, db)
        assert queued["status"] == "queued"
        approval = db.scalar(select(FetchAuthorization).where(FetchAuthorization.candidate_id == candidate.id))
        assert approval.paths == ["/en/notice/120-2026/html"]
        assert eligible_candidate(db, approval).id == candidate.id
        review_permission(website.model_copy(update={"status": "rejected"}), user, db)
        assert eligible_candidate(db, approval) is None
