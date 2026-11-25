"""The canonical company contract.

Templates may only write to the paths declared here (plus ``extra.*`` for
template-specific facts). That single rule keeps ten very different industries
converging on one JSON shape, and stops a typo from silently creating a new
field that no downstream consumer knows about.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Section = Literal["company", "notice", "exhibitor", "show"]


@dataclass(frozen=True)
class CanonicalPath:
    path: str
    kind: str          # string | url | email | phone | date | datetime | integer | number | boolean | list[...]
    section: Section
    description: str


PATHS: tuple[CanonicalPath, ...] = (
    # --- identity ---------------------------------------------------------
    CanonicalPath("company.legal_name", "string", "company", "Registered legal name"),
    CanonicalPath("company.display_name", "string", "company", "Trading or brand name shown on the page"),
    CanonicalPath("company.brand_names", "list[string]", "company", "Brands the company owns or sells"),
    CanonicalPath("company.website", "url", "company", "Primary website"),
    CanonicalPath("company.description", "string", "company", "One-paragraph company description"),
    CanonicalPath("company.founded_year", "integer", "company", "Year of foundation"),
    CanonicalPath("company.employee_count", "integer", "company", "Headcount"),
    CanonicalPath("company.revenue", "string", "company", "Revenue as displayed, plus currency/scale"),
    CanonicalPath("company.logo_url", "url", "company", "Logo image URL"),
    # --- address ----------------------------------------------------------
    CanonicalPath("company.address.street", "string", "company", "Street and number"),
    CanonicalPath("company.address.city", "string", "company", "City"),
    CanonicalPath("company.address.region", "string", "company", "State / province / region"),
    CanonicalPath("company.address.postal_code", "string", "company", "Postal code"),
    CanonicalPath("company.address.country", "string", "company", "ISO 3166-1 alpha-2 country code"),
    # --- contacts ---------------------------------------------------------
    CanonicalPath("company.contacts.general_email", "email", "company", "General contact email"),
    CanonicalPath("company.contacts.general_phone", "phone", "company", "General contact phone"),
    CanonicalPath("company.contacts.fax", "phone", "company", "Fax"),
    CanonicalPath("company.contacts.press_email", "email", "company", "Press / media email"),
    CanonicalPath("company.contacts.sales_email", "email", "company", "Sales email"),
    CanonicalPath("company.contacts.hr_email", "email", "company", "HR / careers email"),
    CanonicalPath("company.contacts.procurement_email", "email", "company", "Procurement / purchasing email"),
    CanonicalPath("company.contacts.procurement_phone", "phone", "company", "Procurement phone"),
    # --- business ---------------------------------------------------------
    CanonicalPath("company.business.segments", "list[string]", "company", "Business segments"),
    CanonicalPath("company.business.products", "list[string]", "company", "Product lines"),
    CanonicalPath("company.business.oem_customers", "list[string]", "company", "OEM customers served"),
    CanonicalPath("company.business.vehicle_types", "list[string]", "company", "Vehicle categories built"),
    CanonicalPath("company.business.parts_categories", "list[string]", "company", "Component categories"),
    CanonicalPath("company.business.materials", "list[string]", "company", "Materials processed"),
    CanonicalPath("company.business.manufacturing_processes", "list[string]", "company", "Manufacturing processes"),
    CanonicalPath("company.business.industries_served", "list[string]", "company", "Industries served"),
    CanonicalPath("company.business.service_regions", "list[string]", "company", "Regions served"),
    CanonicalPath("company.business.channel_types", "list[string]", "company", "Sales channel roles (dealer, distributor, ...)"),
    # --- registry ---------------------------------------------------------
    CanonicalPath("company.identifiers.ticker", "string", "company", "Stock ticker"),
    CanonicalPath("company.identifiers.stock_exchange", "string", "company", "Stock exchange"),
    CanonicalPath("company.identifiers.duns", "string", "company", "DUNS number"),
    CanonicalPath("company.identifiers.vat", "string", "company", "VAT / USt-IdNr"),
    CanonicalPath("company.identifiers.lei", "string", "company", "Legal Entity Identifier"),
    CanonicalPath("company.identifiers.registration_number", "string", "company", "Commercial register number"),
    CanonicalPath("company.certifications", "list[string]", "company", "Quality / management certifications"),
    CanonicalPath("company.memberships", "list[string]", "company", "Associations the company belongs to"),
    CanonicalPath("company.events", "list[string]", "company", "Trade fairs the company attends"),
    CanonicalPath("company.tier_level", "integer", "company", "Automotive supply tier"),
    # --- association ------------------------------------------------------
    CanonicalPath("company.association.member_count", "integer", "company", "Number of member companies"),
    CanonicalPath("company.association.scope", "string", "company", "Geographic or sector scope"),
    CanonicalPath("company.association.member_types", "list[string]", "company", "Kinds of members"),
    CanonicalPath("company.association.services", "list[string]", "company", "Services offered to members"),
    # --- procurement notice ----------------------------------------------
    CanonicalPath("notice.tender_title", "string", "notice", "Tender / notice title"),
    CanonicalPath("notice.buyer_name", "string", "notice", "Buying organisation"),
    CanonicalPath("notice.reference_no", "string", "notice", "Tender reference number"),
    CanonicalPath("notice.published_at", "date", "notice", "Publication date"),
    CanonicalPath("notice.deadline_at", "datetime", "notice", "Bid submission deadline"),
    CanonicalPath("notice.bid_open_at", "datetime", "notice", "Bid opening time"),
    CanonicalPath("notice.category", "string", "notice", "Procurement category"),
    CanonicalPath("notice.budget", "string", "notice", "Budget or estimated value"),
    CanonicalPath("notice.currency", "string", "notice", "Budget currency"),
    CanonicalPath("notice.delivery_place", "string", "notice", "Delivery / performance place"),
    CanonicalPath("notice.contact_name", "string", "notice", "Contact person"),
    CanonicalPath("notice.contact_phone", "phone", "notice", "Contact phone"),
    CanonicalPath("notice.contact_email", "email", "notice", "Contact email"),
    CanonicalPath("notice.documents", "list[url]", "notice", "Attached tender documents"),
    CanonicalPath("notice.qualification_requirements", "list[string]", "notice", "Bidder qualification requirements"),
    CanonicalPath("notice.summary", "string", "notice", "Scope summary"),
    # --- exhibitor directory ---------------------------------------------
    CanonicalPath("exhibitor.show_name", "string", "exhibitor", "Trade fair name"),
    CanonicalPath("exhibitor.show_dates", "string", "exhibitor", "Trade fair dates"),
    CanonicalPath("exhibitor.booth", "string", "exhibitor", "Booth / stand number"),
    CanonicalPath("exhibitor.hall", "string", "exhibitor", "Hall"),
    CanonicalPath("exhibitor.country", "string", "exhibitor", "Exhibitor country (ISO alpha-2)"),
    CanonicalPath("exhibitor.brands", "list[string]", "exhibitor", "Brands shown at the fair"),
    CanonicalPath("exhibitor.product_categories", "list[string]", "exhibitor", "Exhibitor product groups"),
    CanonicalPath("exhibitor.website", "url", "exhibitor", "Exhibitor website"),
    # --- directory-level show metadata ------------------------------------
    CanonicalPath("show.name", "string", "show", "Directory's trade fair name"),
    CanonicalPath("show.dates", "string", "show", "Directory's trade fair dates"),
    CanonicalPath("show.venue", "string", "show", "Venue"),
    CanonicalPath("show.website", "url", "show", "Trade fair website"),
    CanonicalPath("show.organizer", "string", "show", "Organiser"),
)

PATH_INDEX: dict[str, CanonicalPath] = {item.path: item for item in PATHS}


def is_canonical(path: str) -> bool:
    return path in PATH_INDEX or path.startswith("extra.")


def canonical_type(path: str) -> str | None:
    item = PATH_INDEX.get(path)
    return item.kind if item else None


def paths_for_section(section: str) -> list[CanonicalPath]:
    return [item for item in PATHS if item.section == section]
