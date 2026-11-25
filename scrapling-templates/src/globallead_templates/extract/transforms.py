"""Normalisation ops: a closed, named registry.

A template may name an op and pass typed arguments. It cannot supply code. Each
op owns a Pydantic argument model with ``extra='forbid'``, so an AI-proposed
configuration that invents an argument is rejected during compilation rather
than silently ignored.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Iterable
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field

from ..config.models import NormalizeOp
from ..errors import ConfigSecurityError, StrategyError
from .regexsafe import MAX_SCAN_CHARS, assert_safe_regex

MAX_VALUE_CHARS = 20_000


class OpArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EmptyArgs(OpArgs):
    pass


class CharsArgs(OpArgs):
    chars: str = Field(default=" \t\n\r,;:|-–—·", max_length=40)


class AffixArgs(OpArgs):
    values: list[str] = Field(min_length=1, max_length=50)
    case_sensitive: bool = False


class RegexArgs(OpArgs):
    pattern: str = Field(min_length=1, max_length=300)


class RegexReplaceArgs(RegexArgs):
    repl: str = Field(default="", max_length=200)
    count: int = Field(default=0, ge=0, le=100)


class RegexExtractArgs(RegexArgs):
    group: int = Field(default=1, ge=0, le=9)


class TruncateArgs(OpArgs):
    max_length: int = Field(default=120, ge=1, le=20000)


class SplitArgs(OpArgs):
    pattern: str = Field(default=r"[,;、，；|]| / ", max_length=120)
    min_length: int = Field(default=1, ge=0, le=200)


class JoinArgs(OpArgs):
    sep: str = Field(default=", ", max_length=20)


class LimitArgs(OpArgs):
    max_items: int = Field(default=50, ge=1, le=5000)


class DedupeArgs(OpArgs):
    case_sensitive: bool = False


class PhoneArgs(OpArgs):
    keep_extension: bool = False
    min_digits: int = Field(default=6, ge=3, le=12)
    max_digits: int = Field(default=15, ge=6, le=20)


class UrlBaseArgs(OpArgs):
    base: str | None = Field(default=None, max_length=500)


class UrlDomainArgs(OpArgs):
    strip_www: bool = True


class DateArgs(OpArgs):
    formats: list[str] = Field(default_factory=list, max_length=20)
    day_first: bool = True
    on_failure: str = Field(default="empty", pattern="^(empty|keep)$")


class NumberArgs(OpArgs):
    decimal_sep: str = Field(default=".", max_length=2)
    thousands_sep: str = Field(default=",", max_length=2)
    scale_words: bool = True
    max_digits: int = Field(default=15, ge=1, le=20)


class CountryArgs(OpArgs):
    uppercase: bool = True


class BoolArgs(OpArgs):
    true_values: list[str] = Field(
        default_factory=lambda: ["yes", "true", "1", "是", "ja", "oui", "sí", "si", "evet"],
        max_length=30,
    )


class DropValuesArgs(OpArgs):
    values: list[str] = Field(min_length=1, max_length=100)


class FilterShortArgs(OpArgs):
    min_length: int = Field(default=2, ge=1, le=500)


class TakePartArgs(OpArgs):
    sep: str = Field(default=",", min_length=1, max_length=20)
    pattern: str | None = Field(default=None, max_length=120)
    index: int = Field(default=0, ge=0, le=20)
    strip: bool = True


class DateTimeArgs(OpArgs):
    day_first: bool = True
    default_time: str = Field(default="00:00", pattern=r"^\d{2}:\d{2}$")


class EmptyDateTimeArgs(OpArgs):
    pass


@dataclass(frozen=True)
class OpContext:
    doc: Any = None
    field_key: str = ""
    locale: str = "en"


# --------------------------------------------------------------------------- text


def _collapse_ws(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    return " ".join(value.split())


def _strip(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    return value.strip()


def _nfkc(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    return unicodedata.normalize("NFKC", value)


def _lower(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    return value.lower()


def _upper(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    return value.upper()


def _strip_chars(value: str, args: CharsArgs, ctx: OpContext) -> str:
    return value.strip(args.chars)


def _strip_prefixes(value: str, args: AffixArgs, ctx: OpContext) -> str:
    text = value
    for prefix in sorted(args.values, key=len, reverse=True):
        haystack = text if args.case_sensitive else text.lower()
        needle = prefix if args.case_sensitive else prefix.lower()
        if haystack.startswith(needle):
            text = text[len(prefix) :]
    return text.lstrip(" :：-–—")


def _strip_suffixes(value: str, args: AffixArgs, ctx: OpContext) -> str:
    text = value
    for suffix in sorted(args.values, key=len, reverse=True):
        haystack = text if args.case_sensitive else text.lower()
        needle = suffix if args.case_sensitive else suffix.lower()
        if haystack.endswith(needle):
            text = text[: -len(suffix)]
    return text.rstrip(" :：-–—")


def _regex_replace(value: str, args: RegexReplaceArgs, ctx: OpContext) -> str:
    pattern = re.compile(assert_safe_regex(args.pattern, where="normalize.regex_replace"))
    return pattern.sub(args.repl, value[:MAX_SCAN_CHARS], count=args.count)


def _regex_extract(value: str, args: RegexExtractArgs, ctx: OpContext) -> str:
    pattern = re.compile(assert_safe_regex(args.pattern, where="normalize.regex_extract"))
    match = pattern.search(value[:MAX_SCAN_CHARS])
    if not match:
        return value
    if args.group > (pattern.groups or 0) and args.group != 0:
        raise StrategyError(
            f"regex_extract group {args.group} but pattern has {pattern.groups} groups"
        )
    return match.group(args.group) or ""


def _remove_parenthetical(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    cleaned = re.sub(r"\([^()]*\)", " ", value)
    cleaned = re.sub(r"（[^（）]*）", " ", cleaned)
    cleaned = re.sub(r"\[[^\[\]]*\]", " ", cleaned)
    return " ".join(cleaned.split())


def _truncate(value: str, args: TruncateArgs, ctx: OpContext) -> str:
    if len(value) <= args.max_length:
        return value
    cut = value[: args.max_length]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:.-")


def _strip_html(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    from lxml import html as lxml_html

    try:
        fragment = lxml_html.fragment_fromstring(value, create_parent="div")
        return " ".join(fragment.text_content().split())
    except Exception:
        return value


def _remove_zero_width(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    return re.sub(r"[\u200b-\u200f\ufeff\u00ad]", "", value)


def _normalize_quotes(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    table = str.maketrans({"“": '"', "”": '"', "„": '"', "‟": '"', "‘": "'", "’": "'", "‚": "'"})
    return value.translate(table)


# -------------------------------------------------------------------------- phone


def _phone_normalize(value: str, args: PhoneArgs, ctx: OpContext) -> str:
    text = value.strip()
    for prefix in ("tel:", "tel.", "telephone:", "phone:", "电话:", "电话：", "tél:"):
        if text.lower().startswith(prefix):
            text = text[len(prefix) :]
            break
    extension = ""
    if args.keep_extension:
        match = re.search(r"(?:ext\.?|extension|x|转|分机)\s*(\d{1,6})\s*$", text, re.I)
        if match:
            extension = f" ext. {match.group(1)}"
            text = text[: match.start()]
    digits = re.sub(r"[^\d+]", "", text)
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if digits.count("+") > 1 or ("+" in digits and not digits.startswith("+")):
        digits = digits.replace("+", "")
    plain = digits.lstrip("+")
    if not (args.min_digits <= len(plain) <= args.max_digits):
        return " ".join(value.split())
    return f"{digits}{extension}"


# ---------------------------------------------------------------------------- url


def _url_absolutize(value: str, args: UrlBaseArgs, ctx: OpContext) -> str:
    text = value.strip().strip('"\'')
    if re.match(r"^(?:https?|mailto|tel):", text, re.I):
        return text
    if text.startswith("//"):
        return f"https:{text}"
    # A bare domain is a website, not a path: "acme-motors.de".
    if re.match(r"^(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/.*)?$", text, re.I):
        if not text.lower().startswith(("http://", "https://")):
            return f"https://{text}"
    base = args.base
    if base is None and ctx.doc is not None:
        base = getattr(ctx.doc, "base_url", None)
    if base is None:
        return text
    from urllib.parse import urljoin

    return urljoin(base, text)


_TRACKING = re.compile(r"^(utm_|gclid|fbclid|msclkid|ref|source|mc_cid|mc_eid|_ga)", re.I)


def _url_clean(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    try:
        parts = urlsplit(value)
    except ValueError:
        return value
    if not parts.scheme:
        return value
    kept = []
    if parts.query:
        for pair in parts.query.split("&"):
            name = pair.split("=", 1)[0]
            if name and not _TRACKING.match(name):
                kept.append(pair)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "&".join(kept), ""))


def _url_domain(value: str, args: UrlDomainArgs, ctx: OpContext) -> str:
    try:
        host = urlsplit(value).hostname or ""
    except ValueError:
        host = ""
    if args.strip_www and host.startswith("www."):
        host = host[4:]
    return host


def _url_origin(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    """Scheme + host, dropping path, query and fragment."""
    try:
        parts = urlsplit(value)
    except ValueError:
        return value
    if not parts.scheme or not parts.netloc:
        return value
    host = parts.netloc.lower()
    return f"{parts.scheme.lower()}://{host}"


def _email_clean(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    text = value.strip()
    if text.lower().startswith("mailto:"):
        text = text[7:]
    text = re.split(r"[\s,;]+", text)[0]
    if "@" in text:
        local, _, domain = text.partition("@")
        return f"{local}@{domain.lower()}"
    return text


# --------------------------------------------------------------------------- date

_MONTHS: dict[str, int] = {
    "january": 1, "jan": 1, "januar": 1, "janvier": 1, "enero": 1, "gennaio": 1, "januari": 1,
    "february": 2, "feb": 2, "februar": 2, "février": 2, "fevrier": 2, "febrero": 2, "febbraio": 2,
    "march": 3, "mar": 3, "märz": 3, "maerz": 3, "mars": 3, "marzo": 3, "maart": 3,
    "april": 4, "apr": 4, "avril": 4, "abril": 4, "aprile": 4,
    "may": 5, "mai": 5, "mayo": 5, "maggio": 5, "mei": 5,
    "june": 6, "jun": 6, "juni": 6, "juin": 6, "junio": 6, "giugno": 6,
    "july": 7, "jul": 7, "juli": 7, "juillet": 7, "julio": 7, "luglio": 7,
    "august": 8, "aug": 8, "août": 8, "aout": 8, "agosto": 8,
    "september": 9, "sep": 9, "sept": 9, "septembre": 9, "septiembre": 9, "settembre": 9,
    "october": 10, "oct": 10, "oktober": 10, "octobre": 10, "octubre": 10, "ottobre": 10,
    "november": 11, "nov": 11, "novembre": 11, "noviembre": 11,
    "december": 12, "dec": 12, "dezember": 12, "décembre": 12, "decembre": 12, "diciembre": 12,
}


def _valid_date(year: int, month: int, day: int | None) -> date | None:
    if not (1900 <= year <= 2100 and 1 <= month <= 12):
        return None
    if day is None:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _op_date_iso(value: str, args: DateArgs, ctx: OpContext) -> str:
    text = unicodedata.normalize("NFKC", value).strip()
    text = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text, flags=re.I)
    text = text.strip(" .,;:")

    # Explicit formats first (strptime).
    for fmt in args.formats:
        try:
            from datetime import datetime

            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue

    # CJK: 2026年3月5日 / 2026年3月
    match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?", text)
    if match:
        year, month = int(match.group(1)), int(match.group(2))
        if match.group(3):
            found = _valid_date(year, month, int(match.group(3)))
            return found.isoformat() if found else ""
        return f"{year:04d}-{month:02d}" if 1900 <= year <= 2100 and 1 <= month <= 12 else ""

    # ISO and separators: 2026-03-05, 05.03.2026, 3/5/2026
    match = re.search(r"\b(\d{1,4})[./-](\d{1,2})[./-](\d{1,4})\b", text)
    if match:
        first, second, third = (int(part) for part in match.groups())
        if len(match.group(1)) == 4:
            found = _valid_date(first, second, third)
            return found.isoformat() if found else ""
        year = third if len(match.group(3)) == 4 else 0
        if year:
            day, month = (first, second) if args.day_first else (second, first)
            if month > 12 and day <= 12:
                day, month = month, day
            found = _valid_date(year, month, day)
            return found.isoformat() if found else ""

    # Month names: 5 March 2026 / March 5, 2026 / 5. März 2026
    lowered = text.lower()
    for name, month in _MONTHS.items():
        if not re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", lowered):
            continue
        day_match = re.search(r"\b(\d{1,2})\b", text)
        year_match = re.search(r"\b(19|20)\d{2}\b", text)
        if not year_match:
            continue
        year = int(year_match.group(0))
        day = int(day_match.group(1)) if day_match else 1
        found = _valid_date(year, month, day)
        if found:
            return found.isoformat()
    year_match = re.search(r"\b(19|20)\d{2}\b", text)
    if year_match and len(text) <= 12:
        return year_match.group(0)
    return value if args.on_failure == "keep" else ""


def _op_year(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    match = re.search(r"\b(19|20)\d{2}\b", value)
    return match.group(0) if match else ""


def _op_datetime_iso(value: str, args: DateTimeArgs, ctx: OpContext) -> str:
    """Date plus clock time -> ISO 8601 local datetime."""
    day = _op_date_iso(value, DateArgs(day_first=args.day_first), ctx)
    if not day:
        return ""
    match = re.search(r"(\d{1,2})\s*[:：时点]\s*(\d{2})", value)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{day}T{hour:02d}:{minute:02d}:00"
    return f"{day}T{args.default_time}:00"


_CURRENCY_SYMBOLS = {
    "¥": "CNY", "￥": "CNY", "元": "CNY", "人民币": "CNY", "rmb": "CNY", "cny": "CNY",
    "€": "EUR", "eur": "EUR", "euro": "EUR",
    "$": "USD", "usd": "USD", "us$": "USD",
    "£": "GBP", "gbp": "GBP",
    "円": "JPY", "jpy": "JPY", "yen": "JPY",
    "kr": "SEK", "sek": "SEK",
    "chf": "CHF", "a$": "AUD", "c$": "CAD", "₹": "INR", "inr": "INR",
}


def _op_currency_code(value: str, args: EmptyDateTimeArgs, ctx: OpContext) -> str:
    text = unicodedata.normalize("NFKC", value).lower()
    for symbol, code in sorted(_CURRENCY_SYMBOLS.items(), key=lambda item: len(item[0]), reverse=True):
        if symbol in text:
            return code
    match = re.search(r"\b(cny|eur|usd|gbp|jpy|chf|sek|aud|cad|inr)\b", text)
    if match:
        return match.group(1).upper()
    return ""


# ------------------------------------------------------------------------- number

_SCALE = {
    "k": 1_000, "thousand": 1_000, "tsd": 1_000, "tausend": 1_000,
    "m": 1_000_000, "mn": 1_000_000, "million": 1_000_000, "millions": 1_000_000,
    "mio": 1_000_000, "millionen": 1_000_000,
    "bn": 1_000_000_000, "billion": 1_000_000_000, "b": 1_000_000_000,
    "mr": 1_000_000_000, "milliarde": 1_000_000_000, "milliarden": 1_000_000_000,
    "万": 10_000, "亿": 100_000_000, "萬": 10_000, "億": 100_000_000,
}


def _op_number_normalize(value: str, args: NumberArgs, ctx: OpContext) -> str:
    text = unicodedata.normalize("NFKC", value)
    text = re.sub(r"[€$£¥￥₹]", " ", text)
    text = re.sub(r"(?:approx\.?|about|circa|ca\.|约|大约|ca)\s*", " ", text, flags=re.I)
    match = re.search(r"\d[\d\s.,]*\s*(?:%|[a-zA-Z]{1,10}|万|亿|萬|億)?", text)
    if not match:
        return ""
    raw = match.group(0).strip()
    suffix_match = re.search(r"(%|[a-zA-Z]{1,10}|万|亿|萬|億)$", raw)
    suffix = suffix_match.group(1) if suffix_match else ""
    numeric = raw[: len(raw) - len(suffix)].strip() if suffix else raw
    numeric = numeric.replace(" ", "")

    # Decide which separator is the decimal mark.
    decimal = args.decimal_sep
    if decimal != "." and decimal in numeric:
        numeric = numeric.replace(args.thousands_sep or ",", "").replace(decimal, ".")
    else:
        if args.thousands_sep and args.thousands_sep in numeric:
            numeric = numeric.replace(args.thousands_sep, "")
        elif numeric.count(",") == 1 and len(numeric.split(",")[-1]) <= 2 and "." not in numeric:
            numeric = numeric.replace(",", ".")
        else:
            numeric = numeric.replace(",", "")
    try:
        number = float(numeric)
    except ValueError:
        return ""
    if args.scale_words and suffix:
        scale = _SCALE.get(suffix.lower())
        if scale:
            number *= scale
    if suffix == "%":
        number = number / 100
    if number.is_integer():
        text_out = str(int(number))
    else:
        text_out = f"{number:.4f}".rstrip("0").rstrip(".")
    if len(text_out.replace("-", "").replace(".", "")) > args.max_digits:
        return ""
    return text_out


def _op_integer(value: str, args: EmptyArgs, ctx: OpContext) -> str:
    digits = re.sub(r"[^\d-]", "", unicodedata.normalize("NFKC", value))
    if not digits or digits in {"-", "--"}:
        return ""
    try:
        return str(int(digits))
    except ValueError:
        return ""


# ------------------------------------------------------------------------ country

_COUNTRY_NAMES: dict[str, str] = {
    "germany": "DE", "deutschland": "DE", "德国": "DE", "allemagne": "DE", "alemania": "DE",
    "china": "CN", "中国": "CN", "中华人民共和国": "CN", "pr china": "CN", "mainland china": "CN",
    "united states": "US", "usa": "US", "u.s.": "US", "u.s.a.": "US", "america": "US", "美国": "US",
    "japan": "JP", "日本": "JP", "japan (jp)": "JP",
    "south korea": "KR", "korea": "KR", "republic of korea": "KR", "韩国": "KR", "대한민국": "KR",
    "united kingdom": "GB", "uk": "GB", "great britain": "GB", "england": "GB", "英国": "GB",
    "france": "FR", "frankreich": "FR", "法国": "FR",
    "italy": "IT", "italia": "IT", "意大利": "IT",
    "spain": "ES", "españa": "ES", "espana": "ES", "西班牙": "ES",
    "netherlands": "NL", "the netherlands": "NL", "nederland": "NL", "荷兰": "NL",
    "belgium": "BE", "belgique": "BE", "belgië": "BE", "比利时": "BE",
    "austria": "AT", "österreich": "AT", "osterreich": "AT", "奥地利": "AT",
    "switzerland": "CH", "schweiz": "CH", "suisse": "CH", "瑞士": "CH",
    "poland": "PL", "polska": "PL", "波兰": "PL",
    "czech republic": "CZ", "czechia": "CZ", "捷克": "CZ",
    "hungary": "HU", "magyarország": "HU", "匈牙利": "HU",
    "romania": "RO", "românia": "RO", "罗马尼亚": "RO",
    "sweden": "SE", "sverige": "SE", "瑞典": "SE",
    "norway": "NO", "norge": "NO", "挪威": "NO",
    "denmark": "DK", "danmark": "DK", "丹麦": "DK",
    "finland": "FI", "suomi": "FI", "芬兰": "FI",
    "portugal": "PT", "葡萄牙": "PT",
    "ireland": "IE", "爱尔兰": "IE",
    "turkey": "TR", "türkiye": "TR", "turkiye": "TR", "土耳其": "TR",
    "india": "IN", "印度": "IN",
    "thailand": "TH", "ประเทศไทย": "TH", "泰国": "TH",
    "vietnam": "VN", "viet nam": "VN", "越南": "VN",
    "indonesia": "ID", "印度尼西亚": "ID", "印尼": "ID",
    "malaysia": "MY", "马来西亚": "MY",
    "singapore": "SG", "新加坡": "SG",
    "australia": "AU", "澳大利亚": "AU", "澳洲": "AU",
    "canada": "CA", "加拿大": "CA",
    "mexico": "MX", "méxico": "MX", "墨西哥": "MX",
    "brazil": "BR", "brasil": "BR", "巴西": "BR",
    "russia": "RU", "russian federation": "RU", "俄罗斯": "RU",
    "south africa": "ZA", "南非": "ZA",
    "taiwan": "TW", "台湾": "TW", "臺灣": "TW",
    "hong kong": "HK", "香港": "HK",
}


def _op_country_code(value: str, args: CountryArgs, ctx: OpContext) -> str:
    text = " ".join(unicodedata.normalize("NFKC", value).replace(".", "").split()).lower()
    text = re.sub(r"[（(].*?[)）]", "", text).strip()
    if not text:
        return ""
    if text in _COUNTRY_NAMES:
        return _COUNTRY_NAMES[text]
    for name, code in sorted(_COUNTRY_NAMES.items(), key=lambda item: len(item[0]), reverse=True):
        if name and name in text:
            return code
    compact = text.replace(" ", "")
    if re.fullmatch(r"[a-z]{2}", compact):
        return compact.upper() if args.uppercase else compact
    return ""


def _op_boolean(value: str, args: BoolArgs, ctx: OpContext) -> str:
    text = value.strip().lower()
    trues = {item.lower() for item in args.true_values}
    if text in trues or text.startswith(("yes", "true")):
        return "true"
    if text in {"no", "false", "0", "否", "nein", "non"}:
        return "false"
    return ""


# --------------------------------------------------------------------------- list


def _as_list(value: str | list[str]) -> list[str]:
    return value if isinstance(value, list) else [value]


def _split_list(value: str | list[str], args: SplitArgs, ctx: OpContext) -> list[str]:
    pattern = re.compile(assert_safe_regex(args.pattern, where="normalize.split_list"))
    out: list[str] = []
    for item in _as_list(value):
        for part in pattern.split(item[:MAX_SCAN_CHARS]):
            cleaned = " ".join(part.split()).strip(" -–—·.,;:")
            if len(cleaned) >= args.min_length:
                out.append(cleaned)
    return out


def _take_part(value: str, args: TakePartArgs, ctx: OpContext) -> str:
    parts = re.split(args.pattern, value) if args.pattern else value.split(args.sep)
    if args.index >= len(parts):
        return ""
    part = parts[args.index]
    return part.strip() if args.strip else part


def _dedupe_list(value: str | list[str], args: DedupeArgs, ctx: OpContext) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in _as_list(value):
        key = item if args.case_sensitive else item.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _sort_list(value: str | list[str], args: EmptyArgs, ctx: OpContext) -> list[str]:
    return sorted(_as_list(value), key=lambda item: item.casefold())


def _limit_list(value: str | list[str], args: LimitArgs, ctx: OpContext) -> list[str]:
    return _as_list(value)[: args.max_items]


def _join_list(value: str | list[str], args: JoinArgs, ctx: OpContext) -> list[str]:
    return [args.sep.join(_as_list(value))]


def _filter_short(value: str | list[str], args: FilterShortArgs, ctx: OpContext) -> list[str]:
    return [item for item in _as_list(value) if len(item) >= args.min_length]


def _drop_values(value: str | list[str], args: DropValuesArgs, ctx: OpContext) -> list[str]:
    drop = {item.casefold() for item in args.values}
    return [item for item in _as_list(value) if item.casefold() not in drop]


_REGISTRY: dict[str, tuple[type[OpArgs], Callable[..., Any]]] = {
    "collapse_ws": (EmptyArgs, _collapse_ws),
    "strip": (EmptyArgs, _strip),
    "nfkc": (EmptyArgs, _nfkc),
    "lower": (EmptyArgs, _lower),
    "upper": (EmptyArgs, _upper),
    "strip_chars": (CharsArgs, _strip_chars),
    "strip_prefixes": (AffixArgs, _strip_prefixes),
    "strip_suffixes": (AffixArgs, _strip_suffixes),
    "regex_replace": (RegexReplaceArgs, _regex_replace),
    "regex_extract": (RegexExtractArgs, _regex_extract),
    "remove_parenthetical": (EmptyArgs, _remove_parenthetical),
    "truncate": (TruncateArgs, _truncate),
    "take_part": (TakePartArgs, _take_part),
    "strip_html": (EmptyArgs, _strip_html),
    "remove_zero_width": (EmptyArgs, _remove_zero_width),
    "normalize_quotes": (EmptyArgs, _normalize_quotes),
    "phone_normalize": (PhoneArgs, _phone_normalize),
    "url_absolutize": (UrlBaseArgs, _url_absolutize),
    "url_clean": (EmptyArgs, _url_clean),
    "url_domain": (UrlDomainArgs, _url_domain),
    "url_origin": (EmptyArgs, _url_origin),
    "email_clean": (EmptyArgs, _email_clean),
    "date_iso": (DateArgs, _op_date_iso),
    "datetime_iso": (DateTimeArgs, _op_datetime_iso),
    "currency_code": (EmptyDateTimeArgs, _op_currency_code),
    "year": (EmptyArgs, _op_year),
    "number_normalize": (NumberArgs, _op_number_normalize),
    "integer": (EmptyArgs, _op_integer),
    "country_code": (CountryArgs, _op_country_code),
    "boolean": (BoolArgs, _op_boolean),
    "split_list": (SplitArgs, _split_list),
    "dedupe_list": (DedupeArgs, _dedupe_list),
    "sort_list": (EmptyArgs, _sort_list),
    "limit": (LimitArgs, _limit_list),
    "join_list": (JoinArgs, _join_list),
    "filter_short": (FilterShortArgs, _filter_short),
    "drop_values": (DropValuesArgs, _drop_values),
}

_LIST_OPS = {"split_list", "dedupe_list", "sort_list", "limit", "join_list", "filter_short", "drop_values"}


def available_ops() -> list[str]:
    return sorted(_REGISTRY)


def op_help() -> dict[str, dict[str, Any]]:
    return {
        name: {
            "args": args_model.model_json_schema().get("properties", {}),
            "list_op": name in _LIST_OPS,
        }
        for name, (args_model, _) in sorted(_REGISTRY.items())
    }


def compile_ops(ops: Iterable[NormalizeOp], *, field_key: str = "") -> list[tuple[str, BaseModel, Callable[..., Any]]]:
    """Validate a normaliser chain, returning bound, typed callables."""
    compiled: list[tuple[str, BaseModel, Callable[..., Any]]] = []
    for op in ops:
        entry = _REGISTRY.get(op.op)
        if entry is None:
            raise StrategyError(
                f"field '{field_key}': unknown normalise op '{op.op}'",
                detail={"allowed": available_ops()},
            )
        args_model, function = entry
        try:
            args = args_model.model_validate(op.args or {})
        except Exception as exc:
            raise StrategyError(
                f"field '{field_key}': bad arguments for op '{op.op}': {exc}"
            ) from exc
        compiled.append((op.op, args, function))
    return compiled


def apply_ops(
    value: str | list[str] | None,
    compiled: list[tuple[str, BaseModel, Callable[..., Any]]],
    ctx: OpContext,
    *,
    is_list: bool,
) -> str | list[str] | None:
    if value is None:
        return None
    state: str | list[str] = value
    for name, args, function in compiled:
        if name in _LIST_OPS:
            state = function(state, args, ctx)
        elif isinstance(state, list):
            state = [function(item, args, ctx) for item in state]
        else:
            state = function(state, args, ctx)
    if is_list:
        items = state if isinstance(state, list) else [state]
        return [item for item in items if item != ""]
    if isinstance(state, list):
        return state[0] if state else ""
    return state


def clean_scalar(text: Any, *, limit: int = MAX_VALUE_CHARS) -> str:
    """Whitespace-collapsed text, truncated for safety."""
    if text is None:
        return ""
    value = " ".join(str(text).split())
    return value[:limit]
