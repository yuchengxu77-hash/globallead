"""The standardised company JSON document.

One envelope for all ten template kinds: identity and business facts under
``company``, kind-specific facts under ``notice`` / ``exhibitor`` / ``show``,
per-item results under ``items`` for directory pages, and the evidence map that
cites every value.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..evidence.models import FieldEvidence
from ..validate.quality import QualityReport


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Address(Base):
    street: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None


class Contacts(Base):
    general_email: str | None = None
    general_phone: str | None = None
    fax: str | None = None
    press_email: str | None = None
    sales_email: str | None = None
    hr_email: str | None = None
    procurement_email: str | None = None
    procurement_phone: str | None = None


class Business(Base):
    segments: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    oem_customers: list[str] = Field(default_factory=list)
    vehicle_types: list[str] = Field(default_factory=list)
    parts_categories: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    manufacturing_processes: list[str] = Field(default_factory=list)
    industries_served: list[str] = Field(default_factory=list)
    service_regions: list[str] = Field(default_factory=list)
    channel_types: list[str] = Field(default_factory=list)


class Identifiers(Base):
    ticker: str | None = None
    stock_exchange: str | None = None
    duns: str | None = None
    vat: str | None = None
    lei: str | None = None
    registration_number: str | None = None


class Association(Base):
    member_count: int | None = None
    scope: str | None = None
    member_types: list[str] = Field(default_factory=list)
    services: list[str] = Field(default_factory=list)


class Company(Base):
    legal_name: str | None = None
    display_name: str | None = None
    brand_names: list[str] = Field(default_factory=list)
    website: str | None = None
    description: str | None = None
    founded_year: int | None = None
    employee_count: int | None = None
    revenue: str | None = None
    logo_url: str | None = None
    address: Address = Field(default_factory=Address)
    contacts: Contacts = Field(default_factory=Contacts)
    business: Business = Field(default_factory=Business)
    identifiers: Identifiers = Field(default_factory=Identifiers)
    certifications: list[str] = Field(default_factory=list)
    memberships: list[str] = Field(default_factory=list)
    events: list[str] = Field(default_factory=list)
    tier_level: int | None = None
    association: Association = Field(default_factory=Association)


class Notice(Base):
    tender_title: str | None = None
    buyer_name: str | None = None
    reference_no: str | None = None
    published_at: str | None = None
    deadline_at: str | None = None
    bid_open_at: str | None = None
    category: str | None = None
    budget: str | None = None
    currency: str | None = None
    delivery_place: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    documents: list[str] = Field(default_factory=list)
    qualification_requirements: list[str] = Field(default_factory=list)
    summary: str | None = None


class Exhibitor(Base):
    show_name: str | None = None
    show_dates: str | None = None
    booth: str | None = None
    hall: str | None = None
    country: str | None = None
    brands: list[str] = Field(default_factory=list)
    product_categories: list[str] = Field(default_factory=list)
    website: str | None = None


class Show(Base):
    name: str | None = None
    dates: str | None = None
    venue: str | None = None
    website: str | None = None
    organizer: str | None = None


class ItemDocument(Base):
    index: int
    company: Company | None = None
    exhibitor: Exhibitor | None = None
    evidence: dict[str, FieldEvidence] = Field(default_factory=dict)
    quality: QualityReport | None = None


class TemplateRef(Base):
    id: str
    version: str
    kind: str
    title: str
    mode: Literal["single", "list"] = "single"


class CompanyDocument(Base):
    schema_version: str = "1.0.0"
    engine_version: str = "1.0.0"
    source: dict[str, Any] = Field(default_factory=dict)
    template: TemplateRef
    locale: dict[str, Any] = Field(default_factory=dict)
    company: Company | None = None
    notice: Notice | None = None
    exhibitor: Exhibitor | None = None
    show: Show | None = None
    items: list[ItemDocument] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
    evidence: dict[str, FieldEvidence] = Field(default_factory=dict)
    quality: QualityReport | None = None

    def to_dict(self, *, include_evidence: bool = True, include_quality: bool = True) -> dict[str, Any]:
        payload = self.model_dump(exclude_none=True)
        if not include_evidence:
            payload.pop("evidence", None)
            for item in payload.get("items", []):
                item.pop("evidence", None)
        if not include_quality:
            payload.pop("quality", None)
            for item in payload.get("items", []):
                item.pop("quality", None)
        return payload

    def to_json(self, *, indent: int = 2, include_evidence: bool = True) -> str:
        return json.dumps(
            self.to_dict(include_evidence=include_evidence),
            ensure_ascii=False,
            indent=indent,
        )


_MODELS: dict[str, type[BaseModel]] = {
    "company": Company,
    "notice": Notice,
    "exhibitor": Exhibitor,
    "show": Show,
}


def _unflatten(flat: dict[str, Any]) -> dict[str, Any]:
    nested: dict[str, Any] = {}
    for key, value in flat.items():
        parts = key.split(".")
        cursor = nested
        for part in parts[:-1]:
            existing = cursor.get(part)
            if not isinstance(existing, dict):
                existing = {}
                cursor[part] = existing
            cursor = existing
        cursor[parts[-1]] = value
    return nested


def section_payloads(values: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Split flat dotted values into ``{section: {relative.dotted: value}}``."""
    sections: dict[str, dict[str, Any]] = {}
    for key, value in values.items():
        if key.startswith("extra."):
            continue
        section, _, rest = key.partition(".")
        sections.setdefault(section, {})[rest] = value
    return sections


def build_section(section: str, values: dict[str, Any]) -> BaseModel | None:
    model = _MODELS.get(section)
    if model is None or not values:
        return None
    return model.model_validate(_unflatten(values))


def build_document(result: Any, *, schema_version: str = "1.0.0", engine_version: str = "1.0.0") -> CompanyDocument:
    """Assemble the public JSON from an extraction result."""
    config = result.template
    sections = section_payloads(result.values)
    built = {name: build_section(name, payload) for name, payload in sections.items()}

    extra: dict[str, Any] = {}
    for key, value in result.values.items():
        if key.startswith("extra."):
            extra[key[len("extra."):]] = value

    items: list[ItemDocument] = []
    for item in process_items(result):
        item_sections = section_payloads(item.values)
        items.append(
            ItemDocument(
                index=item.index,
                company=build_section("company", item_sections.get("company", {})),  # type: ignore[arg-type]
                exhibitor=build_section("exhibitor", item_sections.get("exhibitor", {})),  # type: ignore[arg-type]
                evidence=item.evidence,
                quality=item.quality,
            )
        )

    return CompanyDocument(
        schema_version=schema_version,
        engine_version=engine_version,
        source=result.document.source.as_dict(),
        template=TemplateRef(
            id=config.template.id,
            version=config.template.version,
            kind=config.template.kind,
            title=config.template.title,
            mode=config.output.mode,
        ),
        locale=result.locale.as_dict(),
        company=built.get("company"),  # type: ignore[arg-type]
        notice=built.get("notice"),  # type: ignore[arg-type]
        exhibitor=built.get("exhibitor"),  # type: ignore[arg-type]
        show=built.get("show"),  # type: ignore[arg-type]
        items=items,
        extra=extra,
        evidence=result.evidence,
        quality=result.quality,
    )


def process_items(result: Any) -> list[Any]:
    return list(getattr(result, "items", []) or [])
