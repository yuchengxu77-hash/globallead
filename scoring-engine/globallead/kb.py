"""Industry knowledge base loading, alias resolution and supply-chain graph."""

from __future__ import annotations

from collections import deque
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from .errors import KnowledgeBaseError
from .textnorm import compact_text, normalize_text
from .util import deep_merge, read_json

DEFAULT_KB_PATH = Path(__file__).parent / "knowledge" / "knowledge_base.json"

_GENERIC_ALIASES = {
    "parts", "part", "components", "component", "systems", "system",
    "products", "product", "services", "service", "supplier", "manufacturer",
}


class KnowledgeBase:
    """A small, editable industry KB (JSON) with deterministic lookups."""

    def __init__(self, data: dict[str, Any], source: str | None = None):
        self.data = data
        self.source = source or str(DEFAULT_KB_PATH)
        self.version = str(data.get("version", "unknown"))
        self.categories: dict[str, dict] = data.get("categories", {})
        self.customer_types: dict[str, dict] = data.get("customer_types", {})
        self.markets: dict[str, dict] = data.get("markets", {})
        self.industries: dict[str, dict] = data.get("industries", {})
        self.confidence_config: dict = data.get("confidence", {})
        self.priority_config: dict = data.get("priority", {})
        self.synonyms: dict[str, str] = data.get("synonyms", {})
        self.signal_types: dict[str, dict] = data.get("signal_types", {})
        self.source_reliability: dict[str, float] = data.get("source_reliability", {})
        self._validate()

        self._alias_index: list[tuple[str, str, float]] = []
        for category_id, category in self.categories.items():
            for alias in category.get("aliases", []):
                compact = compact_text(alias)
                if len(compact) < 4 or compact in _GENERIC_ALIASES:
                    continue
                words = len(normalize_text(alias).split())
                score = len(compact) + 2.0 * max(1, words)
                self._alias_index.append((compact, category_id, score))
        self._alias_index.sort(key=lambda item: (-item[2], -len(item[0])))

        self._country_index: dict[str, str] = {}
        for code, aliases in data.get("countries", {}).items():
            self._country_index[compact_text(code)] = code
            for alias in aliases:
                self._country_index[compact_text(alias)] = code

        self._type_alias_index: dict[str, str] = {}
        for type_id, info in self.customer_types.items():
            self._type_alias_index[compact_text(type_id)] = type_id
            self._type_alias_index[compact_text(info.get("label_en", ""))] = type_id
            self._type_alias_index[compact_text(info.get("label_zh", ""))] = type_id
        for alias, type_id in data.get("target_type_aliases", {}).items():
            self._type_alias_index[compact_text(alias)] = type_id

        self._reverse_downstream: dict[str, set[str]] = {
            category_id: set() for category_id in self.categories
        }
        for category_id, category in self.categories.items():
            for downstream in category.get("downstream", []):
                self._reverse_downstream.setdefault(downstream, set()).add(category_id)

        self._downstream_cache: dict[tuple[str, str, int], tuple[int, list[str]] | None] = {}

    # ------------------------------------------------------------------ load
    @classmethod
    def load(cls, path: str | Path | None = None) -> "KnowledgeBase":
        """Load the bundled KB, optionally overlaying a custom JSON file.

        An overlay can add categories/markets or replace weights without
        copying the whole knowledge base. It is deep-merged, so lists such as
        aliases are replaced by an overlay when supplied.
        """
        data = read_json(DEFAULT_KB_PATH)
        source = DEFAULT_KB_PATH.name
        if path:
            overlay = read_json(path)
            if not isinstance(overlay, dict):
                raise KnowledgeBaseError("Knowledge base overlay must be a JSON object")
            data = deep_merge(data, overlay)
            source = f"{DEFAULT_KB_PATH.name} + {Path(path).name}"
        return cls(data, source=source)

    def _validate(self) -> None:
        if not self.categories:
            raise KnowledgeBaseError("Knowledge base has no categories")
        for category_id, category in self.categories.items():
            for field in ("label_en", "label_zh", "layer", "sector"):
                if field not in category:
                    raise KnowledgeBaseError(f"Category {category_id!r} is missing {field!r}")
            for downstream in category.get("downstream", []):
                if downstream not in self.categories:
                    raise KnowledgeBaseError(
                        f"Category {category_id!r} points to unknown downstream {downstream!r}"
                    )
        for type_id, info in self.customer_types.items():
            if "role" not in info or "family" not in info:
                raise KnowledgeBaseError(f"Customer type {type_id!r} lacks role/family")
        dimensions = self.confidence_config.get("dimension_weights", {})
        if dimensions and abs(sum(dimensions.values()) - 1.0) > 0.02:
            raise KnowledgeBaseError("Confidence dimension weights must sum to 1.0")

    # -------------------------------------------------------------- labels
    def category_label(self, category_id: str | None, language: str = "zh") -> str:
        if not category_id:
            return "未知品类" if language == "zh" else "unknown category"
        category = self.categories.get(category_id, {})
        key = "label_zh" if language == "zh" else "label_en"
        return str(category.get(key, category_id))

    def type_label(self, type_id: str | None, language: str = "zh") -> str:
        if not type_id or type_id not in self.customer_types:
            return "未知企业类型" if language == "zh" else "unknown company type"
        info = self.customer_types[type_id]
        key = "label_zh" if language == "zh" else "label_en"
        return str(info.get(key, type_id))

    def signal_label(self, signal_id: str | None, language: str = "zh") -> str:
        info = self.signal_types.get(signal_id or "", {})
        key = "label_zh" if language == "zh" else "label_en"
        return str(info.get(key, signal_id or ("其他信号" if language == "zh" else "other")))

    def market_label(self, code: str | None, language: str = "zh") -> str:
        if not code:
            return "未知国家" if language == "zh" else "unknown country"
        info = self.markets.get(code, {})
        key = "name_zh" if language == "zh" else "name_en"
        return str(info.get(key, code))

    # ------------------------------------------------------------ category
    def infer_category(self, text: object) -> dict[str, Any] | None:
        compact = compact_text(text)
        if not compact:
            return None
        best: tuple[float, str, str] | None = None
        for alias, category_id, score in self._alias_index:
            if alias in compact and (best is None or score > best[0]):
                best = (score, category_id, alias)
        if best is None or best[0] < 6:
            return None
        return {
            "category": best[1],
            "score": round(best[0], 2),
            "matched_alias": best[2],
        }

    def category_candidates(self, text: object, limit: int = 3) -> list[dict[str, Any]]:
        compact = compact_text(text)
        if not compact:
            return []
        found: dict[str, tuple[float, str]] = {}
        for alias, category_id, score in self._alias_index:
            if alias in compact and score > found.get(category_id, (0.0, ""))[0]:
                found[category_id] = (score, alias)
        rows = [
            {"category": cat, "score": round(score, 2), "matched_alias": alias}
            for cat, (score, alias) in found.items()
        ]
        rows.sort(key=lambda row: -row["score"])
        return rows[:limit]

    def category_sector(self, category_id: str | None) -> str:
        if not category_id:
            return "unknown"
        return str(self.categories.get(category_id, {}).get("sector", "unknown"))

    def category_applications(self, category_id: str | None) -> list[str]:
        if not category_id:
            return []
        return [str(x) for x in self.categories.get(category_id, {}).get("applications", [])]

    def category_hs_prefixes(self, category_id: str | None) -> list[str]:
        if not category_id:
            return []
        return [str(x) for x in self.categories.get(category_id, {}).get("hs_prefixes", [])]

    # ------------------------------------------------------------ graph
    def downstream_path(
        self, from_category: str, to_category: str, max_depth: int = 3
    ) -> tuple[int, list[str]] | None:
        if from_category == to_category:
            return 0, [from_category]
        if from_category not in self.categories or to_category not in self.categories:
            return None
        cache_key = (from_category, to_category, max_depth)
        if cache_key in self._downstream_cache:
            return self._downstream_cache[cache_key]
        queue: deque[tuple[str, list[str]]] = deque([(from_category, [from_category])])
        visited = {from_category}
        result: tuple[int, list[str]] | None = None
        while queue:
            current, path = queue.popleft()
            if len(path) - 1 >= max_depth:
                continue
            for nxt in self.categories[current].get("downstream", []):
                if nxt in visited:
                    continue
                new_path = path + [nxt]
                if nxt == to_category:
                    result = (len(new_path) - 1, new_path)
                    queue.clear()
                    break
                visited.add(nxt)
                queue.append((nxt, new_path))
        self._downstream_cache[cache_key] = result
        return result

    def upstream_path(
        self, from_category: str, to_category: str, max_depth: int = 3
    ) -> tuple[int, list[str]] | None:
        """Path from ``from_category`` upstream to a supplying category."""
        if from_category == to_category:
            return 0, [from_category]
        if to_category not in self._reverse_downstream:
            return None
        queue: deque[tuple[str, list[str]]] = deque([(from_category, [from_category])])
        visited = {from_category}
        while queue:
            current, path = queue.popleft()
            if len(path) - 1 >= max_depth:
                continue
            for prev in self._reverse_downstream.get(current, set()):
                if prev in visited:
                    continue
                new_path = path + [prev]
                if prev == to_category:
                    return len(new_path) - 1, new_path
                visited.add(prev)
                queue.append((prev, new_path))
        return None

    def relation(self, user_category: str | None, candidate_category: str | None) -> dict[str, Any]:
        if not user_category or not candidate_category:
            return {"kind": "unknown", "distance": None, "path": []}
        if user_category == candidate_category:
            return {"kind": "same", "distance": 0, "path": [user_category]}
        down = self.downstream_path(user_category, candidate_category)
        if down:
            return {
                "kind": "downstream",
                "distance": down[0],
                "path": down[1],
            }
        up = self.upstream_path(user_category, candidate_category)
        if up:
            return {
                "kind": "upstream",
                "distance": up[0],
                "path": up[1],
            }
        user_sector = self.category_sector(user_category)
        candidate_sector = self.category_sector(candidate_category)
        if user_sector == candidate_sector and user_sector in {"automotive", "industrial"}:
            return {"kind": "same_sector", "distance": None, "path": []}
        if "cross" in {user_sector, candidate_sector}:
            user_apps = set(self.category_applications(user_category))
            candidate_apps = set(self.category_applications(candidate_category))
            if {"automotive", "industrial"} & (user_apps & candidate_apps):
                return {"kind": "same_sector", "distance": None, "path": []}
        return {"kind": "unrelated", "distance": None, "path": []}

    # ---------------------------------------------------------- countries
    def normalize_country(self, value: object) -> str | None:
        text = str(value or "").strip()
        if not text:
            return None
        compact = compact_text(text)
        if compact in self._country_index:
            return self._country_index[compact]
        upper = text.upper()
        if upper in self.markets:
            return upper
        if len(upper) == 2 and upper.isascii() and upper.isalpha():
            return upper
        return None

    def market_profile(self, code: str | None) -> dict[str, Any]:
        return self.markets.get(code or "", {})

    def same_region(self, left: str | None, right: str | None) -> bool:
        left_region = self.markets.get(left or "", {}).get("region")
        right_region = self.markets.get(right or "", {}).get("region")
        return bool(left_region and right_region and left_region == right_region)

    def region_of(self, code: str | None) -> str | None:
        return self.markets.get(code or "", {}).get("region")

    def normalize_market(self, value: object) -> str | None:
        """Normalise a country code or market-region alias."""
        code = self.normalize_country(value)
        if code:
            return code
        compact = compact_text(value)
        for region, aliases in self.data.get("region_aliases", {}).items():
            if compact in {compact_text(region), *(compact_text(a) for a in aliases)}:
                return region
        return None

    # ------------------------------------------------------------- types
    def normalize_customer_type(self, value: object) -> str | None:
        if not value:
            return None
        text = str(value).strip()
        if text in self.customer_types:
            return text
        return self._type_alias_index.get(compact_text(text))

    def normalize_target_types(self, values: Iterable[object]) -> tuple[list[str], list[str]]:
        normalized: list[str] = []
        unknown: list[str] = []
        for value in values:
            type_id = self.normalize_customer_type(value)
            if type_id:
                if type_id not in normalized:
                    normalized.append(type_id)
            elif str(value).strip():
                unknown.append(str(value).strip())
        return normalized, unknown

    def type_info(self, type_id: str | None) -> dict[str, Any]:
        return self.customer_types.get(type_id or "", {})

    # ------------------------------------------------------------ signals
    def signal_info(self, signal_id: str | None) -> dict[str, Any]:
        return self.signal_types.get(signal_id or "", self.signal_types.get("other", {}))

    def source_reliability_value(self, source_type: str | None, verified: bool = False) -> float:
        base = float(self.source_reliability.get(source_type or "unknown", 0.2))
        if verified:
            base = min(0.99, base + 0.04)
        return base

    # ----------------------------------------------------------- weights
    def industry_profile(self, industry: str | None = None) -> dict[str, Any]:
        industry_id = industry or self.data.get("default_industry", "industrial_auto_parts")
        if industry_id not in self.industries:
            raise KnowledgeBaseError(
                f"Unknown industry {industry_id!r}; available: {sorted(self.industries)}"
            )
        return self.industries[industry_id]

    def weights_for_industry(self, industry: str | None = None) -> dict[str, float]:
        profile = self.industry_profile(industry)
        return {k: float(v) for k, v in profile.get("weights", {}).items()}

    def dimension_weights(self) -> dict[str, float]:
        return {
            k: float(v)
            for k, v in self.confidence_config.get("dimension_weights", {}).items()
        }


@lru_cache(maxsize=4)
def load_knowledge_base(path: str | None = None) -> KnowledgeBase:
    return KnowledgeBase.load(path)
