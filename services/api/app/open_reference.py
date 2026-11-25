"""Fixed-origin CC0 business reference providers for the German pilot."""
import json
import re
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, build_opener, ProxyHandler

from .deepseek import DeepSeekError, RejectRedirect
from .schemas import CompanyInput

QUERY = """SELECT DISTINCT ?item ?name ?site ?description WHERE {
 { ?item wdt:P452 wd:Q3477381 } UNION { ?item wdt:P31 wd:Q3477381 }
 ?item wdt:P17 wd:Q183; wdt:P856 ?site; rdfs:label ?name .
 FILTER(LANG(?name)="de")
 OPTIONAL { ?item schema:description ?description . FILTER(LANG(?description)="en") }
} ORDER BY ?item ?site ?name LIMIT 150"""
WIKIDATA = "https://www.wikidata.org/wiki/"
GLEIF = "https://api.gleif.org/api/v1/lei-records"


def load_json(base, params):
    request = Request(base + "?" + urlencode(params), headers={
        "Accept": "application/json",
        "User-Agent": "GlobalLeadAI/3.0 (CC0 business-data pilot)",
    })
    with build_opener(ProxyHandler({}), RejectRedirect()).open(request, timeout=22) as response:
        body = response.read(1_000_001)
    if len(body) > 1_000_000:
        raise ValueError("provider response too large")
    return json.loads(body)


SNAPSHOTS = Path("/app/open-reference")


class WikidataProvider:
    def discover(self):
        retrieved_at = None
        try:
            result = load_json("https://query.wikidata.org/sparql", {"format": "json", "query": QUERY})
        except (URLError, TimeoutError, DeepSeekError):
            snapshot = SNAPSHOTS / "wikidata.json"
            if not snapshot.is_file():
                raise
            saved = json.loads(snapshot.read_text(encoding="utf-8"))
            retrieved_at = saved["retrieved_at"]
            result = saved["data"]
        seen_ids, seen_domains, companies = set(), set(), []
        for row in result["results"]["bindings"]:
            qid = row["item"]["value"].rsplit("/", 1)[-1]
            name = row["name"]["value"].strip()
            url = row["site"]["value"].strip()
            try:
                parts = urlsplit(url)
                domain = CompanyInput.normalize_domain(url)
                if (parts.scheme not in ("https", "http") or parts.username is not None
                        or len(url) > 2048
                        or parts.port not in (None, 80 if parts.scheme == "http" else 443)
                        or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]*", domain or "")
                        or domain.endswith((".test", ".example", ".invalid", ".local", ".internal"))):
                    continue
            except ValueError:
                continue
            if (not re.fullmatch(r"Q[1-9][0-9]*", qid) or not 1 <= len(name) <= 160
                    or qid in seen_ids or domain in seen_domains):
                continue
            seen_ids.add(qid)
            seen_domains.add(domain)
            companies.append({"qid": qid, "name": name, "country": "DE", "domain": domain,
                              "website": urlunsplit((parts.scheme, parts.netloc, parts.path or "/", "", "")),
                              "description": row.get("description", {}).get("value", "").strip()[:500],
                              "source": WIKIDATA + qid, "retrieved_at": retrieved_at})
            if len(companies) == 50:
                break
        return companies


class GleifProvider:
    def verify(self, name):
        retrieved_at = None
        try:
            payload = load_json(GLEIF, {"filter[entity.legalName]": name,
                                        "filter[entity.legalAddress.country]": "DE", "page[size]": 15})
        except (URLError, TimeoutError, DeepSeekError):
            snapshot = SNAPSHOTS / "gleif-zf.json"
            if name != "ZF Friedrichshafen AG" or not snapshot.is_file():
                raise
            saved = json.loads(snapshot.read_text(encoding="utf-8"))
            retrieved_at = saved["retrieved_at"]
            payload = saved["data"]
        matches = []
        for row in payload["data"]:
            attrs = row["attributes"]
            entity = attrs["entity"]
            address = entity["legalAddress"]
            legal_name = entity["legalName"]["name"]
            lei = attrs["lei"]
            if (legal_name.casefold().strip() != name.casefold().strip() or address["country"] != "DE"
                    or not re.fullmatch(r"[A-Z0-9]{20}", lei)):
                continue
            matches.append({"legal_name": legal_name, "country": "DE", "lei": lei,
                            "source": GLEIF + "/" + lei, "retrieved_at": retrieved_at, "status": entity.get("status"),
                            "registered_address": ", ".join(
                                value for value in [*address.get("addressLines", []),
                                                    address.get("postalCode"), address.get("city")] if value)})
        return matches[0] if len(matches) == 1 else None
