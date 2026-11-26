"""Identity tiers are independent of procurement evidence."""
from datetime import datetime, timezone
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, cast, func, or_


def permitted_source(source):
    expiry = source["permission"]["expires_at"].as_string()
    return or_(expiry.is_(None), cast(expiry, DateTime(timezone=True)) > func.now())


class DatasetPermission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reference: str = Field(min_length=12, max_length=1000)
    source_locator: str = Field(min_length=3, max_length=1000)
    expires_at: AwareDatetime
    ai_allowed: bool = False

    def current(self):
        return self.expires_at > datetime.now(timezone.utc)


def identity_quality(name, domain=None, country="", details=None):
    details = details or {}
    name = name.strip()
    generic = {"unknown", "n/a", "none", "company", "buyer", "customer", "china", "germany",
               "singapore", "中国", "德国", "新加坡", country.casefold()}
    if not name or name.casefold() in generic:
        return "lead"
    if details.get("identity_status") in {"candidate", "lead"}:
        return details["identity_status"]
    if details.get("is_branch", "").casefold() in {"true", "1", "yes"}:
        return "candidate"
    business_domain = domain and domain not in {
        "gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "qq.com", "163.com",
        "linkedin.com", "facebook.com", "alibaba.com", "made-in-china.com",
    }
    return "confirmed" if business_domain or details.get("registration_id") or (details.get("address") and country) else "candidate"
