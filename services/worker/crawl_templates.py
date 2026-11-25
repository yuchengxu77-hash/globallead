"""Versioned selectors for HTML already admitted by the fetch policy."""
from dataclasses import dataclass
import json
import re

from cssselect import SelectorError
from lxml import etree
from scrapling import Selector


@dataclass(frozen=True)
class Rule:
    field: str
    method: str
    expression: str
    pages: tuple[str, ...]


@dataclass(frozen=True)
class CrawlTemplate:
    name: str
    version: int
    rules: tuple[Rule, ...]

    @property
    def identifier(self):
        return f"{self.name}@{self.version}"


GENERAL = CrawlTemplate("corporate", 1, (
    Rule("company_name_observed", "css", "main h1, article h1, [itemtype$='/Organization'] > [itemprop=name]", ("homepage",)),
    Rule("business_description_observed", "xpath", "//main//p[@itemprop='description']", ("homepage", "about")),
))
AUTOMOTIVE = CrawlTemplate("automotive-parts", 1, GENERAL.rules + (
    Rule("product_category_observed", "css",
         "main [itemtype$='/Product'] [itemprop=name], main [data-product-name], main .product-card h2",
         ("homepage", "products")),
    Rule("business_activity_observed", "css", "main [data-manufacturing], main [data-distribution]",
         ("homepage", "about")),
))
TEMPLATES = {template.name: template for template in (GENERAL, AUTOMOTIVE)}

AUTOMOTIVE_TERMS = re.compile(
    r"automotive|auto parts|autoteile|kfz|fahrzeugteile|汽车零部件|汽车配件|repuestos de auto",
    re.IGNORECASE,
)


def template_for_product(product):
    return AUTOMOTIVE if AUTOMOTIVE_TERMS.search(product) else GENERAL


ORGANIZATION_TYPES = {"Organization", "Corporation", "LocalBusiness", "AutoPartsStore", "AutomotiveBusiness"}


def structured_observations(root, page_type):
    if page_type not in ("homepage", "about"):
        return
    for script in root.xpath("//script[@type='application/ld+json']")[:8]:
        raw = script.text or ""
        if len(raw) > 32_768:
            continue
        try:
            payload = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if isinstance(payload, dict):
            payload = payload.get("@graph", [payload])
        if not isinstance(payload, list):
            continue
        for obj in payload[:24]:
            if not isinstance(obj, dict):
                continue
            kind = obj.get("@type")
            if not isinstance(kind, str) or kind.rsplit("/", 1)[-1] not in ORGANIZATION_TYPES:
                continue
            address = obj.get("address")
            country = address.get("addressCountry") if isinstance(address, dict) else None
            for field, value in (
                ("company_name_observed", obj.get("name")),
                ("business_description_observed", obj.get("description")),
                ("location_statement_observed", country),
            ):
                if isinstance(value, str):
                    yield field, value, "json_ld_org_exact"


def template_observations(markup, page_type, template):
    root = Selector(markup, adaptive=False, huge_tree=False)
    for rule in template.rules:
        if page_type not in rule.pages:
            continue
        if rule.method not in {"css", "xpath"}:
            raise ValueError("invalid_selector_type")
        select = root.css if rule.method == "css" else root.xpath
        for node in select(rule.expression)[:8]:
            if node.tag in ("script", "style", "input"):
                continue
            yield rule.field, node.get_all_text(separator=" ", strip=True), "template_selector_exact"


PARSER_ERRORS = (SelectorError, etree.Error, ValueError, TypeError, AttributeError)
