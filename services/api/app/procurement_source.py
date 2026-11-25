"""Fixed-origin TED procurement data provider."""
import json
import re
from urllib.request import ProxyHandler, Request, build_opener

from .deepseek import RejectRedirect

SEARCH_URL = "https://api.ted.europa.eu/v3/notices/search"
NOTICE_HOST = "ted.europa.eu"
NOTICE_ORIGIN = "https://" + NOTICE_HOST
NOTICE_PATH = re.compile(r"/(?:de|en)/notice/[0-9]{1,8}-[0-9]{4}/html")
PUBLICATION = re.compile(r"[0-9]{1,8}-[0-9]{4}")
QUERY = "buyer-country = DEU AND classification-cpv = 343* AND publication-date >= 20240101 SORT BY publication-date DESC"
FIELDS = (
    "publication-number", "publication-date", "notice-title", "buyer-name", "buyer-country",
    "winner-name", "winner-country", "classification-cpv", "notice-type", "total-value", "total-value-cur",
    "deadline-receipt-tender-date-lot",
)
INCORPORATED = re.compile(r"\b(?:GmbH|AG|KG|UG|SE|Ltd|SAS|SARL)\b", re.I)
SENSITIVE = re.compile(r"@|https?://|\b(?:Herrn?|Frau|Mr|Mrs|Ms|contact person)\b|(?:\+?\d[ ()-]*){9,}", re.I)


def values(value):
    if isinstance(value, str):
        clean = " ".join(value.split())
        if clean:
            yield clean
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield str(value)
    elif isinstance(value, dict):
        for key in ("deu", "eng", "ger"):
            yield from values(value.get(key))
    elif isinstance(value, list):
        for element in value:
            yield from values(element)


def clean_field(value, *, maximum=500):
    return list(dict.fromkeys(text for text in values(value) if len(text) <= maximum and not SENSITIVE.search(text)))[:16]


def parse_notices(payload):
    records = {}
    for row in payload["notices"]:
        if not isinstance(row, dict):
            continue
        number = next(values(row.get("publication-number")), "")
        if PUBLICATION.fullmatch(number) is None:
            continue
        notice = {field: clean_field(row.get(field)) for field in FIELDS if field not in ("winner-name", "publication-number")}
        notice["winner-name"] = [name for name in clean_field(row.get("winner-name"), maximum=160)
                                 if INCORPORATED.search(name)]
        notice["publication-number"] = number
        notice["url"] = f"{NOTICE_ORIGIN}/en/notice/{number}/html"
        records[number] = notice
    return list(records.values())


def search_notices(page):
    request = Request(SEARCH_URL, data=json.dumps({
        "query": QUERY, "fields": FIELDS, "page": page, "limit": 50, "scope": "ALL",
    }).encode(), headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "User-Agent": "GlobalLeadAI/4.3 (German procurement pilot)",
    })
    with build_opener(ProxyHandler({}), RejectRedirect()).open(request, timeout=25) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("ted_response_too_large")
    payload = json.loads(raw)
    return parse_notices(payload), payload.get("totalNoticeCount")
