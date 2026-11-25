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
