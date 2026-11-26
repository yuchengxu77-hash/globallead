"""Industry applications and conservative screening of search metadata."""
import re
from urllib.parse import urlsplit

from .automotive_knowledge import load, normalize

# Application vocabulary describes the downstream system and its purchasing organization.
APPLICATIONS = (
    ("vehicle_seating", "汽车座椅系统", "Vehicle seating systems",
     ("seat systems", "complete seats", "seat assembly", "Sitzsysteme", "Komplettsitze", "Fahrzeugsitze",
      "systèmes de sièges automobiles", "sistemas de asientos", "自動車用シートシステム", "car seats", "automotive seating")),
    ("vehicle_body", "车身与底盘系统", "Vehicle body and chassis systems",
     ("body in white", "body structures", "chassis systems", "Karosseriebau", "Rohkarosserie", "Fahrwerksysteme",
      "caisse en blanc", "carrocería en blanco", "ホワイトボディ", "body shop", "BIW assembly", "Fahrzeugkarosserien")),
    ("vacuum_handling", "真空搬运与气力输送", "Vacuum handling and pneumatic conveying",
     ("vacuum lifting systems", "pneumatic conveying systems", "Vakuumhebegeräte", "pneumatische Förderung",
      "transport pneumatique", "transporte neumático", "空気輸送", "vacuum conveying system", "vacuum pressure conveying system")),
    ("aeration", "水处理曝气", "Wastewater aeration",
     ("wastewater aeration systems", "wastewater treatment equipment", "Abwasserbelüftung", "Abwassertechnik",
      "aération des eaux usées", "aireación de aguas residuales", "排水曝気")),
)
PROFILES = (
    ((0,), "TIER-1", "seat system manufacturer", "Sitzsystem Zulieferer"),
    ((1,), "TIER-1", "body and chassis module manufacturer", "Karosserie Fahrwerk Systemlieferant"),
    ((1,), "TIER-OEM", "vehicle assembly plant", "Fahrzeugwerk Karosseriebau"),
    ((2, 3), "TIER-0.5", "equipment system integrator", "Anlagenbauer Systemintegrator"),
)
MARKET_LANGUAGES = {
    **dict.fromkeys(("de", "germany", "deutschland", "德国", "at", "austria"), "de"),
    **dict.fromkeys(("fr", "france", "法国"), "fr"),
    **dict.fromkeys(("es", "spain", "españa", "西班牙"), "es"),
    **dict.fromkeys(("jp", "japan", "日本"), "ja"),
}
# Term indices correspond to each application's vocabulary above.
APPLICATION_LOCALES = (
    {"de": (3, 4), "fr": (6,), "es": (7,), "ja": (8,)},
    {"de": (3, 4), "fr": (6,), "es": (7,), "ja": (8,)},
    {"de": (2, 3), "fr": (4,), "es": (5,), "ja": (6,)},
    {"de": (2, 3), "fr": (4,), "es": (5,), "ja": (6,)},
)
QUERY_LANGUAGE = {
    "de": ("Lieferantenportal", "Hersteller Standorte", "Ausschreibung"),
    "fr": ("portail fournisseurs", "fabricant sites", "appel d’offres"),
    "es": ("portal de proveedores", "fabricante plantas", "licitación"),
    "ja": ("サプライヤーポータル", "メーカー 拠点", "調達"),
    "en": ("supplier portal", "manufacturer locations", "procurement"),
}

REPORT = re.compile(r"market (?:size|share|research|report|forecast)|marktbericht|市场规模|市场报告", re.I)
DIRECTORY = re.compile(r"business directory|supplier directory|company directory|firmenverzeichnis|企业名录|"
                       r"(?:top|list of) [0-9]+ .{0,65}(?:manufacturers|suppliers)|companies suppliers", re.I)
MEDIA = re.compile(r"news agency|investment(?:s)? & news|媒体报道", re.I)
SALES = re.compile(r"\b(?:we manufacture|we produce|we supply|our range of|buy online|online shop)\b|"
                   r"zum Verkauf|for sale|gebraucht(?:e[rs]?)?|used equipment|venta de segunda mano|中古|二手|wird verkauft|"
                   r"wir (?:fertigen|produzieren|liefern)|我们生产|专注于.{0,45}(?:研发制造|研发与制造)|领先供应商", re.I)
BUYING = re.compile(r"seeking suppliers|request for quotation|supplier tender|Lieferantensuche|Ausschreibung|采购招标", re.I)
NON_COMPANY_HOSTS = {
    "168report.com": "market_report", "globalinforesearch.com.cn": "market_report",
    "qyresearch.co.jp": "market_report", "marketresearch.com": "market_report",
    "industrystock.cn": "directory", "importgenius.com": "directory",
    "mp.weixin.qq.com": "media", "i.gasgoo.com": "media", "ted.europa.eu": "procurement_notice",
    "marklines.com": "directory", "app.implisense.com": "directory", "cphi-online.com": "directory",
    "firmendata.com": "directory", "ensun.io": "directory", "bulkinside.com": "media",
    "autocarpro.in": "media", "amz-sachsen.de": "directory", "foundrylexicon.com": "directory", "portal-nord.de": "directory",
}


def profile(index):
    applications, tier, english_role, german_role = PROFILES[index]
    supply_tier = next(item for item in load("supply_chain")["tiers"] if item["id"] == tier)
    return [(APPLICATIONS[item], APPLICATION_LOCALES[item]) for item in applications], german_role, english_role, supply_tier


def observed_company_brand(domain, source):
    """Extract an explicitly named subject on an About page with a corroborating host label."""
    address = urlsplit(source["url"])
    path = address.path.casefold()
    about = any(re.search(r"\b(?:about|company|unternehmen|corporate|impressum)\b", value, re.I)
                for value in (path, source["title"]))
    if not about:
        return None
    # The title or snippet must spell the name. The hostname can only corroborate it.
    labels = {label for label in re.findall(r"[a-z0-9]+", domain.casefold()) if len(label) >= 4}
    words = {"company", "group", "automotive", "about", "engineering", "systems", "industrial"}
    lead = re.compile(r"(?:^|\n)\s*#*\s*([\w&.-]+(?:\s+[\w&.-]+){0,4}?)\s+"
                      r"(?:has been|is (?:a|an|the)|develops|manufactures|designs|produces|ist|entwickelt|fertigt)\b")
    for match in lead.finditer(source["snippet"]):
        name = " ".join(match[1].split())
        name_tokens = set(normalize(name).split())
        if (name[0].isupper() and name_tokens & (labels - words)
                and not name_tokens & {"our", "the", "since", "we", "wir", "unsere"}):
            return name
    return None


def source_kind(domain, source, identity, product_hit):
    host = domain.removeprefix("www.").casefold()
    if host in NON_COMPANY_HOSTS:
        return NON_COMPANY_HOSTS[host]
    text = source["title"] + " " + source["snippet"]
    for pattern, label in ((REPORT, "market_report"), (DIRECTORY, "directory"), (MEDIA, "media")):
        if pattern.search(text):
            return label
    if product_hit and SALES.search(normalize(text)):
        return "supplier_page"
    return "possible_official_site" if identity else "unresolved"


def assess(domain, sources, profile_index, *, identity_for, matches, terms):
    applications = [item for item, _ in profile(profile_index)[0]] if profile_index is not None else []
    observations, names, app_hits = [], set(), {}
    has_supplier, has_purchase, direct_match = False, False, False
    for source in sources:
        text = source["title"] + " " + source["snippet"]
        product_hit = matches(text, terms)
        identity = identity_for(domain, [source]) or observed_company_brand(domain, source)
        kind = source_kind(domain, source, identity, product_hit)
        if kind in {"possible_official_site", "supplier_page"} and identity:
            names.add(identity)
        application_ids = [item[0] for item in applications if matches(text, item[3])]
        if kind == "possible_official_site" and identity:
            app_hits.update({item[0]: item[1] for item in applications if item[0] in application_ids})
            direct_match |= product_hit
            has_purchase |= product_hit and bool(BUYING.search(text))
        has_supplier |= kind == "supplier_page"
        observations.append({"url": source["url"], "source_kind": kind, "product_mention": product_hit,
                             "application_mentions": application_ids, "identity_title": (
                                 identity if kind in {"possible_official_site", "supplier_page"} else None)})
    name = next(iter(names)) if len(names) == 1 else None
    if name and app_hits and not has_supplier:
        category, confidence, reason = "high_potential", "medium", "企业名称与域名初步匹配，摘要描述相关下游系统。"
    elif name and has_supplier and not app_hits and not has_purchase:
        category, confidence, reason = "competitor", "medium", "摘要显示同类产品供应活动，竞争关系待复核。"
    elif observations and all(row["source_kind"] in {"market_report", "directory", "media"} for row in observations):
        category, confidence, reason = "unrelated", "medium", "该来源属于第三方内容，摘要未建立采购企业身份。"
    else:
        category, confidence, reason = "needs_validation", "low", (
            "摘要提到采购活动，需核验主体及采购范围。" if has_purchase else "现有摘要不足以建立独立企业身份和下游应用。")
    return {"company_name": name, "observations": observations, "inference": {
        "classification": category, "confidence": confidence, "reason": reason,
        "applications": list(app_hits.values()), "direct_product_match": direct_match,
        "purchase_potential": "possible" if category == "high_potential" else "unconfirmed",
    }}
