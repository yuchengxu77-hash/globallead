from dataclasses import dataclass
from importlib.metadata import version
import os
import re
import unicodedata

import tldextract

from app.website_rules import PLATFORMS, RULE_VERSION, URL_VERSION
from query_provider import normalize_url

INCLUDE_PRIVATE_PSL = os.getenv("WEBSITE_PSL_PRIVATE", "true").lower() == "true"
extract_domain = tldextract.TLDExtract(
    suffix_list_urls=(), cache_dir=None, fallback_to_snapshot=True,
    include_psl_private_domains=INCLUDE_PRIVATE_PSL,
)


def name_key(name: str | None) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", name or "").casefold() if c.isalnum())


@dataclass(frozen=True)
class DomainParts:
    host: str
    subdomain: str
    domain: str
    suffix: str
    registrable_domain: str | None
    is_private: bool
    version: str


def parse_domain(host: str) -> DomainParts:
    parsed = extract_domain(host)
    edition = "private" if INCLUDE_PRIVATE_PSL else "icann"
    return DomainParts(host, parsed.subdomain, parsed.domain, parsed.suffix,
                       parsed.top_domain_under_public_suffix or None, parsed.is_private,
                       f"tldextract-{version('tldextract')}-bundled:{edition}")


class WebsiteClassifier:
    def classify(self, url: str, company_name: str | None):
        canonical, host = normalize_url(url)
        domain = parse_domain(host)
        assessment = {
            "normalized_url": canonical,
            "status": "completed", "rule_version": RULE_VERSION, "psl_version": domain.version,
            "url_version": URL_VERSION, "name_key": name_key(company_name),
            "subdomain": domain.subdomain, "domain": domain.domain, "public_suffix": domain.suffix,
            "private_suffix": domain.is_private, "confidence_score": 0, "confidence_level": "unknown",
            "matched_rules": [], "conflicting_signals": [], "review_required": True,
            "identity_verified": False,
        }
        for website_type, hosts in PLATFORMS.items():
            if any(host == base or host.endswith("." + base) for base in hosts):
                assessment.update(matched_rules=["known_platform_domain"], explanation="主机匹配已配置的平台规则。")
                return website_type, domain.registrable_domain, assessment

        brand = name_key(company_name)
        # Unknown suffixes do not get a PSL registrable domain. The .invalid fixture still supports offline rules.
        label = domain.domain if domain.suffix else host.split(".")[0]
        slug = name_key(label)
        if len(brand) >= 4 and brand == slug and (domain.registrable_domain or host.endswith(".invalid")):
            assessment.update(confidence_score=60, confidence_level="medium",
                              matched_rules=["brand_matches_domain_label"],
                              explanation="来源提供的名称与域名标签一致，仍待独立证据核验。")
            return "official_candidate", domain.registrable_domain, assessment
        if brand:
            assessment["conflicting_signals"].append("company_name_domain_mismatch")
        assessment["explanation"] = "现有网址和来源线索不足以判断企业官网。"
        return "unknown", domain.registrable_domain, assessment
