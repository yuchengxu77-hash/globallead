"""Adaptive element location.

Two mechanisms, both declarative:

1. **Anchors.** A strategy may carry a fingerprint (tag, attributes, text
   sample, structural path, parent). When the CSS/XPath locator stops matching
   after a re-skin, the anchor is relocated with Scrapling's public
   :meth:`Selector.relocate` and then scored by our own transparent scorer, so
   the evidence can report *why* a node was accepted.
2. **Declared fallbacks.** ``fallback_tag`` (the first ``h1`` inside the main
   content region) and ``text_hint`` (find the text, read its container). These
   are cheap, predictable, and cover the common "class names were regenerated"
   failure without any fingerprint at all.

Accepted candidates are marked ``adaptive`` in the evidence with the score and
the mechanism, so a reviewer can tell a direct hit from a rescued one.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Iterable

from scrapling.parser import Selector

from ..dom.document import node_path, node_text

_STABLE_ATTRS = ("itemprop", "id", "name", "role", "rel", "typeof", "property")
_VOLATILE = ("style", "width", "height", "onclick", "aria-expanded", "tabindex")


@dataclass(frozen=True)
class Rescue:
    node: Selector
    score: float
    via: str
    reasons: tuple[str, ...] = ()

    @property
    def path(self) -> str:
        return node_path(self.node)

    @property
    def text(self) -> str:
        return node_text(self.node)


def _class_tokens(node: Selector) -> set[str]:
    raw = node.attrib.get("class") or ""
    return {token for token in str(raw).split() if token}


def anchor_from_node(node: Selector, *, text_chars: int = 80) -> dict[str, Any]:
    """Build a Scrapling-descriptor-shaped fingerprint for a matched node."""
    attributes: dict[str, str] = {}
    for key, value in (node.attrib or {}).items():
        key = str(key)
        if key.lower() in _VOLATILE:
            continue
        if key == "class" or key in _STABLE_ATTRS or key.startswith("data-"):
            attributes[key] = str(value)
    try:
        parents = [str(item.tag) for item in node.path if not isinstance(item, str)]
    except Exception:  # pragma: no cover - defensive
        parents = []
    path = tuple(reversed(parents)) + (str(getattr(node, "tag", "")),)
    try:
        siblings = tuple(str(item.tag) for item in node.siblings if item is not None)
    except Exception:  # pragma: no cover - defensive
        siblings = ()
    try:
        parent = node.parent
        parent_name = None if parent is None or isinstance(parent, str) else str(parent.tag)
        parent_attribs = (
            {}
            if parent is None or isinstance(parent, str)
            else {str(k): str(v) for k, v in (parent.attrib or {}).items() if str(k) != "class"}
        )
        parent_class = (
            ""
            if parent is None or isinstance(parent, str)
            else str(parent.attrib.get("class") or "")
        )
    except Exception:  # pragma: no cover - defensive
        parent_name, parent_attribs, parent_class = None, {}, ""

    return {
        "tag": str(getattr(node, "tag", "")),
        "attributes": attributes,
        "text": node_text(node)[:text_chars],
        "path": list(path),
        "parent_name": parent_name,
        "parent_attribs": parent_attribs,
        "parent_class": parent_class,
        "siblings": list(siblings[:8]),
        "xpath": node_path(node),
    }


def score_anchor(anchor: dict[str, Any], node: Selector) -> tuple[float, list[str]]:
    """A transparent 0-100 similarity score with human-readable reasons."""
    score = 0.0
    reasons: list[str] = []

    if anchor.get("tag") and str(anchor["tag"]).lower() == str(getattr(node, "tag", "")).lower():
        score += 30
        reasons.append(f"tag:{anchor['tag']}")

    anchor_attrs = anchor.get("attributes") or {}
    node_attrs = {str(k): str(v) for k, v in (node.attrib or {}).items()}

    anchor_classes = set(str(anchor_attrs.get("class") or "").split())
    node_classes = _class_tokens(node)
    if anchor_classes and node_classes:
        overlap = len(anchor_classes & node_classes) / len(anchor_classes | node_classes)
        if overlap:
            score += 25 * overlap
            reasons.append(f"class:{overlap:.2f}")

    for key in _STABLE_ATTRS:
        if key == "id":
            continue
        if anchor_attrs.get(key) and anchor_attrs.get(key) == node_attrs.get(key):
            score += 12
            reasons.append(f"{key}:{node_attrs[key]}")

    anchor_id = anchor_attrs.get("id")
    if anchor_id and anchor_id == node_attrs.get("id"):
        score += 15
        reasons.append(f"id:{anchor_id}")

    anchor_text = anchor.get("text") or ""
    node_text_value = node_text(node)
    text_ratio = 0.0
    if anchor_text and node_text_value:
        text_ratio = SequenceMatcher(
            None, anchor_text.lower(), node_text_value[: len(anchor_text) + 40].lower()
        ).ratio()
        if text_ratio > 0.4:
            score += 25 * text_ratio
            reasons.append(f"text:{text_ratio:.2f}")

    # An exact identity (same tag, same classes, same words) should read as 100.
    class_overlap = 0.0
    if anchor_classes and node_classes:
        class_overlap = len(anchor_classes & node_classes) / len(anchor_classes | node_classes)
    if class_overlap >= 0.9 and text_ratio >= 0.9:
        score += 10
        reasons.append("identity")

    try:
        parent = node.parent
        parent_tag = None if parent is None or isinstance(parent, str) else str(parent.tag)
    except Exception:  # pragma: no cover - defensive
        parent_tag = None
    if anchor.get("parent_name") and parent_tag == anchor["parent_name"]:
        score += 5
        reasons.append(f"parent:{parent_tag}")

    anchor_path = anchor.get("path") or []
    if anchor_path:
        try:
            actual = tuple(reversed([str(item.tag) for item in node.path if not isinstance(item, str)]))
            actual = actual + (str(getattr(node, "tag", "")),)
            if len(actual) == len(anchor_path):
                depth_bonus = 5.0
            elif abs(len(actual) - len(anchor_path)) <= 1:
                depth_bonus = 3.0
            else:
                depth_bonus = 0.0
            if depth_bonus:
                score += depth_bonus
                reasons.append("depth")
        except Exception:  # pragma: no cover - defensive
            pass

    return min(100.0, score), reasons


def _descriptor(anchor: dict[str, Any]) -> dict[str, Any]:
    """Minimal descriptor Scrapling's ``relocate`` understands."""
    return {
        "tag": anchor.get("tag", ""),
        "attributes": anchor.get("attributes") or {},
        "text": anchor.get("text"),
        "path": tuple(anchor.get("path") or ()),
        "parent_name": anchor.get("parent_name"),
        "parent_attribs": anchor.get("parent_attribs") or {},
        "parent_text": None,
        "siblings": tuple(anchor.get("siblings") or ()),
    }


def anchor_rescue(
    doc: Any,
    anchor: dict[str, Any],
    *,
    min_score: float = 55.0,
    scope: Selector | None = None,
) -> list[Rescue]:
    """Relocate an anchor, then keep only candidates our scorer accepts."""
    if not anchor or not anchor.get("tag"):
        return []
    root = scope if scope is not None else doc.selector
    candidates: list[Selector] = []
    if scope is None:
        try:
            # Public Scrapling API: structural relocation across a changed tree.
            relocated = doc.selector.relocate(_descriptor(anchor), percentage=20, selector_type=True)
            candidates = list(relocated or [])
        except Exception:  # pragma: no cover - version tolerant
            candidates = []
    if not candidates:
        # Narrower fallback: same tag anywhere inside the search scope.
        try:
            candidates = root.css(str(anchor["tag"]))[:400]
        except Exception:  # pragma: no cover - defensive
            return []

    scored: list[Rescue] = []
    for node in candidates:
        score, reasons = score_anchor(anchor, node)
        if score >= min_score:
            scored.append(Rescue(node=node, score=score, via="anchor", reasons=tuple(reasons)))
    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:5]


def tag_rescue(doc: Any, tag: str, *, scope: Selector | None = None) -> list[Rescue]:
    """First matching tag inside the main content region, then the document."""
    if not tag:
        return []
    tag = tag.strip().lower()
    out: list[Rescue] = []
    regions = [scope] if scope is not None else [doc.main_root, doc.body()]
    for region in regions:
        if region is None:
            continue
        try:
            nodes = region.css(tag)
        except Exception:  # pragma: no cover - defensive
            nodes = []
        for node in nodes[:3]:
            out.append(Rescue(node=node, score=45.0, via="fallback_tag", reasons=(f"tag:{tag}",)))
        if out:
            break
    return out


def text_rescue(doc: Any, hint: str, *, scope: Selector | None = None) -> list[Rescue]:
    """Find the element whose text contains ``hint``; prefer the tightest match."""
    if not hint or not hint.strip():
        return []
    nodes: list[Selector] = []
    if scope is not None:
        try:
            nodes = [node for node in scope.css("*") if hint.lower() in node_text(node).lower()]
        except Exception:  # pragma: no cover - defensive
            nodes = []
    else:
        nodes = doc.find_by_text(hint, partial=True)[:40]
    scored: list[Rescue] = []
    for node in nodes:
        text = node_text(node)
        score = 50.0
        if text.strip().lower() == hint.strip().lower():
            score = 70.0
        elif text.lower().startswith(hint.lower()):
            score = 62.0
        scored.append(
            Rescue(node=node, score=score, via="text_hint", reasons=(f"text:{hint[:24]}",))
        )
    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:5]


def rank_candidates(candidates: Iterable[Rescue]) -> list[Rescue]:
    return sorted(candidates, key=lambda item: item.score, reverse=True)
