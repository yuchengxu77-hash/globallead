from hashlib import sha256
from urllib.parse import urlsplit

from crawl_templates import GENERAL
from fixture_html import PAGES
from html_extraction import EXTRACTOR_VERSION, discover, extract_page, parse
from lxml import etree
from site_access import SiteAccessPolicy

FIXTURE_HOME = "https://globallead-fixture.invalid/"
FIXTURE_TOTAL = 8 * 1024 * 1024


def analyze(candidate, review, cancelled, *, template=GENERAL):
    decision = SiteAccessPolicy().fixture(candidate, review)
    if decision.decision != "allowed":
        return {"status": "not_collected", "decision": decision.decision, "reason": decision.reason,
                "policy_version": decision.policy_version, "target_url": candidate.website_url}, []
    home = PAGES["/"].encode("utf-8")
    try:
        discovered = discover(FIXTURE_HOME, parse(home))
    except (ValueError, etree.Error):
        discovered = {}
    candidates = {"homepage": FIXTURE_HOME, **discovered}
    pages, missing, total = [], {}, 0
    for kind in ("homepage", "about", "products", "contact"):
        url = candidates.get(kind)
        if cancelled():
            return None, []
        if not url:
            missing[kind] = "not_found"
            continue
        parts = urlsplit(url)
        if (parts.scheme, parts.netloc) != ("https", "globallead-fixture.invalid"):
            missing[kind] = "outside_fixture_scope"
            continue
        raw = PAGES.get(parts.path)
        if raw is None:
            missing[kind] = "not_found"
            continue
        data = raw.encode("utf-8")
        total += len(data)
        if total > FIXTURE_TOTAL:
            missing[kind] = "total_byte_limit"
            break
        pages.append((kind, url, extract_page(data, kind, template=template)))
    good = any(obs.field not in ("page_heading_observed",) for _, _, page in pages for obs in page.observations)
    status = "success" if good and not missing and all(page.status == "success" for _, _, page in pages) else (
        "partial" if good else "insufficient_evidence"
    )
    return {"status": status, "decision": decision.decision, "reason": decision.reason,
            "policy_version": decision.policy_version, "target_url": candidate.website_url,
            "missing": missing, "source_type": "fixture_html",
            "robots_decision": "not_applicable_local_fixture"}, pages


def ingest_key(url, digest):
    return sha256(f"{url}\n{digest}\n{EXTRACTOR_VERSION}".encode()).hexdigest()
