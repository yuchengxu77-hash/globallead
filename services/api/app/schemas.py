import re
from datetime import datetime
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator


class Login(BaseModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Profile(BaseModel):
    id: UUID
    email: str
    role: str
    organization: str


class CompanyFields(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    domain: Annotated[str, StringConstraints(max_length=512)] | None = None
    country: Annotated[str, StringConstraints(max_length=80)] = ""
    industry: Annotated[str, StringConstraints(max_length=100)] = ""
    notes: Annotated[str, StringConstraints(max_length=5000)] = ""

    @field_validator("name", "domain", "country", "industry", "notes")
    @classmethod
    def reject_nul(cls, value: str | None) -> str | None:
        if value and "\0" in value:
            raise ValueError("输入包含无效字符")
        return value


class CompanyInput(CompanyFields):
    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value: str | None) -> str | None:
        if not value:
            return None
        try:
            url = urlsplit(value if "://" in value else f"https://{value}")
            if url.scheme not in {"http", "https"} or url.username is not None:
                raise ValueError
            host = (url.hostname or "").rstrip(".").encode("idna").decode().lower().removeprefix("www.")
            labels = host.split(".")
            if (
                len(host) > 253
                or len(labels) < 2
                or labels[-1].isdigit()
                or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", x) for x in labels)
            ):
                raise ValueError
        except (ValueError, UnicodeError):
            raise ValueError("请输入有效的企业域名或 HTTP(S) 网站地址") from None
        return host


class CompanyRead(CompanyFields):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class CompanyPage(BaseModel):
    items: list[CompanyRead]
    total: int
    page: int
    page_size: int
