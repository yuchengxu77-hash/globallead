"""Conservative regular-expression admission.

Python's :mod:`re` has no execution timeout, so a configuration that can carry a
regex can also carry a denial of service. Rather than pretend we can bound
runtime, we refuse the shapes that cause catastrophic backtracking and cap both
pattern length and the input a pattern may see.

The checks are heuristics, not a proof. They are deliberately blunt: a template
author who needs a rejected shape can split the work into two named ops.
"""

from __future__ import annotations

import re

from ..errors import ConfigSecurityError

MAX_PATTERN_LENGTH = 300
MAX_SCAN_CHARS = 200_000

_BACKREFERENCE = re.compile(r"\\[1-9]")
_NESTED_QUANTIFIER = re.compile(r"\((?![?])[^()]*[*+][^()]*\)\s*[*+{]")
_REPEATED_WILDCARD = re.compile(r"(?:\.\*){2,}|(?:\.\+){2,}")
_RECURSION = re.compile(r"\(\?R\)|\(\?[0-9]|\(\?\(|\(\?>")
_POSSESSIVE_LAZY_STORM = re.compile(r"\((?:[^()]{0,40}[*+]){2,}[^()]{0,40}\)[*+]")


def assert_safe_regex(pattern: str, *, where: str = "pattern") -> str:
    """Raise :class:`ConfigSecurityError` when a pattern is not admissible."""
    if not pattern:
        raise ConfigSecurityError(f"{where} is empty")
    if len(pattern) > MAX_PATTERN_LENGTH:
        raise ConfigSecurityError(
            f"{where} exceeds {MAX_PATTERN_LENGTH} characters",
            detail={"length": len(pattern)},
        )
    for guard, reason in (
        (_BACKREFERENCE, "backreferences"),
        (_NESTED_QUANTIFIER, "nested quantifiers"),
        (_REPEATED_WILDCARD, "repeated wildcards"),
        (_RECURSION, "recursive or atomic groups"),
        (_POSSESSIVE_LAZY_STORM, "stacked quantifiers"),
    ):
        if guard.search(pattern):
            raise ConfigSecurityError(
                f"{where} is rejected: {reason} can backtrack catastrophically",
                detail={"pattern": pattern},
            )
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ConfigSecurityError(f"{where} does not compile: {exc}", detail={"pattern": pattern}) from exc
    return pattern


def bounded_search(pattern: re.Pattern[str], text: str, *, start: int = 0) -> re.Match[str] | None:
    """Search at most :data:`MAX_SCAN_CHARS` characters of input."""
    return pattern.search(text, start, start + MAX_SCAN_CHARS)
