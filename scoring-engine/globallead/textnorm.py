"""Language-tolerant normalisation and weighted similarity.

The engine must compare Chinese supplier profiles with English/German buyer
profiles without downloading a model at runtime. This module therefore uses
normalisation, light stemming, domain synonym expansion and weighted
token/character similarity. It is deliberately deterministic.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from typing import Iterable, Mapping


_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]+")
_LATIN_RE = re.compile(r"[a-z0-9]+(?:[.+#][a-z0-9]+)*")
_PUNCT_RE = re.compile(r"[^0-9a-z\u3400-\u4dbf\u4e00-\u9fff]+")
_SPACE_RE = re.compile(r"\s+")

_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "for", "to", "in", "on", "at", "by",
    "with", "from", "as", "is", "are", "was", "were", "be", "been", "our", "we",
    "your", "you", "their", "this", "that", "these", "those", "it", "its",
    "der", "die", "das", "und", "oder", "fur", "mit", "von", "im", "in", "zu",
    "ein", "eine", "einer", "als", "auf", "bei", "wir", "unser", "unsere",
}

_GENERIC_TERMS = {
    "company", "manufacturer", "supplier", "product", "products", "solution",
    "solutions", "service", "services", "industry", "technology", "engineering",
    "quality", "precision", "global", "leading", "custom", "standard", "system",
    "systems", "part", "parts", "component", "components", "group", "gmbh",
    "ltd", "llc", "inc", "co", "corp", "the", "and", "for", "with", "our",
    "we", "your", "high", "new", "world", "international", "provider", "maker",
    "production", "manufacturing", "industrial", "automotive",
}


def normalize_text(value: object) -> str:
    """Lowercase, fold width, normalise German umlauts and punctuation."""
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = (
        text.replace("ß", "ss")
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("&", " and ")
    )
    text = text.replace("–", "-").replace("—", "-").replace("_", " ")
    text = _PUNCT_RE.sub(" ", text)
    return _SPACE_RE.sub(" ", text).strip()


def compact_text(value: object) -> str:
    """Remove spaces and punctuation; useful for alias matching."""
    return re.sub(r"[^0-9a-z\u3400-\u4dbf\u4e00-\u9fff]+", "", normalize_text(value))


def stem(token: str) -> str:
    """A small, conservative English/German stemmer (not a linguistic model)."""
    if len(token) <= 4 or not token.isalpha():
        return token
    if token.endswith("ies") and len(token) > 5:
        return token[:-3] + "y"
    for suffix in ("ing", "ed"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            base = token[: -len(suffix)]
            if len(base) > 2 and base[-1] == base[-2] and base[-1] not in "aeiou":
                base = base[:-1]
            return base
    if token.endswith("es") and len(token) > 5:
        return token[:-2]
    if token.endswith(("sis", "ss", "us", "is")):
        return token
    if token.endswith("s") and not token.endswith("ss") and len(token) > 4:
        return token[:-1]
    return token


def _cjk_ngrams(run: str) -> list[str]:
    grams: list[str] = []
    if len(run) <= 3:
        grams.append(run)
    for n in (2, 3):
        if len(run) >= n:
            grams.extend(run[i : i + n] for i in range(len(run) - n + 1))
    return grams


def tokenize(
    value: object,
    synonyms: Mapping[str, str] | None = None,
    include_synonyms: bool = True,
) -> list[str]:
    """Return weighted-match tokens.

    Latin tokens are stemmed. CJK runs become 2/3-grams. Known bilingual
    synonym phrases are added as ``syn:<canonical>`` so that, e.g.,
    ``铝合金`` and ``aluminium`` meet at one concept token.
    """
    text = normalize_text(value)
    if not text:
        return []

    tokens: list[str] = []
    for match in _LATIN_RE.finditer(text):
        raw = match.group(0)
        parts = re.split(r"[.+#]", raw)
        for part in parts:
            if not part or part in _STOPWORDS:
                continue
            tokens.append(stem(part))
    for match in _CJK_RE.finditer(text):
        tokens.extend(f"cjk:{gram}" for gram in _cjk_ngrams(match.group(0)))

    if include_synonyms and synonyms:
        for phrase, canonical in synonyms.items():
            if not phrase or not canonical:
                continue
            phrase_norm = str(phrase).casefold()
            if phrase_norm in _STOPWORDS:
                continue
            if phrase_norm in text or compact_text(phrase) in compact_text(text):
                tokens.append(f"syn:{canonical}")
    return tokens


def token_weight(token: str) -> float:
    if token.startswith("cat:"):
        return 2.8
    if token.startswith("syn:"):
        return 2.1
    if token.startswith("cjk:"):
        return 1.0 + 0.08 * len(token[4:])
    if token in _GENERIC_TERMS:
        return 0.28
    weight = 1.0
    if token.isdigit():
        weight = 0.7
    elif len(token) >= 8:
        weight = 1.2
    if token in {"cnc", "oem", "ev", "rfq", "hs", "iso", "iatf", "vda"}:
        weight = 1.5
    return weight


def _vector(tokens: Iterable[str]) -> dict[str, float]:
    counts = Counter(t for t in tokens if t)
    return {
        token: (1.0 + math.log(count)) * token_weight(token)
        for token, count in counts.items()
    }


def _fuzzy_overlap(
    left: Mapping[str, float], right: Mapping[str, float]
) -> tuple[float, int]:
    """Soft intersection for long tokens with a one-character / 0.86 ratio match."""
    common = set(left) & set(right)
    dot = sum(left[t] * right[t] for t in common)
    informative = sum(1 for t in common if token_weight(t) >= 0.5)
    unmatched_left = [t for t in left if t not in common and len(t) >= 6]
    unmatched_right = [t for t in right if t not in common and len(t) >= 6]
    used_right: set[str] = set()
    for ltok in unmatched_left:
        best = None
        best_ratio = 0.0
        for rtok in unmatched_right:
            if rtok in used_right or ltok[:1] != rtok[:1]:
                continue
            ratio = SequenceMatcher(None, ltok, rtok).ratio()
            if ratio > best_ratio:
                best, best_ratio = rtok, ratio
        if best is not None and best_ratio >= 0.86:
            dot += 0.65 * left[ltok] * right[best]
            informative += 1
            used_right.add(best)
    return dot, informative


def similarity(
    left: object,
    right: object,
    synonyms: Mapping[str, str] | None = None,
    category_concepts: Iterable[str] = (),
) -> float:
    """Weighted hybrid similarity in 0..1.

    Token cosine captures shared domain vocabulary; containment prevents a
    short buyer product name being buried by a long description; character
    similarity recovers spelling variants not covered by the synonym map.
    """
    left_text = normalize_text(left)
    right_text = normalize_text(right)
    if not left_text or not right_text:
        return 0.0
    if left_text == right_text:
        return 1.0

    extra = [f"cat:{c}" for c in category_concepts if c]
    left_tokens = tokenize(left_text, synonyms) + extra
    right_tokens = tokenize(right_text, synonyms) + extra
    lvec = _vector(left_tokens)
    rvec = _vector(right_tokens)
    if not lvec or not rvec:
        return 0.0

    dot, informative = _fuzzy_overlap(lvec, rvec)
    lnorm = math.sqrt(sum(v * v for v in lvec.values()))
    rnorm = math.sqrt(sum(v * v for v in rvec.values()))
    cosine = dot / (lnorm * rnorm) if lnorm and rnorm else 0.0
    containment = dot / min(lnorm * lnorm, rnorm * rnorm) if min(lnorm, rnorm) else 0.0
    score = cosine
    if informative >= 2:
        score = max(score, 0.82 * min(containment, 1.0))

    compact_left = compact_text(left_text)
    compact_right = compact_text(right_text)
    if compact_left and compact_right and min(len(compact_left), len(compact_right)) >= 8:
        ratio = SequenceMatcher(None, compact_left, compact_right).ratio()
        length_ratio = min(len(compact_left), len(compact_right)) / max(
            len(compact_left), len(compact_right)
        )
        if ratio >= 0.72 and length_ratio >= 0.45:
            score = max(score, 0.68 * ratio)

    return max(0.0, min(1.0, score))


def overlap_terms(
    left: object,
    right: object,
    synonyms: Mapping[str, str] | None = None,
    limit: int = 10,
) -> list[str]:
    """Human-readable shared concept tokens, most specific first."""
    lvec = _vector(tokenize(left, synonyms))
    rvec = _vector(tokenize(right, synonyms))
    common = sorted(
        set(lvec) & set(rvec),
        key=lambda t: (-token_weight(t), t),
    )
    labels: list[str] = []
    for token in common:
        if token.startswith("syn:"):
            label = token[4:].replace("_", " ")
        elif token.startswith("cjk:"):
            label = token[4:]
        else:
            label = token
        if label and label not in labels:
            labels.append(label)
        if len(labels) >= limit:
            break
    return labels
