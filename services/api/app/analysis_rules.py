import re
import unicodedata
from collections import defaultdict

RULE_VERSION = "lead-score-1"
WEIGHTS = {"product": 35, "buyer_type": 25, "market": 15, "evidence": 15, "procurement": 10}
LOW_EVIDENCE_CAP = 45
TYPES = {
    "manufacturer": r"\bmanufactur(?:e|es|er|ers|ing)\b|\bherstell\w*|制造|\bfabric(?:a|ante)\w*",
    "distributor": r"\bdistribut(?:e|es|or|ors|ing)\b|\bvertrieb\w*|分销|\bdistribuidor\w*",
    "importer": r"\bimport(?:s|er|ers|ing)\b|\bimportier\w*|进口|\bimportador\w*",
    "wholesaler": r"\bwholesal(?:e|es|er|ers|ing)\b|\bgroßhandel\w*|批发|\bmayorista\w*",
    "retailer": r"\bretail(?:er|ers|s|ing)\b|\beinzelhandel\w*|零售|\bminorista\w*",
    "service_provider": r"\b(?:provides? .{0,30}services?|services? provider)\b|服务提供|\bdienstleister\w*",
    "trading_company": r"\btrading compan(?:y|ies)\b|贸易公司|\bhandelsgesellschaft\w*",
    "other": r"\b(?:trade association|nonprofit organization)\b|行业协会",
}
PRODUCT_ALIASES = {
    "brake": ("brake", "brakes", "braking", "brems", "制动", "刹车", "freno"),
    "suspension": ("suspension", "fahrwerk", "悬架", "suspensión"),
    "pump": ("pump", "pumps", "pumpen", "泵", "bomba"),
    "sensor": ("sensor", "sensors", "sensoren", "传感器", "sensores"),
}
MARKETS = {
    "germany": ("germany", "de", "deutschland", "alemania", "德国"),
    "france": ("france", "fr", "frankreich", "francia", "法国"),
    "china": ("china", "cn", "中国"),
    "united states": ("united states", "us", "usa", "美国"),
}
GENERIC = {"automotive", "industrial", "part", "parts", "component", "components", "equipment",
           "products", "product", "service", "services", "the", "and", "business"}


def norm(value):
    return unicodedata.normalize("NFKC", value).casefold()


def contains(text, term):
    if not term:
        return False
    if not term.isascii() or term == "brems":
        return term in text
    return bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text))


def product_level(product, excerpt):
    product, excerpt = norm(product), norm(excerpt)
    concepts = [words for words in PRODUCT_ALIASES.values() if any(contains(product, term) for term in words)]
    matched = sum(any(contains(excerpt, term) for term in words) for words in concepts)
    if matched:
        return "high" if matched == len(concepts) else "medium"
    requested = set(re.findall(r"\w+", product))
    meaningful = requested - GENERIC
    present = meaningful & set(re.findall(r"\w+", excerpt))
    if meaningful and present == meaningful:
        return "high"
    if present:
        return "medium"
    return "low" if requested & set(re.findall(r"\w+", excerpt)) else "unknown"


def classify_types(excerpt):
    value = norm(excerpt)
    for kind, pattern in TYPES.items():
        for match in re.finditer(pattern, value):
            prefix = value[max(0, match.start() - 36):match.start()]
            prefix = re.split(r"[.;,。；，]", prefix)[-1]
            if re.search(r"\b(?:for|to|with|by|for local|für|mit)\s+(?:\w+\s+){0,2}$|面向\s*$", prefix):
                continue
            negated = bool(re.search(r"\b(?:not|no|never|kein\w*|nicht)\b|不|从未|\bningún\b", prefix))
            yield kind, not negated


def market_labels(excerpt, markets):
    value = norm(excerpt)
    for country in markets:
        aliases = next((xs for xs in MARKETS.values() if norm(country) in xs), (norm(country),))
        if any(contains(value, a) for a in aliases if len(a) > 2 or not a.isascii()):
            yield country


class BuyerSignalAssessment:
    def signals(self, item):
        if item.field != "procurement_statement_observed":
            return ()
        text = norm(item.excerpt)
        positive = bool(re.search(
            r"\b(?:seeking suppliers|looking for suppliers|request for quotation|procurement tender)\b|"
            r"供应商招募|发布采购需求|lieferanten gesucht", text,
        ))
        negative = bool(re.search(r"\b(?:not seeking|not looking|no active procurement|tender cancelled)\b|停止采购|取消招标", text))
        if negative:
            return ("contradicted",)
        return ("observed_unverified_signal",) if positive else ()


def supported_claims(bundle, product, markets):
    """A narrow, deterministic support oracle independent of the provider."""
    for item in bundle.items:
        rows = []
        if item.field == "company_name_observed":
            rows.append(("company_name", item.excerpt))
        if item.field == "business_description_observed":
            rows.append(("summary", item.excerpt))
        if item.field in ("business_activity_observed", "business_description_observed", "service_category_observed"):
            rows.extend(("type" if positive else "type_conflict", label)
                        for label, positive in classify_types(item.excerpt))
        if item.field in ("product_category_observed", "service_category_observed", "business_description_observed"):
            level = product_level(product, item.excerpt)
            if level != "unknown":
                rows.append(("product", level if item.field != "business_description_observed" else
                             ("medium" if level == "high" else level)))
        if item.field == "location_statement_observed":
            matches = tuple(market_labels(item.excerpt, markets))
            rows.extend(("market", label) for label in matches)
            if not matches and markets and next(market_labels(item.excerpt, MARKETS), None):
                rows.append(("market_conflict", "nonmatching_location_statement"))
        rows.extend(("buyer", label) for label in BuyerSignalAssessment().signals(item))
        for kind, label in dict.fromkeys(rows):
            yield kind, label, item.evidence_id


def score(bundle, claims, target_types, product, markets):
    dimensions = {key: {"score": 0, "max": maximum, "evidence_ids": []} for key, maximum in WEIGHTS.items()}
    kinds = defaultdict(list)
    for claim in claims:
        kinds[claim.kind].append(claim)
    oracle = list(supported_claims(bundle, product, markets))
    type_conflicts = {label for kind, label, _ in oracle if kind == "type_conflict"}
    target_aliases = {
        "制造商": "manufacturer", "经销商": "distributor", "进口商": "importer",
        "批发商": "wholesaler", "零售商": "retailer",
    }
    targets = {target_aliases.get(norm(item), norm(item).rstrip("s")) for item in target_types}
    buyer_matches = [row for row in kinds["type"] if row.label in targets and row.label not in type_conflicts]
    ranks = {"unknown": 0, "low": 1, "medium": 2, "high": 3}
    level = max((row.label for row in kinds["product"]), key=ranks.get, default="unknown")
    market_conflicts = {evidence_id for kind, _, evidence_id in oracle if kind == "market_conflict"}
    market_alignment = ("conflicting" if market_conflicts and kinds["market"] else
                        "observed_match" if kinds["market"] else
                        "nonmatching_statement" if market_conflicts else "unknown")
    confidence_ids = {row.evidence_id for row in claims if row.kind not in ("type_conflict", "market_conflict")}
    cited = [item for item in bundle.items if item.evidence_id in confidence_ids]
    pages = {item.snapshot_id for item in cited}

    def write(key, amount, ids):
        dimensions[key].update(score=amount, evidence_ids=sorted({str(value) for value in ids}))

    write("product", {"unknown": 0, "low": round(WEIGHTS["product"] * 0.17),
                      "medium": round(WEIGHTS["product"] * 0.51), "high": WEIGHTS["product"]}[level],
          [row.evidence_id for row in kinds["product"] if row.label == level])
    write("buyer_type", WEIGHTS["buyer_type"] if buyer_matches else 0, [row.evidence_id for row in buyer_matches])
    write("market", WEIGHTS["market"] if market_alignment == "observed_match" else 0,
          [row.evidence_id for row in kinds["market"]] + list(market_conflicts))
    write("evidence", min(WEIGHTS["evidence"], len(pages) * 5), confidence_ids)
    # All current admitted sources are synthetic self-reports; even a positive observation earns no verified points.
    signals = {label for kind, label, _ in oracle if kind == "buyer"}
    buyer_status = ("conflicting_evidence" if signals == {"observed_unverified_signal", "contradicted"} else
                    "observed_unverified_signal" if "observed_unverified_signal" in signals else
                    "no_evidence" if bundle.items else "unknown")
    write("procurement", 0, [evidence_id for kind, _, evidence_id in oracle if kind == "buyer"])
    uncapped = sum(item["score"] for item in dimensions.values())
    cap = LOW_EVIDENCE_CAP if len(pages) < 2 or len(confidence_ids) < 3 else 100
    return {
        "total_score": min(cap, uncapped), "score_cap": cap, "dimensions": dimensions,
        "product_match": level, "market_alignment": market_alignment, "buyer_signal": buyer_status,
        "buyer_signal_verified": False, "type_conflicts": sorted(type_conflicts),
    }
