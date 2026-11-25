"""Render synthetic HTML for every benchmark sample.

Two variants per sample:

``classic``
    Semantic class names, a fact table, JSON-LD present for most kinds and
    microdata on the address and contacts.

``revamp``
    Hashed class names, extra wrappers, facts moved into ``<dl>``/spec grids,
    JSON-LD removed and sections reordered — the kind of change a CMS migration
    or a theme redesign produces. Templates must survive on labels, microdata
    and semantic tags rather than on the CSS classes they were written against.

Both variants share the same *content*, so the ground truth is identical and
the only variable is presentation. Decoys (an agency address in the footer, a
cookie banner, a sidebar) are present in both.
"""

from __future__ import annotations

import html
import json
from typing import Any

CLASSIC = {
    "shell": "page",
    "header": "site-header",
    "nav": "main-nav",
    "hero": "hero",
    "h1": "company-name",
    "tagline": "tagline",
    "facts": "fact-table",
    "section": "section",
    "card": "product-card",
    "cards": "product-grid",
    "contact": "contact-block",
    "footer": "site-footer",
    "aside": "related",
    "list": "item-list",
    "dates": "show-dates",
    "qualification": "qualification-list",
    "attachments": "attachments",
}

REVAMP = {
    "shell": "c7f1",
    "header": "c7f2",
    "nav": "c7f3",
    "hero": "c7f4",
    "h1": "c7f5",
    "tagline": "c7f6",
    "facts": "c7f7",
    "section": "c7f8",
    "card": "c7f9",
    "cards": "c7fa",
    "contact": "c7fb",
    "footer": "c7fc",
    "aside": "c7fd",
    "list": "c7fe",
    "dates": "c7ff",
    "qualification": "d1a0",
    "attachments": "d1a1",
}

LANG_TAGS = {"en": "en", "zh": "zh-CN", "de": "de-DE"}

LABELS: dict[str, dict[str, str]] = {
    "en": {
        "founded": "Founded",
        "employees": "Employees",
        "hq": "Headquarters",
        "address": "Address",
        "email": "Email",
        "phone": "Phone",
        "brands": "Brands",
        "certifications": "Certifications",
        "segments": "Business segments",
        "products": "Products",
        "industries": "Industries served",
        "processes": "Manufacturing processes",
        "materials": "Materials",
        "parts": "Product groups",
        "oem_customers": "OEM customers",
        "vehicle_types": "Vehicle types",
        "ticker": "Ticker",
        "exchange": "Stock exchange",
        "vat": "VAT ID",
        "member_count": "Members",
        "scope": "Scope",
        "member_types": "Member types",
        "services": "Services",
        "events": "Events",
        "sales_email": "Sales",
        "service_regions": "Service area",
        "show_dates": "Dates",
        "venue": "Venue",
        "organizer": "Organiser",
        "website": "Website",
        "buyer": "Buyer",
        "reference": "Reference",
        "published": "Published",
        "deadline": "Submission deadline",
        "bid_open": "Bid opening",
        "category": "Category",
        "budget": "Budget",
        "delivery": "Delivery place",
        "contact_name": "Contact",
        "contact_phone": "Phone",
        "contact_email": "Email",
        "qualification": "Qualification requirements",
        "attachments": "Attachments",
        "exhibitor": "Exhibitor",
        "booth": "Booth",
        "hall": "Hall",
        "country": "Country",
        "product_groups": "Products",
    },
    "zh": {
        "founded": "成立时间",
        "employees": "员工人数",
        "hq": "总部",
        "address": "地址",
        "email": "电子邮箱",
        "phone": "联系电话",
        "brands": "品牌",
        "certifications": "认证",
        "segments": "业务板块",
        "products": "产品",
        "industries": "服务行业",
        "processes": "工艺",
        "materials": "材料",
        "parts": "产品类别",
        "oem_customers": "主机厂客户",
        "vehicle_types": "车型",
        "ticker": "股票代码",
        "exchange": "上市地点",
        "vat": "税号",
        "member_count": "会员单位",
        "scope": "协会范围",
        "member_types": "会员类型",
        "services": "服务内容",
        "events": "活动",
        "sales_email": "销售邮箱",
        "service_regions": "服务区域",
        "show_dates": "展会时间",
        "venue": "展馆",
        "organizer": "主办方",
        "website": "官网",
        "buyer": "招标人",
        "reference": "项目编号",
        "published": "发布日期",
        "deadline": "投标截止时间",
        "bid_open": "开标时间",
        "category": "采购类别",
        "budget": "预算金额",
        "delivery": "交付地点",
        "contact_name": "联系人",
        "contact_phone": "联系电话",
        "contact_email": "邮箱",
        "qualification": "资格要求",
        "attachments": "附件",
        "exhibitor": "展商",
        "booth": "展位",
        "hall": "展馆号",
        "country": "国家",
        "product_groups": "产品类别",
    },
    "de": {
        "founded": "Gegründet",
        "employees": "Mitarbeiter",
        "hq": "Sitz",
        "address": "Adresse",
        "email": "E-Mail",
        "phone": "Telefon",
        "brands": "Marken",
        "certifications": "Zertifizierungen",
        "segments": "Geschäftsbereiche",
        "products": "Produkte",
        "industries": "Branchen",
        "processes": "Verfahren",
        "materials": "Werkstoffe",
        "parts": "Produktgruppen",
        "oem_customers": "OEM-Kunden",
        "vehicle_types": "Fahrzeugtypen",
        "ticker": "Börsenkürzel",
        "exchange": "Börse",
        "vat": "USt-IdNr.",
        "member_count": "Mitglieder",
        "scope": "Geltungsbereich",
        "member_types": "Mitgliedsarten",
        "services": "Leistungen",
        "events": "Veranstaltungen",
        "sales_email": "Vertrieb",
        "service_regions": "Servicegebiete",
        "show_dates": "Termin",
        "venue": "Veranstaltungsort",
        "organizer": "Veranstalter",
        "website": "Website",
        "buyer": "Auftraggeber",
        "reference": "Vergabenummer",
        "published": "Veröffentlicht",
        "deadline": "Abgabefrist",
        "bid_open": "Eröffnung",
        "category": "Kategorie",
        "budget": "Budget",
        "delivery": "Lieferort",
        "contact_name": "Ansprechpartner",
        "contact_phone": "Telefon",
        "contact_email": "E-Mail",
        "qualification": "Qualifikation",
        "attachments": "Anlagen",
        "exhibitor": "Aussteller",
        "booth": "Stand",
        "hall": "Halle",
        "country": "Land",
        "product_groups": "Produkte",
    },
}

JSONLD_KINDS = {"generic_corporate", "oem", "tier1", "dealer", "machinery", "association"}

COUNTRY_NAMES = {
    "IT": "Italy",
    "DE": "Germany",
    "FR": "France",
    "JP": "Japan",
    "CN": "China",
    "GB": "United Kingdom",
    "US": "United States",
}


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


class Renderer:
    def __init__(self, sample: dict[str, Any], variant: str = "classic") -> None:
        if variant not in {"classic", "revamp", "terse"}:
            raise ValueError("variant must be 'classic', 'revamp' or 'terse'")
        self.sample = sample
        self.variant = variant
        self.kind = sample["kind"]
        self.locale = sample["locale"]
        self.facts = sample["facts"]
        self.labels = LABELS[self.locale]
        self.classes = CLASSIC if variant == "classic" else REVAMP

    # ------------------------------------------------------------------ helpers
    def c(self, name: str) -> str:
        return self.classes[name]

    def _join(self, values: list[str]) -> str:
        separator = ", " if self.variant == "classic" else " / "
        return separator.join(values)

    def _facts_table(self, items: list[tuple[str, str]]) -> str:
        rows = "".join(
            f"<tr><th>{esc(label)}:</th><td>{esc(value)}</td></tr>" for label, value in items
        )
        return f'<table class="{self.c("facts")}"><tbody>{rows}</tbody></table>'

    def _facts_dl(self, items: list[tuple[str, str]], *, grid_first: int = 2) -> str:
        grid = items[:grid_first]
        rest = items[grid_first:]
        parts: list[str] = []
        if grid:
            rows = "".join(
                f'<div class="g-{index}"><span class="k-{index}">{esc(label)}</span>'
                f'<span class="v-{index}">{esc(value)}</span></div>'
                for index, (label, value) in enumerate(grid)
            )
            parts.append(f'<div class="{self.c("facts")}-grid">{rows}</div>')
        if rest:
            rows = "".join(
                f'<div class="d-{index}"><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>'
                for index, (label, value) in enumerate(rest)
            )
            parts.append(f'<dl class="{self.c("facts")}">{rows}</dl>')
        return "".join(parts)

    def _facts(self, items: list[tuple[str, str]]) -> str:
        if self.variant == "classic":
            return self._facts_table(items)
        return self._facts_dl(items)

    def _jsonld(self) -> str:
        if self.variant != "classic" or self.kind not in JSONLD_KINDS:
            return ""
        f = self.facts
        ld_type = {
            "dealer": "AutoDealer",
            "association": "NGO",
        }.get(self.kind, "Organization")
        node: dict[str, Any] = {
            "@context": "https://schema.org",
            "@type": ld_type,
            "name": f.get("display_name") or f.get("legal_name"),
            "legalName": f.get("legal_name"),
            "url": f.get("website"),
            "description": f.get("description"),
            "email": f.get("email"),
            "telephone": f.get("phone"),
            "foundingDate": str(f.get("founded")) if f.get("founded") else None,
            "address": {
                "@type": "PostalAddress",
                "streetAddress": f.get("street"),
                "addressLocality": f.get("city"),
                "addressCountry": f.get("country"),
            },
            "brand": [{"@type": "Brand", "name": brand} for brand in f.get("brands", [])],
        }
        if f.get("employees"):
            node["numberOfEmployees"] = {
                "@type": "QuantitativeValue",
                "value": f["employees"],
            }
        if self.kind == "association" and f.get("member_count"):
            node["numberOfEmployees"] = {
                "@type": "QuantitativeValue",
                "value": f["employees"],
            }
        payload = json.dumps({k: v for k, v in node.items() if v is not None}, ensure_ascii=False)
        return f'<script type="application/ld+json">{payload}</script>'

    def _head(self, title: str) -> str:
        f = self.facts
        canonical = f.get("website", "")
        return (
            "<!doctype html>\n"
            f'<html lang="{LANG_TAGS[self.locale]}">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{esc(title)}</title>\n"
            f'<meta name="description" content="{esc(f.get("description", ""))}">\n'
            f'<meta property="og:site_name" content="{esc(f.get("display_name", ""))}">\n'
            f'<meta property="og:title" content="{esc(title)}">\n'
            f'<link rel="canonical" href="{esc(canonical)}/">\n'
            f"{self._jsonld()}\n"
            "</head>\n"
        )

    def _nav(self) -> str:
        f = self.facts
        links = [("Home", "/"), ("Products", "/products"), ("News", "/news"), ("Contact", "/contact")]
        anchors = "".join(f'<a href="{href}">{esc(label)}</a>' for label, href in links)
        return (
            f'<header class="{self.c("header")}">'
            f'<a class="logo" href="/">{esc(f.get("display_name", ""))}</a>'
            f'<nav class="{self.c("nav")}">{anchors}</nav></header>\n'
        )

    def _footer(self) -> str:
        f = self.facts
        return (
            f'<footer class="{self.c("footer")}">'
            f'<p class="copyright">© 2026 {esc(f.get("legal_name", ""))} · All rights reserved.</p>'
            '<p class="agency">Website by Sitecraft Web Agency · 12 Agency Road, London · +44 20 7000 0000</p>'
            "</footer>\n"
        )

    def _noise(self) -> str:
        return (
            '<div class="cookie-banner">We use cookies to improve your experience. '
            "<button>Accept</button></div>\n"
            f'<aside class="{self.c("aside")}"><h2>Related</h2>'
            "<ul><li>Sitecraft Web Agency</li><li>Industry news</li></ul></aside>\n"
        )

    def _contact(self) -> str:
        f = self.facts
        email = f.get("email", "")
        phone = f.get("phone", "")
        tel = phone.replace(" ", "")
        address = ", ".join(part for part in (f.get("street"), f.get("city"), f.get("country")) if part)
        heading = {"zh": "联系我们", "de": "Kontakt", "en": "Contact"}[self.locale]
        return (
            f'<section class="{self.c("contact")}">'
            f"<h2>{heading}</h2>"
            f'<p>{esc(self.labels["email"])}: <a href="mailto:{esc(email)}">{esc(email)}</a></p>'
            f'<p>{esc(self.labels["phone"])}: <a href="tel:{esc(tel)}">{esc(phone)}</a></p>'
            f"<address>{esc(address)}</address>"
            "</section>\n"
        )

    def _hero(self, tagline: str) -> str:
        f = self.facts
        return (
            f'<section class="{self.c("hero")}">'
            f'<h1 class="{self.c("h1")}">{esc(f.get("legal_name", ""))}</h1>'
            f'<p class="{self.c("tagline")}">{esc(tagline)}</p>'
            "</section>\n"
        )

    def _section(self, heading: str, inner: str) -> str:
        return f'<section class="{self.c("section")}"><h2>{esc(heading)}</h2>{inner}</section>\n'

    def _product_cards(self, values: list[str]) -> str:
        cards = "".join(
            f'<article class="{self.c("card")}"><h3>{esc(value)}</h3><p>Product information.</p></article>'
            for value in values
        )
        return f'<div class="{self.c("cards")}">{cards}</div>'

    def _paragraphs(self, text: str) -> str:
        return f"<p>{esc(text)}</p><p>{esc(text[:80])}…</p>"

    # -------------------------------------------------------------------- bodies
    def _body_generic(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["employees"], f"{f['employees']:,}"),
            (L["certifications"], self._join(f["certifications"])),
            (L["brands"], self._join(f["brands"])),
            (L["segments"], self._join(f["segments"])),
            (L["products"], self._join(f["products"])),
        ]
        return (
            self._hero("Industrial group")
            + self._section(L["founded"], self._facts(facts))
            + self._section("About us", self._paragraphs(f["description"]))
            + self._contact()
        )

    def _body_oem(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["employees"], f"{f['employees']:,}"),
            (L["brands"], self._join(f["brands"])),
            (L["vehicle_types"], self._join(f["vehicle_types"])),
            (L["exchange"], f["exchange"]),
            (L["ticker"], f["ticker"]),
            (L["products"], self._join(f["products"])),
        ]
        return (
            self._hero("International vehicle manufacturer")
            + self._section(L["vehicle_types"], self._facts(facts))
            + self._section(L["products"], self._product_cards(f["products"]))
            + self._contact()
        )

    def _body_tier1(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["employees"], f"{f['employees']:,}"),
            (L["oem_customers"], self._join(f["oem_customers"])),
            (L["parts"], self._join(f["parts"])),
            (L["materials"], self._join(f["materials"])),
            (L["processes"], self._join(f["processes"])),
            (L["certifications"], self._join(f["certifications"])),
        ]
        return (
            self._hero("Tier 1 automotive supplier")
            + self._section("Company facts", self._facts(facts))
            + self._section("Capabilities", self._paragraphs(f["description"]))
            + self._contact()
        )

    def _body_tier2(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["employees"], f"{f['employees']:,}"),
            (L["parts"], self._join(f["parts"])),
            (L["materials"], self._join(f["materials"])),
            (L["processes"], self._join(f["processes"])),
            (L["certifications"], self._join(f["certifications"])),
        ]
        return (
            self._hero("汽车零部件二级供应商")
            + self._section("企业概况", self._facts(facts))
            + self._section("加工能力", self._paragraphs(f["description"]))
            + self._contact()
        )

    def _body_dealer(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["brands"], self._join(f["brands"])),
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["phone"], f["phone"]),
            (L["sales_email"], f["email"]),
            (L["service_regions"], self._join(f["service_regions"])),
        ]
        logos = "".join(
            f'<li><img src="/logos/{esc(brand.lower())}.svg" alt="{esc(brand)}"></li>'
            for brand in f["brands"]
        )
        return (
            self._hero("Autorisierter BMW und Mini Vertragspartner")
            + self._section(L["brands"], f'<ul class="{self.c("list")}">{logos}</ul>')
            + self._section("Firmendaten", self._facts(facts))
            + self._contact()
        )

    def _body_industrial(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["employees"], f"{f['employees']:,}"),
            (L["industries"], self._join(f["industries"])),
            (L["processes"], self._join(f["processes"])),
            (L["certifications"], self._join(f["certifications"])),
        ]
        products = "".join(f"<li>{esc(value)}</li>" for value in f["products"])
        return (
            self._hero("工业制造企业")
            + self._section("企业概况", self._facts(facts))
            + self._section(L["products"], f'<ul class="{self.c("list")}">{products}</ul>')
            + self._contact()
        )

    def _body_machinery(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["employees"], f"{f['employees']:,}"),
            (L["products"], self._join(f["products"])),
            (L["industries"], self._join(f["industries"])),
            (L["service_regions"], self._join(f["service_regions"])),
            (L["certifications"], self._join(f["certifications"])),
            (L["vat"], f["vat"]),
        ]
        return (
            self._hero("Maschinenbau für die Blechbearbeitung")
            + self._section("Unternehmen", self._facts(facts))
            + self._section(L["products"], self._product_cards(f["products"]))
            + self._contact()
        )

    def _body_association(self) -> str:
        f, L = self.facts, self.labels
        facts = [
            (L["founded"], str(f["founded"])),
            (L["hq"], f["hq"]),
            (L["member_count"], f"{f['member_count']:,}"),
            (L["scope"], f["scope"]),
            (L["member_types"], self._join(f["member_types"])),
            (L["services"], self._join(f["services"])),
            (L["events"], self._join(f["events"])),
        ]
        return (
            self._hero("全国性汽车零部件行业组织")
            + self._section("协会概况", self._facts(facts))
            + self._section("协会简介", self._paragraphs(f["description"]))
            + self._contact()
        )

    def _body_exhibitor(self) -> str:
        f = self.facts
        show = f["show"]
        labels = {
            "en": {"dates": "Dates", "venue": "Venue", "organizer": "Organiser"},
            "zh": {"dates": "展会时间", "venue": "展馆", "organizer": "主办方"},
            "de": {"dates": "Termin", "venue": "Veranstaltungsort", "organizer": "Veranstalter"},
        }[self.locale]
        if self.variant == "classic":
            show_facts = (
                f'<time class="{self.c("dates")}">{esc(show["dates"])}</time>'
                f'<dl class="show-meta"><div><dt>{labels["venue"]}</dt><dd>{esc(show["venue"])}</dd></div>'
                f'<div><dt>{labels["organizer"]}</dt><dd>{esc(show["organizer"])}</dd></div></dl>'
            )
            rows = ""
            for exhibitor in f["exhibitors"]:
                rows += (
                    '<tr class="exhibitor-row">'
                    f'<td>{esc(exhibitor["name"])}</td>'
                    f'<td>{esc(exhibitor["booth"])}</td>'
                    f'<td>{esc(exhibitor["hall"])}</td>'
                    f'<td>{esc(COUNTRY_NAMES.get(exhibitor["country"], exhibitor["country"]))}</td>'
                    f'<td>{esc(", ".join(exhibitor["products"]))}</td>'
                    f'<td><a href="{esc(exhibitor["website"])}">{esc(exhibitor["website"])}</a></td>'
                    "</tr>"
                )
            listing = (
                '<table class="exhibitors"><thead><tr>'
                f'<th>{esc(self.labels["exhibitor"])}</th><th>{esc(self.labels["booth"])}</th>'
                f'<th>{esc(self.labels["hall"])}</th><th>{esc(self.labels["country"])}</th>'
                f'<th>{esc(self.labels["product_groups"])}</th><th>{esc(self.labels["website"])}</th>'
                f"</tr></thead><tbody>{rows}</tbody></table>"
            )
        else:
            show_facts = (
                "<dl class=\"c7f7\">"
                f'<div><dt>{labels["dates"]}</dt><dd>{esc(show["dates"])}</dd></div>'
                f'<div><dt>{labels["venue"]}</dt><dd>{esc(show["venue"])}</dd></div>'
                f'<div><dt>{labels["organizer"]}</dt><dd>{esc(show["organizer"])}</dd></div>'
                "</dl>"
            )
            cards = ""
            for exhibitor in f["exhibitors"]:
                products = ", ".join(exhibitor["products"])
                cards += (
                    f'<article data-exhibitor class="{self.c("card")}">'
                    f"<h3>{esc(exhibitor['name'])}</h3>"
                    f'<dl><div><dt>{esc(self.labels["booth"])}</dt><dd>{esc(exhibitor["booth"])}</dd></div>'
                    f'<div><dt>{esc(self.labels["hall"])}</dt><dd>{esc(exhibitor["hall"])}</dd></div>'
                    f'<div><dt>{esc(self.labels["country"])}</dt><dd>{esc(COUNTRY_NAMES.get(exhibitor["country"], exhibitor["country"]))}</dd></div>'
                    f'<div><dt>{esc(self.labels["product_groups"])}</dt><dd>{esc(products)}</dd></div></dl>'
                    f'<a class="website" href="{esc(exhibitor["website"])}">{esc(exhibitor["website"])}</a>'
                    "</article>"
                )
            listing = f'<div class="{self.c("cards")}">{cards}</div>'
        return (
            f'<section class="{self.c("hero")}"><h1 class="{self.c("h1")}">{esc(show["name"])}</h1>'
            f"{show_facts}</section>\n"
            + self._section("Exhibitors", listing)
        )

    def _body_procurement(self) -> str:
        f, L = self.facts, self.labels
        notice = f["notice"]
        facts = [
            (L["buyer"], f["legal_name"]),
            (L["reference"], notice["reference_no"]),
            (L["published"], "2026年11月18日"),
            (L["deadline"], "2026年12月9日 09:30"),
            (L["bid_open"], "2026年12月9日 09:30"),
            (L["category"], notice["category"]),
            (L["budget"], "1,280万元"),
            (L["delivery"], notice["delivery_place"]),
            (L["contact_name"], notice["contact_name"]),
            (L["contact_phone"], notice["contact_phone"]),
            (L["contact_email"], notice["contact_email"]),
        ]
        attachments = "".join(
            f'<li><a href="{esc(url)}">{esc(url.rsplit("/", 1)[-1])}</a></li>'
            for url in notice["documents"]
        )
        qualification = "".join(f"<li>{esc(item)}</li>" for item in notice["qualification"])
        return (
            f'<article class="{self.c("section")}">'
            f'<h1 class="{self.c("h1")}">{esc(notice["tender_title"])}</h1>'
            f"{self._facts(facts)}"
            f'<h2>{esc(L["qualification"])}</h2><ul class="{self.c("qualification")}">{qualification}</ul>'
            f'<h2>{esc(L["attachments"])}</h2><ul class="{self.c("attachments")}">{attachments}</ul>'
            "</article>\n"
        )

    # ------------------------------------------------------------- terse variant
    def _terse_prose(self) -> str:
        """Facts as running text, with no labels, table or microdata at all.

        This is the held-out stress variant: it exercises prose regex strategies
        and semantic fallbacks instead of label mining, and it is expected to
        score lower than the labelled variants.
        """
        f = self.facts
        if self.locale == "zh":
            if self.kind == "oem":
                return (
                    f"{f['legal_name']}是一家整车制造企业，成立于{f['founded']}年，总部位于{f['hq']}，"
                    f"员工约{f['employees']}人。公司旗下品牌包括{self._join(f['brands'])}，"
                    f"车型覆盖{self._join(f['vehicle_types'])}，股票代码{f['ticker']}，于{f['exchange']}上市。"
                )
            if self.kind == "tier2":
                return (
                    f"{f['legal_name']}成立于{f['founded']}年，总部位于{f['hq']}，是一家汽车零部件二级供应商，"
                    f"现有员工{f['employees']}人。公司加工{self._join(f['materials'])}，"
                    f"主要工艺包括{self._join(f['processes'])}，产品包括{self._join(f['parts'])}，"
                    f"已通过{self._join(f['certifications'])}认证。"
                )
            if self.kind == "industrial_manufacturing":
                return (
                    f"{f['legal_name']}成立于{f['founded']}年，总部位于{f['hq']}，现有员工{f['employees']}人。"
                    f"公司服务于{self._join(f['industries'])}，主要工艺包括{self._join(f['processes'])}，"
                    f"已通过{self._join(f['certifications'])}认证。"
                )
            if self.kind == "association":
                return (
                    f"{f['legal_name']}成立于{f['founded']}年，是由{self._join(f['member_types'])}组成的全国性行业组织，"
                    f"现有会员单位{f['member_count']:,}家，服务范围覆盖{f['scope']}。"
                    f"协会提供{self._join(f['services'])}等服务。"
                )
            return (
                f"{f['legal_name']}成立于{f['founded']}年，总部位于{f['hq']}，现有员工{f['employees']}人。"
                f"公司业务涵盖{self._join(f['segments'])}，主要产品包括{self._join(f['products'])}，"
                f"旗下品牌有{self._join(f['brands'])}，已通过{self._join(f['certifications'])}认证。"
            )

        if self.locale == "de":
            if self.kind == "dealer":
                return (
                    f"{f['legal_name']} ist ein autorisierter Vertragspartner für "
                    f"{self._join(f['brands'])} in {f['hq']}. Das Autohaus wurde {f['founded']} gegründet "
                    f"und betreut die Region {self._join(f['service_regions'])}."
                )
            if self.kind == "machinery":
                return (
                    f"{f['legal_name']} wurde {f['founded']} gegründet und hat den Sitz in {f['hq']}. "
                    f"Das Unternehmen beschäftigt {f['employees']} Mitarbeiter und fertigt "
                    f"{self._join(f['products'])} für {self._join(f['industries'])}. "
                    f"Zertifizierungen: {self._join(f['certifications'])}."
                )
            if self.kind == "oem":
                return (
                    f"{f['legal_name']} ist ein internationaler Fahrzeughersteller, gegründet {f['founded']}. "
                    f"Mit Sitz in {f['hq']} beschäftigt das Unternehmen {f['employees']:,} Mitarbeiter und "
                    f"fertigt {self._join(f['vehicle_types'])} unter den Marken {self._join(f['brands'])}. "
                    f"Die Aktie wird als {f['ticker']} an der {f['exchange']} gehandelt."
                )
            return (
                f"{f['legal_name']} wurde {f['founded']} gegründet und hat den Sitz in {f['hq']}. "
                f"Das Unternehmen beschäftigt {f['employees']} Mitarbeiter und ist in den Bereichen "
                f"{self._join(f.get('segments', []))} tätig."
            )

        if self.kind == "oem":
            return (
                f"{f['legal_name']} is an international vehicle manufacturer founded in {f['founded']}. "
                f"Headquartered in {f['hq']}, it employs {f['employees']:,} people and builds "
                f"{self._join(f['vehicle_types'])} under the brands {self._join(f['brands'])}. "
                f"Its shares trade as {f['ticker']} on {f['exchange']}."
            )
        if self.kind in {"tier1", "tier2"}:
            return (
                f"{f['legal_name']} is an automotive supplier founded in {f['founded']} and headquartered "
                f"in {f['hq']}. It supplies {self._join(f['oem_customers'])} with "
                f"{self._join(f['parts'])}; materials include {self._join(f['materials'])} and processes "
                f"include {self._join(f['processes'])}. Certifications: {self._join(f['certifications'])}."
            )
        if self.kind == "dealer":
            return (
                f"{f['legal_name']} is an authorised dealer for {self._join(f['brands'])} in {f['hq']}. "
                f"The dealership was founded in {f['founded']} and serves {self._join(f['service_regions'])}."
            )
        if self.kind == "industrial_manufacturing":
            return (
                f"{f['legal_name']} is an industrial manufacturing company founded in {f['founded']} and "
                f"headquartered in {f['hq']}. It employs {f['employees']:,} people and serves "
                f"{self._join(f['industries'])}. Processes include {self._join(f['processes'])}; "
                f"certifications include {self._join(f['certifications'])}."
            )
        if self.kind == "machinery":
            return (
                f"{f['legal_name']} was founded in {f['founded']} and is headquartered in {f['hq']}. "
                f"It employs {f['employees']:,} people and builds {self._join(f['products'])} for "
                f"{self._join(f['industries'])}."
            )
        if self.kind == "association":
            return (
                f"{f['legal_name']} is an industry association founded in {f['founded']} and based in "
                f"{f['hq']}. It represents {f['member_count']:,} member companies across {f['scope']} "
                f"and provides {self._join(f['services'])}."
            )
        return (
            f"{f['legal_name']} was founded in {f['founded']} and is headquartered in {f['hq']}. "
            f"The group employs {f['employees']:,} people and holds {self._join(f['certifications'])}. "
            f"Its brands include {self._join(f['brands'])}, and its main product lines are "
            f"{self._join(f['products'])}."
        )

    def _body_terse(self) -> str:
        f = self.facts
        if self.kind == "exhibitor_directory":
            show = f["show"]
            cards = ""
            for exhibitor in f["exhibitors"]:
                country = COUNTRY_NAMES.get(exhibitor["country"], exhibitor["country"])
                cards += (
                    f'<article data-exhibitor><h3>{esc(exhibitor["name"])}</h3>'
                    f'<p>Booth {esc(exhibitor["booth"])} · Hall {esc(exhibitor["hall"])} · {esc(country)} · '
                    f'{esc(", ".join(exhibitor["products"]))}</p>'
                    f'<a class="website" href="{esc(exhibitor["website"])}">{esc(exhibitor["website"])}</a>'
                    "</article>"
                )
            return (
                f'<section><h1>{esc(show["name"])}</h1>'
                f'<p>{esc(show["dates"])} · {esc(show["venue"])} · organised by {esc(show["organizer"])}</p>'
                f"</section>{cards}"
            )
        return (
            self._hero("Company profile")
            + self._section("About", f"<p>{esc(self._terse_prose())}</p>")
            + self._contact()
        )

    def render(self) -> str:
        f = self.facts
        title_map = {
            "generic_corporate": f"{f.get('display_name')} — Company profile",
            "oem": f"{f.get('display_name')} — Vehicles",
            "tier1": f"{f.get('display_name')} — Tier 1 supplier",
            "tier2": f"{f.get('display_name')} — Precision components",
            "dealer": f"{f.get('display_name')} — Authorised dealer",
            "industrial_manufacturing": f"{f.get('display_name')} — Manufacturing",
            "machinery": f"{f.get('display_name')} — Machines",
            "association": f"{f.get('display_name')} — Association",
            "exhibitor_directory": f.get("show", {}).get("name", "Exhibitors"),
            "procurement_notice": f.get("notice", {}).get("tender_title", "Tender"),
        }
        body = {
            "generic_corporate": self._body_generic,
            "oem": self._body_oem,
            "tier1": self._body_tier1,
            "tier2": self._body_tier2,
            "dealer": self._body_dealer,
            "industrial_manufacturing": self._body_industrial,
            "machinery": self._body_machinery,
            "association": self._body_association,
            "exhibitor_directory": self._body_exhibitor,
            "procurement_notice": self._body_procurement,
        }[self.kind]

        content = self._body_terse() if self.variant == "terse" else body()
        if self.variant == "revamp":
            # Reorder: contact before the facts, and wrap everything twice.
            content = content.replace(self._contact(), "", 1)
            content = (
                f'<div class="w-1"><div class="w-2">{self._contact()}{content}</div></div>'
            )
        return (
            self._head(title_map[self.kind])
            + f'<body>\n{self._nav()}<main class="{self.c("shell")}">\n'
            + self._noise()
            + content
            + "</main>\n"
            + self._footer()
            + "</body>\n</html>\n"
        )


def render(sample: dict[str, Any], variant: str = "classic") -> str:
    return Renderer(sample, variant).render()
