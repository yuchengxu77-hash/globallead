"""Small, dependency-free helpers shared by the engine."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable


def read_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def write_json(path: str | Path, value: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(value, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge overlay into a copy of base (lists are replaced)."""
    merged = copy.deepcopy(base)
    for key, value in overlay.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict):
        for key in ("name", "label", "value", "text", "description"):
            if key in value:
                return as_text(value[key])
    return str(value).strip()


def unique_texts(values: Iterable[Any]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = as_text(value)
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def round_score(value: float) -> float:
    return round(float(value), 1)


def safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    if denominator == 0:
        return default
    return numerator / denominator


def log_scale(value: float, low: float, high: float) -> float:
    """Map a positive number log-linearly into 0..1."""
    if value is None or value <= 0:
        return 0.0
    if high <= low:
        return 0.0
    lo = math.log10(max(low, 1e-9))
    hi = math.log10(max(high, low * 1.0001))
    return clamp((math.log10(max(value, 1e-9)) - lo) / (hi - lo))


_DATE_PATTERNS = (
    ("%Y-%m-%d", re.compile(r"^\d{4}-\d{1,2}-\d{1,2}$")),
    ("%Y/%m/%d", re.compile(r"^\d{4}/\d{1,2}/\d{1,2}$")),
    ("%d.%m.%Y", re.compile(r"^\d{1,2}\.\d{1,2}\.\d{4}$")),
    ("%Y-%m", re.compile(r"^\d{4}-\d{1,2}$")),
    ("%Y/%m", re.compile(r"^\d{4}/\d{1,2}$")),
    ("%Y", re.compile(r"^\d{4}$")),
)


def parse_date(value: Any) -> date | None:
    """Parse common ISO / European date strings. Returns None when ambiguous."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    iso = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(iso).date()
    except ValueError:
        pass
    for fmt, pattern in _DATE_PATTERNS:
        if pattern.match(text):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                return None
    return None


def as_of_date(value: Any = None) -> date:
    parsed = parse_date(value)
    if parsed:
        return parsed
    return date.today()


def recency_factor(
    value: Any,
    as_of: date,
    half_life_days: float = 540.0,
    floor: float = 0.2,
    missing: float = 0.5,
) -> tuple[float, int | None]:
    """Exponential recency decay with a floor; missing dates get a neutral value."""
    parsed = parse_date(value)
    if parsed is None:
        return missing, None
    age = (as_of - parsed).days
    if age < 0:
        age = 0
    factor = 0.5 ** (age / max(half_life_days, 1.0))
    return max(floor, min(1.0, factor)), age


def stable_hash(value: Any, length: int = 10) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:length]


def slug(value: Any, fallback: str = "item") -> str:
    text = as_text(value).casefold()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", text).strip("-")
    return text or fallback


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def domain_of(url: Any) -> str:
    text = as_text(url)
    if not text:
        return ""
    match = re.search(r"https?://([^/]+)", text, flags=re.I)
    host = match.group(1) if match else text.split("/")[0]
    host = host.casefold().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def human_join(items: Iterable[str], max_items: int = 4, empty: str = "无") -> str:
    values = [str(x) for x in items if str(x).strip()]
    if not values:
        return empty
    if len(values) <= max_items:
        return "、".join(values)
    return "、".join(values[:max_items]) + f" 等 {len(values)} 项"


def dedupe_dicts(rows: Iterable[dict], keys: tuple[str, ...]) -> list[dict]:
    seen: set[tuple] = set()
    result: list[dict] = []
    for row in rows:
        signature = tuple(str(row.get(k, "")).casefold().strip() for k in keys)
        if signature in seen:
            continue
        seen.add(signature)
        result.append(row)
    return result
