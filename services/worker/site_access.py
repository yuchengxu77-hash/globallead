from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit

POLICY_VERSION = "site-access-1"


@dataclass(frozen=True)
class AccessDecision:
    decision: str
    reason: str
    policy_version: str = POLICY_VERSION


@dataclass(frozen=True)
class Authorization:
    origin_url: str
    allowed_paths: frozenset[str]
    basis: str
    approved_by: str
    approved_at: datetime
    expires_at: datetime
    stopped: bool = False


def authority(url):
    parts = urlsplit(url)
    return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


class SiteAccessPolicy:
    def fixture(self, candidate, review_decision=None):
        if (candidate.source_type != "fixture" or candidate.candidate_type != "official_candidate"
                or urlsplit(candidate.website_url).hostname != "globallead-fixture.invalid"
                or review_decision == "rejected"):
            return AccessDecision("denied", "no_eligible_fixture")
        return AccessDecision("allowed", "bundled_fixture_license")

    def decide(self, url: str, approval: Authorization | None, now: datetime) -> AccessDecision:
        if approval is None:
            return AccessDecision("pending_review", "missing_authorization")
        if approval.stopped:
            return AccessDecision("denied", "site_stopped")
        if approval.expires_at <= now:
            return AccessDecision("expired", "authorization_expired")
        if not approval.basis or not approval.approved_by or approval.approved_at > now:
            return AccessDecision("denied", "invalid_authorization")
        parts = urlsplit(url)
        target_path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        if authority(url) != authority(approval.origin_url) or target_path not in approval.allowed_paths:
            return AccessDecision("denied", "outside_approved_scope")
        return AccessDecision("allowed", "scoped_authorization")
