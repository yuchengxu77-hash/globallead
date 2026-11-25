from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import version
import re
from urllib.parse import urljoin, urlsplit

from lxml import etree, html
from trafilatura import extract

from crawl_templates import GENERAL, PARSER_ERRORS, structured_observations, template_observations

EXTRACTOR_VERSION = f"trafilatura-{version('trafilatura')}/scrapling-{version('scrapling')}/observed-2"
MAX_BODY = 2 * 1024 * 1024
PAGE_WORDS = {
    "about": ("about", "company", "company profile", "über uns", "unternehmen", "关于", "acerca", "empresa"),
    "products": ("products", "produkte", "solutions", "产品", "productos", "services", "leistungen", "servicios"),
    "contact": ("contact", "kontakt", "联系", "contacto"),
}
BLOCKED_PATH = re.compile(r"(?:^|/)(?:login|log-in|signin|admin|cart|basket|checkout|account|payment|wp-admin)(?:/|$)", re.I)
PRIVATE_TEXT = re.compile(r"@|mailto:|tel:|(?:\+?\d[\s().-]*){7,}", re.I)
INSTRUCTION_TEXT = re.compile(r"ignore (?:all |any )?(?:previous|prior) instructions|system secrets", re.I)


def clean(value):
    return " ".join((value or "").split())


def parse(data):
    if len(data) > MAX_BODY:
        raise ValueError("body_too_large")
    text = data.decode("utf-8-sig")
    if not text.strip():
        return html.fromstring("<html></html>")
    return html.fromstring(text, parser=html.HTMLParser(no_network=True))


def origin(url):
    parts = urlsplit(url)
    return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


def discover(home_url, root):
    found = {}
    for anchor in root.xpath("//a[@href]"):
        href = anchor.get("href")
        try:
            target = urljoin(home_url, href)
            parts = urlsplit(target)
            if (origin(target) != origin(home_url) or parts.username is not None
                    or parts.query or parts.fragment or BLOCKED_PATH.search(parts.path)):
                continue
        except ValueError:
            continue
        signal = clean(f"{parts.path.replace('-', ' ').replace('_', ' ')} {anchor.text_content()}").casefold()
        for kind, words in PAGE_WORDS.items():
            if kind not in found and target != home_url and target not in found.values():
                if any(word in signal for word in words):
                    found[kind] = target
    return found


@dataclass(frozen=True)
class Observation:
    field: str
    excerpt: str
    locator: str


@dataclass(frozen=True)
class ExtractedPage:
    sha256: str
    length: int
    status: str
    language: str | None
    render_required: bool
    observations: tuple[Observation, ...]
    quality: tuple[str, ...]
    template_version: str | None = None
    template_review_fields: tuple[str, ...] = ()


def extract_page(data: bytes, page_type: str, *, template=GENERAL, source_url=None, revision=None) -> ExtractedPage:
    digest = sha256(data).hexdigest()
    try:
        root = parse(data)
    except (ValueError, etree.Error):
        return ExtractedPage(digest, len(data), "failed", None, False, (), ("invalid_html_or_encoding",))
    dynamic = bool(root.xpath("//*[@id='app' or @id='root' or @id='__next']")) and bool(root.xpath("//script"))
    language = clean(root.get("lang")).lower()[:20] or None
    if language and not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", language):
        language = None
    structured = tuple(structured_observations(root, page_type))
    # Exclude navigational, executable and embedded nodes before body and evidence extraction.
    for element in root.xpath("//script|//style|//nav|//footer|//aside|//noscript|//iframe|//form|//template"):
        element.drop_tree()
    try:
        markup = html.tostring(root, encoding="unicode")
        body = extract(markup, include_comments=False,
                       include_tables=True, include_links=False, favor_precision=True) or ""
    except (ValueError, RuntimeError, etree.Error):
        return ExtractedPage(digest, len(data), "failed", language, False, (), ("extractor_error",))
    paragraphs = [clean(line) for line in body.splitlines() if clean(line)]
    quality = []
    if not language:
        quality.append("language_unknown")
    if paragraphs and max(Counter(paragraphs).values()) > max(2, len(paragraphs) // 2):
        quality.append("repetitive")
    if len(clean(body)) < 80:
        quality.append("short_body")
    if dynamic and "short_body" in quality:
        quality.append("render_required")
    observations = []
    seen = set()

    def add(field, value, locator):
        value = clean(value)
        if (not value or len(value) > 500 or PRIVATE_TEXT.search(value) or INSTRUCTION_TEXT.search(value)
                or (field, value) in seen or len(observations) >= 20):
            return
        observations.append(Observation(field, value, locator))
        seen.add((field, value))

    template_version = template.identifier
    review_fields = ()
    if source_url and page_type != "contact":
        from globallead_templates import GlobalLeadError
        from industry_extraction import extract_industry

        try:
            selected, industry_values, review = extract_industry(data, source_url, revision)
            template_version = selected or template_version
            review_fields = tuple(review)
            for field, value, locator in industry_values:
                add(field, value, locator)
        except GlobalLeadError:
            quality.append("industry_template_fallback")

    for node in root.xpath("//title|//main//h1|//article//h1")[:4]:
        add("page_heading_observed", node.text_content(), "visible_heading_exact")
    if page_type == "homepage":
        names = root.xpath("//main//h1|//article//h1")
        if names:
            add("company_name_observed", names[0].text_content(), "visible_heading_exact")
    if page_type in ("homepage", "about"):
        for paragraph in paragraphs[:8]:
            if len(paragraph) >= 50:
                add("business_description_observed", paragraph, "extracted_text_exact")
                if re.search(r"manufactur|distribut|wholesal|herstell|fertig|großhandel|制造|分销|fabric", paragraph, re.I):
                    add("business_activity_observed", paragraph, "extracted_text_exact")
                if re.search(r"based in|headquartered in|sitz in|位于|sede en", paragraph, re.I):
                    add("location_statement_observed", paragraph, "extracted_text_exact")
    if page_type == "products":
        for node in root.xpath("//main//li|//article//li|//main//td|//main//h2")[:20]:
            item = clean(node.text_content())
            if item.casefold() not in {"products", "produkte", "productos", "产品", "services", "leistungen"}:
                field = "service_category_observed" if node.xpath(
                    "ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' services ')]"
                ) else "product_category_observed"
                add(field, item, "visible_product_block_exact")
    try:
        for field, value, locator in template_observations(markup, page_type, template):
            add(field, value, locator)
    except PARSER_ERRORS:
        quality.append("template_fallback")
    for field, value, locator in structured:
        add(field, value, locator)
    if not body.strip() and not observations:
        status = "empty"
    elif quality or (page_type in ("about", "products") and not any(
        item.field not in ("page_heading_observed",) for item in observations
    )):
        status = "partial"
    else:
        status = "success"
    return ExtractedPage(digest, len(data), status, language, "render_required" in quality,
                         tuple(observations), tuple(quality), template_version, review_fields)
