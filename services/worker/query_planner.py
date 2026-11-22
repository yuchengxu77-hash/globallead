import re
import unicodedata
from dataclasses import dataclass
from itertools import product
from typing import Protocol

from query_vocabulary import BUYERS, INDUSTRIES, VERSION

QUERY_LIMIT = 4


def clean(text: str) -> str:
    value = " ".join(unicodedata.normalize("NFKC", text).split()).casefold()
    if (
        not value or len(value) > 160 or not any(c.isalnum() for c in value)
        or any(unicodedata.category(c).startswith("C") for c in text)
    ):
        raise ValueError("Invalid query component")
    return value


@dataclass(frozen=True)
class QueryVariant:
    query_text: str
    normalized_query: str
    target_country: str
    language: str
    customer_type: str
    generation_method: str
    generation_version: str
    sequence: int


class FutureAIQueryPlanner(Protocol):
    def plan(self, product_keyword: str, target_countries: tuple[str, ...],
             target_customer_types: tuple[str, ...], *, language: str = "en",
             industry: str | None = None, synonyms: tuple[str, ...] = ()) -> list[QueryVariant]: ...


class RuleBasedQueryPlanner:
    def plan(self, product_keyword: str, target_countries: tuple[str, ...],
             target_customer_types: tuple[str, ...], *, language: str = "en",
             industry: str | None = None, synonyms: tuple[str, ...] = ()) -> list[QueryVariant]:
        keyword = clean(product_keyword)
        language = language.strip().lower()
        if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z]{2})?", language):
            raise ValueError("Invalid language")
        countries = sorted({clean(country) for country in target_countries})
        buyers = sorted({clean(buyer) for buyer in target_customer_types})
        if not countries or not buyers or (industry is not None and industry not in INDUSTRIES):
            raise ValueError("Invalid market, buyer types or industry")
        terms = INDUSTRIES.get(industry, ()) if industry else next(
            (words for words in INDUSTRIES.values() if keyword in words), (),
        )
        options = dict.fromkeys((keyword, *terms, *(clean(word) for word in synonyms)))
        variants = []
        seen = set()
        for term, country, buyer in product(options, countries, buyers):
            query = f"{term} {BUYERS.get(buyer, buyer)} {country}"
            scope = query, country, buyer
            if scope in seen:
                continue
            seen.add(scope)
            variants.append(QueryVariant(query, query, country, language, buyer, "rules", VERSION, len(variants) + 1))
            if len(variants) == QUERY_LIMIT:
                break
        return variants
