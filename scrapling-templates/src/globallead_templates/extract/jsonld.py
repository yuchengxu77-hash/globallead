"""JSON-LD handling.

Sites increasingly ship their company facts as ``schema.org`` JSON-LD, which is
the most stable data source a template can use: it survives re-skinning. This
module flattens the graph and resolves a deliberately small path grammar:

``legalName``                      a plain key
``address.addressLocality``        nested objects
``sameAs[*]``                      every element of a list
``brand[0].name``                  an indexed element
``@id``                            identifiers

No JSONPath engine, no expressions: just keys, dots and cardinality suffixes.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable

_STRUCTURAL_KEYS = {
    "@graph",
    "mainEntity",
    "mainEntityOfPage",
    "publisher",
    "provider",
    "author",
    "itemListElement",
    "item",
    "member",
    "memberOf",
    "about",
    "subjectOf",
    "hasPart",
    "isPartOf",
    "department",
    "employee",
    "founder",
    "brand",
    "offers",
    "address",
    "geo",
    "contactPoint",
    "aggregateRating",
    "makesOffer",
    "areaServed",
    "parentOrganization",
    "subOrganization",
}

_SEGMENT = re.compile(r"^([^\[\]]+)(?:\[(\*|\d+)\])?$")


def _clean_block(raw: str) -> str:
    text = raw.strip()
    if text.startswith("<!--"):
        text = text[4:]
    if text.endswith("-->"):
        text = text[:-3]
    text = text.strip()
    if text.startswith("<![CDATA["):
        text = text[9:]
    if text.endswith("]]>"):
        text = text[:-3]
    return text.strip()


def _walk(value: Any, out: list[dict[str, Any]], depth: int = 0) -> None:
    if depth > 12:
        return
    if isinstance(value, list):
        for item in value:
            _walk(item, out, depth + 1)
        return
    if not isinstance(value, dict):
        return
    if value.get("@type"):
        out.append(value)
    for key, child in value.items():
        if key in _STRUCTURAL_KEYS:
            _walk(child, out, depth + 1)


def flatten_blocks(blocks: Iterable[str]) -> list[dict[str, Any]]:
    """Parse every ``application/ld+json`` block into one flat node list."""
    nodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for block in blocks:
        text = _clean_block(block)
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            # Some sites concatenate two objects without an array wrapper.
            try:
                payload = json.loads(f"[{text}]")
            except json.JSONDecodeError:
                continue
        before = len(nodes)
        _walk(payload, nodes)
        # De-duplicate identical nodes produced by nested containers.
        for node in nodes[before:]:
            fingerprint = json.dumps(node, sort_keys=True, ensure_ascii=False, default=str)
            if fingerprint in seen:
                nodes.remove(node)
            else:
                seen.add(fingerprint)
    return nodes


def type_names(node: dict[str, Any]) -> list[str]:
    raw = node.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, str)]
    return []


def matches_type(node: dict[str, Any], wanted: str | None) -> bool:
    if not wanted:
        return True
    wanted_types = {
        item.strip().lower() for item in wanted.split(",") if item.strip()
    }
    return any(name.lower() in wanted_types for name in type_names(node))


def find_nodes(nodes: Iterable[dict[str, Any]], ld_type: str | None = None) -> list[dict[str, Any]]:
    return [node for node in nodes if matches_type(node, ld_type)]


def _unwrap(value: Any) -> list[Any]:
    """Turn a JSON-LD value into a list of scalars, following @value/@id."""
    if isinstance(value, list):
        out: list[Any] = []
        for item in value:
            out.extend(_unwrap(item))
        return out
    if isinstance(value, dict):
        if "@value" in value:
            return _unwrap(value["@value"])
        if "@id" in value and len(value) <= 2:
            return [value["@id"]]
        for key in ("name", "@id", "value"):
            if key in value:
                return _unwrap(value[key])
        return []
    if value is None:
        return []
    return [value]


def resolve_path(node: dict[str, Any], path: str) -> list[Any]:
    """Resolve a dotted path with optional ``[n]`` / ``[*]`` suffixes."""
    current: list[Any] = [node]
    for raw_segment in path.split("."):
        raw_segment = raw_segment.strip()
        if not raw_segment:
            continue
        match = _SEGMENT.match(raw_segment)
        if not match:
            return []
        key, selector = match.group(1), match.group(2)
        next_values: list[Any] = []
        for item in current:
            if not isinstance(item, dict):
                continue
            child = item.get(key)
            if child is None:
                continue
            if isinstance(child, list):
                if selector is None:
                    next_values.extend(child)
                elif selector == "*":
                    next_values.extend(child)
                else:
                    index = int(selector)
                    if index < len(child):
                        next_values.append(child[index])
            else:
                next_values.append(child)
        current = next_values
        if not current:
            return []
    scalars: list[Any] = []
    for item in current:
        scalars.extend(_unwrap(item))
    return scalars


def scalar_values(node: dict[str, Any], path: str) -> list[str]:
    """Resolved values as clean strings, empty strings dropped."""
    out: list[str] = []
    for item in resolve_path(node, path):
        if isinstance(item, bool):
            text = "true" if item else "false"
        elif isinstance(item, (int, float)):
            text = str(item)
        elif isinstance(item, str):
            text = item.strip()
        else:
            continue
        if text:
            out.append(text)
    return out
