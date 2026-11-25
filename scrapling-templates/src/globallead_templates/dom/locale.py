"""Multi-language page identification.

Every signal keeps its own confidence, and the winning guess carries the full
trail so a reviewer can see *why* a page was read as ``ja-JP`` rather than
``zh-CN``. Templates use ``locale.language`` to pick label vocabularies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable

_LATIN_STOPWORDS: dict[str, tuple[str, ...]] = {
    "en": ("the", "and", "with", "our", "for", "company", "about", "about us", "contact"),
    "de": ("und", "der", "die", "das", "mit", "wir", "über", "unternehmen", "kontakt"),
    "fr": ("et", "le", "la", "les", "avec", "nous", "notre", "entreprise", "contact"),
    "es": ("y", "el", "la", "los", "con", "nuestro", "empresa", "contacto", "sobre"),
    "pt": ("e", "o", "os", "com", "nossa", "empresa", "contato", "sobre"),
    "it": ("e", "il", "la", "con", "nostra", "azienda", "contatti", "chi siamo"),
    "nl": ("en", "het", "de", "met", "ons", "bedrijf", "contact", "over ons"),
    "tr": ("ve", "bir", "ile", "bizim", "şirket", "hakkında", "iletişim"),
    "id": ("dan", "yang", "dengan", "kami", "perusahaan", "tentang", "kontak"),
    "vi": ("và", "của", "với", "chúng", "công ty", "giới thiệu", "liên hệ"),
}

_SCRIPT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ja", re.compile(r"[\u3040-\u309f\u30a0-\u30ff]")),
    ("ko", re.compile(r"[\uac00-\ud7af\u1100-\u11ff]")),
    ("zh", re.compile(r"[\u4e00-\u9fff]")),
    ("ru", re.compile(r"[\u0400-\u04ff]")),
    ("ar", re.compile(r"[\u0600-\u06ff]")),
    ("th", re.compile(r"[\u0e00-\u0e7f]")),
    ("he", re.compile(r"[\u0590-\u05ff]")),
    ("hi", re.compile(r"[\u0900-\u097f]")),
)

_LOCALE_TAG = re.compile(r"^([a-zA-Z]{2,3})(?:[-_]([a-zA-Z]{2}|[a-zA-Z]{4}|\d{3}))?$")


def normalize_locale(raw: str | None) -> str | None:
    """Normalise ``zh_cn``/``zh-hans``/``EN`` to a BCP-47-ish tag."""
    if not raw:
        return None
    raw = raw.strip().replace("_", "-")
    match = _LOCALE_TAG.match(raw)
    if not match:
        return None
    language, region = match.group(1).lower(), match.group(2)
    if not region:
        return language
    if region.isdigit():
        return f"{language}-{region}"
    if len(region) == 4:  # script subtag
        return f"{language}-{region.capitalize()}"
    return f"{language}-{region.upper()}"


@dataclass(frozen=True)
class LocaleSignal:
    code: str
    confidence: float
    source: str
    detail: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "confidence": round(self.confidence, 3),
            "source": self.source,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class LocaleGuess:
    code: str
    language: str
    confidence: float
    signals: tuple[LocaleSignal, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "language": self.language,
            "confidence": round(self.confidence, 3),
            "signals": [signal.as_dict() for signal in self.signals],
        }


def _script_guess(text: str) -> str | None:
    if not text:
        return None
    sample = text[:20000]
    counts = {code: len(pattern.findall(sample)) for code, pattern in _SCRIPT_PATTERNS}
    best_code, best_count = max(counts.items(), key=lambda item: item[1])
    if best_count < 12:
        return None
    total_cjk = counts["zh"] + counts["ja"] + counts["ko"]
    if best_code in {"zh", "ja", "ko"} and total_cjk:
        # Kana and Hangul win over Han characters when present.
        if counts["ja"] >= 3:
            return "ja"
        if counts["ko"] >= 3:
            return "ko"
        return "zh" if counts["zh"] else best_code
    return best_code


def _latin_guess(text: str) -> str | None:
    words = re.findall(r"[a-zà-ÿœßçğışöü]+", text[:20000].lower())
    if len(words) < 20:
        return None
    haystack = " ".join(words)
    scores: dict[str, int] = {}
    for code, stopwords in _LATIN_STOPWORDS.items():
        scores[code] = sum(haystack.count(f" {word} ") for word in stopwords)
    best_code, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score < 3:
        return None
    runner_up = sorted(scores.values(), reverse=True)[1] if len(scores) > 1 else 0
    if best_score <= runner_up:
        return None
    return best_code


def detect_locale(doc: Any) -> LocaleGuess:
    """Inspect a document for language evidence, strongest first."""
    signals: list[LocaleSignal] = []

    def add(raw: str | None, confidence: float, source: str, detail: str | None = None) -> None:
        code = normalize_locale(raw)
        if code:
            signals.append(LocaleSignal(code=code, confidence=confidence, source=source, detail=detail))

    # 1. <html lang>
    for node in doc.css("html[lang]")[:1]:
        add(node.attrib.get("lang"), 0.95, "html_lang")

    # 2. Open Graph locale / content-language
    add(doc.meta("og:locale"), 0.85, "meta_og_locale")
    add(doc.meta("content-language"), 0.8, "meta_content_language")

    # 3. hreflang alternates, only when they agree
    alternates: list[str] = []
    for node in doc.css('link[rel="alternate"][hreflang]'):
        code = normalize_locale(node.attrib.get("hreflang"))
        if code and code != "x-default":
            alternates.append(code)
    unique_alternates = sorted(set(alternates))
    if len(unique_alternates) == 1:
        add(unique_alternates[0], 0.55, "hreflang", "single alternate")
    elif unique_alternates:
        # The page's own language is the first alternate as a weak hint only.
        add(unique_alternates[0], 0.3, "hreflang", f"{len(unique_alternates)} alternates")

    # 4. Trafilatura's own detector, only when the head was silent.
    if not signals:
        language = doc.trafilatura_data.get("language")
        if isinstance(language, str):
            add(language, 0.7, "trafilatura")

    # 5. Text heuristics.
    if not signals:
        text = doc.main_text or doc.visible_text
        scripted = _script_guess(text)
        if scripted:
            add(scripted, 0.6, "script_heuristic")
        else:
            latin = _latin_guess(text)
            if latin:
                add(latin, 0.55, "stopword_heuristic")

    if not signals:
        return LocaleGuess(code="und", language="und", confidence=0.0, signals=())

    # Strongest signal wins; agreeing signals raise confidence slightly.
    best = max(signals, key=lambda signal: signal.confidence)
    language = best.code.split("-")[0]
    agreeing = [signal for signal in signals if signal.code.split("-")[0] == language]
    bonus = min(0.1, 0.03 * (len(agreeing) - 1))
    confidence = min(0.99, best.confidence + bonus)
    return LocaleGuess(code=best.code, language=language, confidence=confidence, signals=tuple(signals))


def locale_matches(guess: LocaleGuess, wanted: Iterable[str]) -> bool:
    wanted_set = {normalize_locale(item) or item for item in wanted}
    return guess.code in wanted_set or guess.language in {code.split("-")[0] for code in wanted_set}
