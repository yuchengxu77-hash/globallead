from dataclasses import dataclass
from decimal import Decimal
import re
from urllib.parse import unquote_plus, urlsplit, urlunsplit
from typing import Protocol
from uuid import UUID

from search_provider import FixtureProvider
from app.website_rules import TRACKING_PARAMS


@dataclass(frozen=True)
class QuerySearchInput:
    query_id: UUID
    query_text: str
    target_country: str
    language: str
    customer_type: str
    max_results: int = 20
    timeout_seconds: int = 5

    @property
    def logical_call_id(self) -> UUID:
        return self.query_id


@dataclass(frozen=True)
class SearchHit:
    url: str
    company_name: str | None = None


@dataclass(frozen=True)
class SearchResponse:
    hits: tuple[SearchHit, ...]
    request_id: str | None = None


class QuerySearchProvider(Protocol):
    name: str
    def estimate_query(self, request: QuerySearchInput) -> Decimal: ...
    def search_query(self, request: QuerySearchInput) -> SearchResponse: ...


class ProviderFailure(Exception):
    def __init__(self, code: str, retry_after: int | None = None):
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def normalize_url(value: str, tracking_params=TRACKING_PARAMS) -> tuple[str, str]:
    if len(value) > 2048 or any(ord(c) <= 32 or c == "\\" for c in value):
        raise ValueError("Invalid URL")
    url = urlsplit(value)
    host = (url.hostname or "").rstrip(".").encode("idna").decode().lower()
    if (
        url.scheme not in {"http", "https"} or url.username is not None
        or len(host) > 253 or "." not in host
        or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split("."))
    ):
        raise ValueError("Invalid URL")
    default_port = 443 if url.scheme == "https" else 80
    port = url.port
    authority = host if port in (None, default_port) else f"{host}:{port}"
    query = "&".join(part for part in url.query.split("&")
                     if unquote_plus(part.partition("=")[0]).casefold() not in tracking_params)
    canonical = urlunsplit((url.scheme, authority, url.path or "/", query, ""))
    if len(canonical.encode("utf-8")) > 2048:
        raise ValueError("Canonical URL exceeds storage limit")
    return canonical, host


class MultiQueryFixtureProvider(FixtureProvider):
    name = "fixture"

    def estimate_query(self, request: QuerySearchInput) -> Decimal:
        return Decimal("0")

    def search_query(self, request: QuerySearchInput) -> SearchResponse:
        hits = (
            SearchHit("https://globallead-fixture.invalid/?utm_source=fixture", "Globallead Fixture"),
            SearchHit("https://globallead-fixture.invalid/brands/second?branch=2", "Second Fixture"),
        )
        return SearchResponse(hits[:request.max_results], str(request.logical_call_id))
