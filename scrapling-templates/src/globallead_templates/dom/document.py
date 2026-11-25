"""HTML access layer.

Scrapling is the parser of record. We never use its fetchers: the caller hands
in HTML it is already permitted to hold, plus the source URL for provenance.
"""

from __future__ import annotations

import hashlib
import html as html_module
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import cached_property
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urljoin, urlparse

from scrapling.parser import Adaptor, Selector

from ..errors import DocumentError

_MAIN_SELECTORS = (
    "main",
    "article",
    "[role=main]",
    "#content",
    "#main",
    ".content",
    ".main-content",
    ".page-content",
)


@dataclass(frozen=True)
class SourceDescriptor:
    """Where the HTML came from, for the evidence block and the output header."""

    url: str
    retrieved_at: str | None = None
    content_type: str = "text/html"
    byte_size: int = 0
    sha256: str = ""
    allow_fetching: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "retrieved_at": self.retrieved_at,
            "content_type": self.content_type,
            "byte_size": self.byte_size,
            "sha256": self.sha256,
            "allow_fetching": self.allow_fetching,
        }


class HtmlDocument:
    """A parsed page plus the derived views extraction strategies need."""

    def __init__(
        self,
        html: str | bytes,
        url: str,
        *,
        encoding: str = "utf-8",
        retrieved_at: str | None = None,
        content_type: str = "text/html",
        source_name: str | None = None,
    ) -> None:
        if isinstance(html, bytes):
            raw = html
            try:
                text = html.decode(encoding, errors="replace")
            except LookupError:
                text = html.decode("utf-8", errors="replace")
        else:
            text = html
            raw = html.encode(encoding, errors="replace")
        if not text.strip():
            raise DocumentError("empty HTML document", detail={"url": url})
        self._html = text
        self._raw = raw
        self._encoding = encoding
        self.url = url
        self.source_name = source_name or url
        self._selector: Selector | None = None
        self._source = SourceDescriptor(
            url=url,
            retrieved_at=retrieved_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            content_type=content_type,
            byte_size=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(),
        )

    # ------------------------------------------------------------------ basics
    @classmethod
    def from_file(cls, path: str | Path, url: str | None = None, **kwargs: Any) -> "HtmlDocument":
        path = Path(path)
        raw = path.read_bytes()
        return cls(raw, url or f"file:///{path.as_posix().lstrip('/')}", **kwargs)

    @property
    def source(self) -> SourceDescriptor:
        return self._source

    @property
    def html(self) -> str:
        return self._html

    @property
    def selector(self) -> Selector:
        if self._selector is None:
            try:
                self._selector = Adaptor(
                    self._html, url=self.url, encoding=self._encoding, huge_tree=True
                )
            except Exception as exc:  # pragma: no cover - defensive
                raise DocumentError(f"cannot parse HTML: {exc}") from exc
        return self._selector

    # -------------------------------------------------------------- navigation
    def css(self, selector: str, scope: Selector | None = None) -> list[Selector]:
        root = scope if scope is not None else self.selector
        try:
            return list(root.css(selector))
        except Exception as exc:
            raise DocumentError(f"invalid CSS selector {selector!r}: {exc}") from exc

    def xpath(self, expression: str, scope: Selector | None = None) -> list[Selector]:
        root = scope if scope is not None else self.selector
        try:
            return list(root.xpath(expression))
        except Exception as exc:
            raise DocumentError(f"invalid XPath {expression!r}: {exc}") from exc

    def body(self) -> Selector:
        nodes = self.css("body")
        if nodes:
            return nodes[0]
        return self.selector

    @cached_property
    def meta_map(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for node in self.css("meta"):
            attrs = node.attrib
            key = attrs.get("property") or attrs.get("name") or attrs.get("http-equiv")
            content = attrs.get("content")
            if key and content:
                out.setdefault(key.strip().lower(), content.strip())
        return out

    def meta(self, key: str) -> str | None:
        return self.meta_map.get(key.strip().lower())

    @cached_property
    def base_url(self) -> str:
        for node in self.css("base[href]"):
            href = node.attrib.get("href")
            if href:
                return urljoin(self.url, href)
        return self.url

    def absolute(self, href: str) -> str:
        return urljoin(self.base_url, href.strip())

    @property
    def parsed_url(self):
        return urlparse(self.url)

    # ------------------------------------------------------------------- text
    @cached_property
    def visible_text(self) -> str:
        """All human-visible text, scripts and styles removed."""
        node = self.body()
        try:
            text = node.get_all_text(separator="\n", strip=True)
        except Exception:  # pragma: no cover - defensive
            text = ""
        return str(text)

    @cached_property
    def main_root(self) -> Selector:
        """The densest plausible content region, used for adaptive fallbacks."""
        best: Selector | None = None
        best_len = 0
        for selector in _MAIN_SELECTORS:
            for node in self.css(selector):
                length = len(node_text(node))
                if length > best_len:
                    best, best_len = node, length
        if best is not None and best_len >= 200:
            return best
        return self.body()

    # --------------------------------------------------------------- JSON-LD
    @cached_property
    def jsonld_nodes(self) -> list[dict[str, Any]]:
        from ..extract.jsonld import flatten_blocks

        blocks: list[str] = []
        for node in self.css('script[type="application/ld+json"]'):
            # Scrapling's text helpers skip <script>; the raw node text is what we want.
            try:
                text = str(getattr(node, "text", "") or "")
            except Exception:  # pragma: no cover - defensive
                text = ""
            text = html_module.unescape(text)
            if text.strip():
                blocks.append(text)
        return flatten_blocks(blocks)

    # ------------------------------------------------------------ trafilatura
    @cached_property
    def trafilatura_data(self) -> dict[str, Any]:
        import trafilatura

        try:
            payload = trafilatura.extract(
                self._html,
                url=self.url,
                output_format="json",
                with_metadata=True,
                include_comments=False,
                include_tables=True,
                favor_precision=False,
            )
        except Exception:  # pragma: no cover - trafilatura is best-effort
            return {}
        if not payload:
            return {}
        try:
            data = json.loads(payload)
        except (TypeError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    @cached_property
    def main_text(self) -> str:
        """Main content text: Trafilatura's extraction, or the visible text."""
        text = self.trafilatura_data.get("text")
        if isinstance(text, str) and text.strip():
            return text
        return self.visible_text

    def find_by_text(self, text: str, *, partial: bool = False) -> list[Selector]:
        try:
            hits = self.selector.find_by_text(text, first_match=False, partial=partial)
        except Exception:  # pragma: no cover - defensive
            return []
        if hits is None:
            return []
        if isinstance(hits, Selector):
            return [hits]
        return list(hits)


def node_text(node: Selector) -> str:
    """All text inside a node, whitespace-collapsed."""
    if node is None:
        return ""
    try:
        raw = str(node.get_all_text(separator=" ", strip=True))
    except Exception:  # pragma: no cover - defensive
        return ""
    return " ".join(raw.split())


def node_block_text(node: Selector) -> str:
    """All text inside a node, preserving line structure."""
    if node is None:
        return ""
    try:
        return str(node.get_all_text(separator="\n", strip=True))
    except Exception:  # pragma: no cover - defensive
        return ""


def node_attr(node: Selector, attribute: str) -> str | None:
    if node is None:
        return None
    value = node.attrib.get(attribute)
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def node_path(node: Selector) -> str:
    """A stable-ish XPath locator for the evidence record."""
    try:
        return str(node.generate_full_xpath_selector)
    except Exception:  # pragma: no cover - defensive
        return ""


def node_html(node: Selector) -> str:
    try:
        return str(node.html_content)
    except Exception:  # pragma: no cover - defensive
        return ""


def iter_ancestors(node: Selector, limit: int = 4) -> Iterable[Selector]:
    current = node
    for _ in range(limit):
        try:
            parent = current.parent
        except Exception:  # pragma: no cover - defensive
            return
        if parent is None or isinstance(parent, str):
            return
        yield parent
        current = parent
