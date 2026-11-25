"""HTML access through Scrapling."""

from .document import HtmlDocument, SourceDescriptor, node_attr, node_html, node_path, node_text
from .locale import LocaleGuess, LocaleSignal, detect_locale, locale_matches, normalize_locale

__all__ = [
    "HtmlDocument",
    "LocaleGuess",
    "LocaleSignal",
    "SourceDescriptor",
    "detect_locale",
    "locale_matches",
    "node_attr",
    "node_html",
    "node_path",
    "node_text",
    "normalize_locale",
]
