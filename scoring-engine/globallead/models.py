"""Input models and tolerant parsing of the public JSON contract."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .errors import InputValidationError
from .util import as_list, as_text, parse_date, unique_texts


def _first(mapping: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, "", [], {}):
            return mapping[key]
    return default


def _parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().casefold() in {"1", "true", "yes", "y", "verified"}


def _parse_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace(",", "").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else default


def _unit_float(value: Any, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    number = _parse_float(value, default if default is not None else 0.0)
    if number > 1.0:
        number = number / 100.0
    return max(0.0, min(1.0, number))


def _parse_hs_codes(value: Any) -> list[str]:
    rows = as_list(value)
    codes: list[str] = []
    for row in rows:
        text = as_text(row)
        for match in re.findall(r"\d{4,10}", text):
            if match not in codes:
                codes.append(match)
    return codes


@dataclass
class ProductProfile:
    name: str
    name_en: str = ""
    category: str | None = None
    hs_codes: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    applications: list[str] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    processes: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    specs: list[str] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_dict(cls, value: Any) -> "ProductProfile":
        if isinstance(value, str):
            return cls(name=value.strip())
        if not isinstance(value, dict):
            raise InputValidationError("user_profile.product must be an object or string")
        name = as_text(_first(value, "name", "name_zh", "product", "title"))
        if not name:
            raise InputValidationError("user_profile.product.name is required")
        return cls(
            name=name,
            name_en=as_text(_first(value, "name_en", "english_name", default="")),
            category=as_text(_first(value, "category", "category_id", default="")) or None,
            hs_codes=_parse_hs_codes(_first(value, "hs_codes", "hs_code", "hs", default=[])),
            keywords=unique_texts(as_list(_first(value, "keywords", "keyword", "tags", default=[]))),
            applications=unique_texts(as_list(_first(value, "applications", "use_cases", default=[]))),
            materials=unique_texts(as_list(_first(value, "materials", "material", default=[]))),
            processes=unique_texts(as_list(_first(value, "processes", "process", "capabilities", default=[]))),
            certifications=unique_texts(as_list(_first(value, "certifications", "certificates", default=[]))),
            specs=unique_texts(as_list(_first(value, "specs", "specifications", default=[]))),
            description=as_text(_first(value, "description", "summary", default="")),
        )

    @property
    def text(self) -> str:
        parts = [
            self.name,
            self.name_en,
            self.description,
            *self.keywords,
            *self.applications,
            *self.materials,
            *self.processes,
            *self.specs,
            *self.certifications,
        ]
        return " | ".join(p for p in parts if p)

    @property
    def core_text(self) -> str:
        parts = [self.name, self.name_en, self.description, *self.keywords, *self.applications]
        return " | ".join(p for p in parts if p)


@dataclass
class ProductItem:
    name: str
    category: str | None = None
    keywords: list[str] = field(default_factory=list)
    hs_codes: list[str] = field(default_factory=list)
    applications: list[str] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_value(cls, value: Any) -> "ProductItem | None":
        if isinstance(value, str):
            name = value.strip()
            return cls(name=name) if name else None
        if not isinstance(value, dict):
            return None
        name = as_text(_first(value, "name", "name_zh", "product", "title", "description"))
        if not name:
            return None
        return cls(
            name=name,
            category=as_text(_first(value, "category", "category_id", default="")) or None,
            keywords=unique_texts(as_list(_first(value, "keywords", "tags", default=[]))),
            hs_codes=_parse_hs_codes(_first(value, "hs_codes", "hs_code", default=[])),
            applications=unique_texts(as_list(_first(value, "applications", default=[]))),
            materials=unique_texts(as_list(_first(value, "materials", "material", default=[]))),
            description=as_text(_first(value, "description", "summary", default="")),
        )

    @property
    def text(self) -> str:
        parts = [self.name, self.description, *self.keywords, *self.applications, *self.materials]
        return " | ".join(p for p in parts if p)


@dataclass
class EvidenceInput:
    id: str
    field: str
    claim: str
    value: str
    source_url: str | None
    source_type: str
    snippet: str
    retrieved_at: str | None
    verified: bool
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_value(cls, value: Any, index: int) -> "EvidenceInput | None":
        if isinstance(value, str):
            value = {"claim": value}
        if not isinstance(value, dict):
            return None
        evidence_id = as_text(_first(value, "id", "evidence_id", default=f"ev-{index:03d}"))
        claim = as_text(_first(value, "claim", "text", "description", "value", default=""))
        field_name = as_text(_first(value, "field", "dimension", "attribute", default=""))
        source_url = as_text(_first(value, "source_url", "url", "link", default="")) or None
        source_type = as_text(
            _first(value, "source_type", "source", "publisher_type", default="unknown")
        ).casefold().replace(" ", "_")
        if not claim and not field_name:
            return None
        return cls(
            id=evidence_id,
            field=field_name,
            claim=claim,
            value=as_text(_first(value, "value", "observed_value", default=claim)),
            source_url=source_url,
            source_type=source_type or "unknown",
            snippet=as_text(_first(value, "snippet", "quote", "excerpt", default="")),
            retrieved_at=as_text(_first(value, "retrieved_at", "date", "published_at", default="")) or None,
            verified=_parse_bool(value.get("verified")),
            raw=value,
        )


_SIGNAL_TYPE_ALIASES = {
    "import": "import_record",
    "customs": "import_record",
    "customs_record": "import_record",
    "import_data": "import_record",
    "new_factory": "new_plant",
    "factory": "new_plant",
    "capacity_expansion": "expansion",
    "plant_expansion": "expansion",
    "line_expansion": "new_production_line",
    "new_line": "new_production_line",
    "hiring": "procurement_hiring",
    "job_posting": "procurement_hiring",
    "exhibition": "trade_show",
    "trade_fair": "trade_show",
    "sourcing": "sourcing_request",
    "request_for_quotation": "rfq",
    "quote_request": "rfq",
}


def normalize_signal_type(value: Any) -> str:
    text = as_text(value).casefold().strip().replace("-", "_").replace(" ", "_")
    return _SIGNAL_TYPE_ALIASES.get(text, text or "other")


@dataclass
class Signal:
    id: str
    type: str
    description: str
    date: str | None
    strength: float
    source_url: str | None
    source_type: str
    relevance: float | None
    hs_codes: list[str]
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_value(cls, value: Any, index: int) -> "Signal | None":
        if isinstance(value, str):
            value = {"description": value}
        if not isinstance(value, dict):
            return None
        description = as_text(
            _first(value, "description", "text", "title", "summary", "claim", default="")
        )
        if not description:
            return None
        return cls(
            id=as_text(_first(value, "id", "signal_id", default=f"sig-{index:03d}")),
            type=normalize_signal_type(_first(value, "type", "signal_type", "kind", default="other")),
            description=description,
            date=as_text(_first(value, "date", "published_at", "detected_at", default="")) or None,
            strength=_unit_float(_first(value, "strength", "confidence", default=0.6), 0.6) or 0.6,
            source_url=as_text(_first(value, "source_url", "url", "link", default="")) or None,
            source_type=as_text(
                _first(value, "source_type", "source", "publisher_type", default="unknown")
            ).casefold().replace(" ", "_"),
            relevance=_unit_float(_first(value, "product_relevance", "relevance", default=None)),
            hs_codes=_parse_hs_codes(_first(value, "hs_codes", "hs_code", default=[])),
            raw=value,
        )


@dataclass
class TradeRecord:
    id: str
    date: str | None
    hs_code: str | None
    product_desc: str
    direction: str
    importer: str
    exporter: str
    exporter_country: str | None
    value_usd: float | None
    quantity: float | None
    source_url: str | None
    source_type: str
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_value(cls, value: Any, index: int) -> "TradeRecord | None":
        if not isinstance(value, dict):
            return None
        product_desc = as_text(
            _first(value, "product_desc", "description", "product", "hs_description", default="")
        )
        hs_code = as_text(_first(value, "hs_code", "hs", default="")) or None
        if not product_desc and not hs_code:
            return None
        direction = as_text(_first(value, "direction", "flow", default="")).casefold()
        direction = {"imports": "import", "inbound": "import", "exports": "export", "outbound": "export"}.get(
            direction, direction
        )
        if direction not in {"import", "export", "unknown"}:
            direction = "unknown"
        value_usd = _first(value, "value_usd", "amount_usd", "value", default=None)
        return cls(
            id=as_text(_first(value, "id", "trade_id", default=f"trade-{index:03d}")),
            date=as_text(_first(value, "date", "shipment_date", "period", default="")) or None,
            hs_code=hs_code,
            product_desc=product_desc,
            direction=direction,
            importer=as_text(_first(value, "importer", "buyer", default="")),
            exporter=as_text(_first(value, "exporter", "supplier", default="")),
            exporter_country=as_text(
                _first(value, "exporter_country", "origin_country", default="")
            ) or None,
            value_usd=_parse_float(value_usd, 0.0) if value_usd not in (None, "") else None,
            quantity=_parse_float(_first(value, "quantity", "qty", default=None), 0.0)
            if _first(value, "quantity", "qty", default=None) not in (None, "")
            else None,
            source_url=as_text(_first(value, "source_url", "url", default="")) or None,
            source_type=as_text(
                _first(value, "source_type", "source", default="customs")
            ).casefold().replace(" ", "_"),
            raw=value,
        )


@dataclass
class Research:
    sources_checked: list[str] = field(default_factory=list)
    search_completed: bool = False
    as_of: str | None = None

    @classmethod
    def from_value(cls, value: Any) -> "Research":
        if not isinstance(value, dict):
            return cls()
        sources = unique_texts(
            as_list(_first(value, "sources_checked", "sources", "checked_sources", default=[]))
        )
        return cls(
            sources_checked=sources,
            search_completed=_parse_bool(
                _first(value, "search_completed", "completed", default=False)
            ),
            as_of=as_text(_first(value, "as_of", "search_date", default="")) or None,
        )


@dataclass
class UserProfile:
    company_name: str
    country: str | None
    product: ProductProfile
    target_countries: list[str]
    target_customer_types: list[str]
    capabilities: dict[str, Any]
    constraints: dict[str, Any]
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, value: Any) -> "UserProfile":
        if not isinstance(value, dict):
            raise InputValidationError("user_profile must be a JSON object")
        product_value = _first(value, "product", "product_profile", "offering", default=None)
        if product_value is None:
            raise InputValidationError("user_profile.product is required")
        product = ProductProfile.from_dict(product_value)
        targets = unique_texts(as_list(_first(value, "target_countries", "countries", default=[])))
        if not targets:
            raise InputValidationError("user_profile.target_countries is required")
        capabilities = _first(value, "capabilities", "manufacturing", default={})
        if not isinstance(capabilities, dict):
            capabilities = {"description": as_text(capabilities)}
        target_types = unique_texts(
            as_list(_first(value, "target_customer_types", "customer_types", default=[]))
        )
        return cls(
            company_name=as_text(_first(value, "company_name", "name", default="")),
            country=as_text(_first(value, "country", default="")) or None,
            product=product,
            target_countries=targets,
            target_customer_types=target_types,
            capabilities=capabilities,
            constraints=_first(value, "constraints", default={}) or {},
            raw=value,
        )

    @property
    def certifications(self) -> list[str]:
        caps = self.capabilities
        values = [
            *self.product.certifications,
            *as_list(_first(caps, "certifications", "certificates", default=[])),
        ]
        return unique_texts(values)

    @property
    def processes(self) -> list[str]:
        values = [*self.product.processes]
        values += as_list(_first(self.capabilities, "processes", "capabilities", default=[]))
        return unique_texts(values)


@dataclass
class Candidate:
    id: str
    name: str
    country: str | None
    region: str | None
    website: str | None
    description: str
    products: list[ProductItem]
    industry_tags: list[str]
    declared_customer_type: str | None
    manufacturing: dict[str, Any]
    signals: list[Signal]
    trade_history: list[TradeRecord]
    evidence: list[EvidenceInput]
    research: Research
    markets_served: list[str]
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, value: Any) -> "Candidate":
        if not isinstance(value, dict):
            raise InputValidationError("candidate must be a JSON object")
        candidate_id = as_text(_first(value, "id", "candidate_id", "company_id", default=""))
        name = as_text(_first(value, "name", "company_name", default=""))
        if not candidate_id:
            raise InputValidationError("candidate.id is required")
        if not name:
            raise InputValidationError("candidate.name is required")

        product_values = _first(value, "main_products", "products", "offering", default=[])
        products = [
            item
            for item in (
                ProductItem.from_value(raw) for raw in as_list(product_values)
            )
            if item is not None
        ]

        manufacturing = _first(value, "manufacturing", "capabilities", default={})
        if not isinstance(manufacturing, dict):
            manufacturing = {"processes": as_list(manufacturing)}
        for key in ("processes", "certifications", "plants"):
            if key not in manufacturing and value.get(key):
                manufacturing[key] = unique_texts(as_list(value[key]))
            elif key in manufacturing:
                manufacturing[key] = unique_texts(as_list(manufacturing[key]))
        for key in ("employees", "revenue_eur_m"):
            if key not in manufacturing:
                alt = _first(value, key, default=None)
                if alt is not None:
                    manufacturing[key] = alt

        evidence = [
            item
            for item in (
                EvidenceInput.from_value(raw, idx)
                for idx, raw in enumerate(as_list(_first(value, "evidence", "sources", default=[])), start=1)
            )
            if item is not None
        ]
        signals = [
            item
            for item in (
                Signal.from_value(raw, idx)
                for idx, raw in enumerate(
                    as_list(_first(value, "procurement_signals", "buying_signals", "signals", default=[])),
                    start=1,
                )
            )
            if item is not None
        ]
        trades = [
            item
            for item in (
                TradeRecord.from_value(raw, idx)
                for idx, raw in enumerate(
                    as_list(_first(value, "trade_history", "trade_records", "customs_records", default=[])),
                    start=1,
                )
            )
            if item is not None
        ]
        research = Research.from_value(_first(value, "research", "search", default={}))
        markets_served = unique_texts(
            as_list(_first(value, "markets_served", "served_markets", "sales_markets", default=[]))
        )
        return cls(
            id=candidate_id,
            name=name,
            country=as_text(_first(value, "country", "hq_country", default="")) or None,
            region=as_text(_first(value, "region", "state", "province", default="")) or None,
            website=as_text(_first(value, "website", "url", default="")) or None,
            description=as_text(_first(value, "description", "summary", "profile", default="")),
            products=products,
            industry_tags=unique_texts(
                as_list(_first(value, "industry_tags", "industries", "tags", default=[]))
            ),
            declared_customer_type=as_text(
                _first(value, "declared_customer_type", "customer_type", "company_type", default="")
            )
            or None,
            manufacturing=manufacturing,
            signals=signals,
            trade_history=trades,
            evidence=evidence,
            research=research,
            markets_served=markets_served,
            raw=value,
        )

    @property
    def certifications(self) -> list[str]:
        return unique_texts(as_list(self.manufacturing.get("certifications", [])))

    @property
    def processes(self) -> list[str]:
        return unique_texts(as_list(self.manufacturing.get("processes", [])))

    @property
    def employees(self) -> float | None:
        value = self.manufacturing.get("employees")
        return _parse_float(value, 0.0) if value not in (None, "") else None

    @property
    def revenue_eur_m(self) -> float | None:
        value = self.manufacturing.get("revenue_eur_m")
        return _parse_float(value, 0.0) if value not in (None, "") else None

    @property
    def all_text(self) -> str:
        parts = [
            self.name,
            self.description,
            *[p.text for p in self.products],
            *self.industry_tags,
            *self.processes,
            *self.certifications,
            str(self.manufacturing.get("description", "")),
            *[s.description for s in self.signals],
            *[t.product_desc for t in self.trade_history],
            *[e.claim for e in self.evidence],
            *[e.snippet for e in self.evidence],
        ]
        return " | ".join(p for p in parts if p)

    @property
    def product_text(self) -> str:
        parts = [p.text for p in self.products]
        if not parts:
            parts = [self.description]
        return " | ".join(p for p in parts if p)


@dataclass
class Case:
    request_id: str
    user: UserProfile
    candidate: Candidate
    industry: str
    language: str
    as_of: str | None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def as_of_date(self):
        return parse_date(self.as_of)


def parse_case(payload: Any) -> Case:
    if not isinstance(payload, dict):
        raise InputValidationError("Input must be a JSON object")
    user_value = _first(payload, "user_profile", "supplier", "user", default=None)
    candidate_value = _first(payload, "candidate", "target", "company", default=None)
    if user_value is None:
        raise InputValidationError("user_profile is required")
    if candidate_value is None:
        raise InputValidationError("candidate is required")
    user = UserProfile.from_dict(user_value)
    candidate = Candidate.from_dict(candidate_value)
    industry = as_text(_first(payload, "industry", "industry_profile", default="")) or "industrial_auto_parts"
    language = as_text(_first(payload, "language", "lang", default=""))
    if language not in {"zh", "en"}:
        language = ""
    as_of = (
        as_text(_first(payload, "as_of", "analysis_date", default=""))
        or candidate.research.as_of
        or ""
    ) or None
    return Case(
        request_id=as_text(_first(payload, "request_id", "id", default="")) or f"case-{candidate.id}",
        user=user,
        candidate=candidate,
        industry=industry,
        language=language,
        as_of=as_of,
        raw=payload,
    )
