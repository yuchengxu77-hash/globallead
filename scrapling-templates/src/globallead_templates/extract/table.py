"""Label/value mining.

Industry pages state company facts as label→value pairs, in tables, definition
lists, spec grids or inline ``<strong>Founded:</strong> 2005``. Mining them by
*label vocabulary* rather than by CSS class is what lets a template survive a
re-skin: the classes change, the words do not.

Pairs are collected once per document (or per item scope) and cached by the
engine, so ten fields sharing the same table cost one walk.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Iterable

from scrapling.parser import Selector

from ..dom.document import node_path, node_text

_MAX_SCAN_NODES = 6000
_LABEL_TAGS = ("dt", "th", "label", "strong", "b")

_SEPARATORS = " :：-–—|·,，"


@dataclass(frozen=True)
class LabelValue:
    label: str          # normalised
    raw_label: str
    value: str
    node_path: str
    via: str            # "table" | "dl" | "sibling" | "inline"
    quality: float = 1.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "label": self.raw_label,
            "value": self.value,
            "via": self.via,
            "path": self.node_path,
        }


def norm_label(text: str) -> str:
    value = unicodedata.normalize("NFKC", text).strip().lower()
    value = re.sub(r"[\s\u00a0]+", " ", value)
    value = value.strip(_SEPARATORS)
    value = re.sub(r"[:：]\s*$", "", value)
    return value.strip()


def _clean_value(text: str) -> str:
    value = " ".join(text.split())
    return value.strip(_SEPARATORS).strip()


def _cells(row: Selector) -> list[Selector]:
    try:
        children = list(row.children)
    except Exception:  # pragma: no cover - defensive
        return []
    return [child for child in children if getattr(child, "tag", None) in {"td", "th"}]


def _pair_from_row(row: Selector) -> LabelValue | None:
    cells = _cells(row)
    if len(cells) < 2:
        return None
    label = node_text(cells[0])
    if not (2 <= len(label) <= 60):
        return None
    value = _clean_value(" ".join(node_text(cell) for cell in cells[1:]))
    if not value or norm_label(value) == norm_label(label):
        return None
    return LabelValue(
        label=norm_label(label),
        raw_label=_clean_value(label),
        value=value,
        node_path=node_path(cells[-1]),
        via="table",
        quality=1.0,
    )


def _pair_from_dt(dt: Selector) -> LabelValue | None:
    label = node_text(dt)
    if not (2 <= len(label) <= 60):
        return None
    try:
        values = dt.xpath("following-sibling::dd[1]")
    except Exception:  # pragma: no cover - defensive
        return None
    if not values:
        return None
    value = _clean_value(node_text(values[0]))
    if not value:
        return None
    return LabelValue(
        label=norm_label(label),
        raw_label=_clean_value(label),
        value=value,
        node_path=node_path(values[0]),
        via="dl",
        quality=1.0,
    )


def _pair_from_label_node(node: Selector) -> LabelValue | None:
    label = node_text(node)
    if not (2 <= len(label) <= 42):
        return None
    tag = getattr(node, "tag", "")
    if tag in {"strong", "b", "label"}:
        # Only treat these as labels when something follows inside their parent.
        try:
            parent = node.parent
        except Exception:  # pragma: no cover - defensive
            parent = None
        if parent is None or isinstance(parent, str):
            return None
        parent_text = node_text(parent)
        if len(parent_text) <= len(label) + 1:
            return None
        remainder = parent_text[len(label) :].lstrip(_SEPARATORS).strip()
        if remainder and norm_label(remainder) != norm_label(label):
            return LabelValue(
                label=norm_label(label),
                raw_label=_clean_value(label),
                value=_clean_value(remainder),
                node_path=node_path(parent),
                via="inline",
                quality=0.9,
            )
        return None
    try:
        siblings = node.xpath("following-sibling::*[1]")
    except Exception:  # pragma: no cover - defensive
        return None
    if siblings:
        value = _clean_value(node_text(siblings[0]))
        if value and norm_label(value) != norm_label(label):
            return LabelValue(
                label=norm_label(label),
                raw_label=_clean_value(label),
                value=value,
                node_path=node_path(siblings[0]),
                via="sibling",
                quality=0.95,
            )
    return None


def _pair_from_heading_list(heading: Selector) -> LabelValue | None:
    """A section heading followed by a list is a label/value pair.

    ``<h2>Qualification requirements</h2><ul><li>…</li></ul>`` states a field
    just as plainly as a table row does, and survives re-skins that rename every
    class on the page.
    """
    label = node_text(heading)
    if not (2 <= len(label) <= 42):
        return None
    try:
        siblings = heading.xpath("following-sibling::*[1]")
    except Exception:  # pragma: no cover - defensive
        return None
    if not siblings:
        return None
    sibling = siblings[0]
    if str(getattr(sibling, "tag", "")).lower() not in {"ul", "ol"}:
        return None
    try:
        items = [node_text(item) for item in sibling.css("li")]
    except Exception:  # pragma: no cover - defensive
        return None
    items = [item for item in items if item]
    if not items or len(items) > 30:
        return None
    return LabelValue(
        label=norm_label(label),
        raw_label=_clean_value(label),
        value="；".join(items),
        node_path=node_path(sibling),
        via="heading_list",
        quality=0.95,
    )


def collect_pairs(doc: Any, scope: Selector | None = None, *, max_nodes: int = _MAX_SCAN_NODES) -> list[LabelValue]:
    """Mine every plausible label/value pair in a document or item scope."""
    root = scope if scope is not None else doc.selector
    pairs: list[LabelValue] = []
    seen: set[tuple[str, str]] = set()

    def add(pair: LabelValue | None) -> None:
        if pair is None:
            return
        key = (pair.label, pair.value)
        if key in seen:
            return
        seen.add(key)
        pairs.append(pair)

    scanned = 0

    for row in root.css("tr"):
        scanned += 1
        add(_pair_from_row(row))
        if scanned > max_nodes:
            break

    if scanned <= max_nodes:
        for dt in root.css("dt"):
            scanned += 1
            add(_pair_from_dt(dt))
            if scanned > max_nodes:
                break

    if scanned <= max_nodes:
        for heading in root.css("h2, h3, h4"):
            scanned += 1
            add(_pair_from_heading_list(heading))
            if scanned > max_nodes:
                break

    if scanned <= max_nodes:
        for node in root.css(", ".join(_LABEL_TAGS) + ", span"):
            scanned += 1
            add(_pair_from_label_node(node))
            if scanned > max_nodes:
                break

    return pairs


def row_column_value(row: Selector, aliases: Iterable[str]) -> tuple[LabelValue, float] | None:
    """Resolve a cell of a table row by matching the table's header labels.

    Directory pages are often plain tables: the fact is in the column headed
    "Booth", not in a label/value pair. This reads the header row once and maps
    the requested aliases onto cell positions.
    """
    try:
        tables = row.xpath("ancestor::table[1]")
    except Exception:  # pragma: no cover - defensive
        return None
    if not tables:
        return None
    table = tables[0]
    header_cells: list[Selector] = []
    try:
        header_cells = [cell for cell in table.css("thead th")]
        if not header_cells:
            header_rows = table.css("tr")
            if header_rows:
                header_cells = [cell for cell in header_rows[0].css("th")]
    except Exception:  # pragma: no cover - defensive
        header_cells = []
    if not header_cells:
        return None
    cells = _cells(row)
    if not cells:
        return None
    headers = [norm_label(node_text(cell)) for cell in header_cells]
    ordered = [norm_label(alias) for alias in aliases if alias and alias.strip()]
    for alias in ordered:
        for index, header in enumerate(headers):
            if not header or index >= len(cells):
                continue
            if header == alias or header.startswith(alias) or (len(alias) >= 4 and alias in header):
                value = _clean_value(node_text(cells[index]))
                if value:
                    return (
                        LabelValue(
                            label=header,
                            raw_label=node_text(header_cells[index]),
                            value=value,
                            node_path=node_path(cells[index]),
                            via="table_row",
                            quality=1.0,
                        ),
                        1.0,
                    )
    return None


def find_pair(pairs: Iterable[LabelValue], aliases: Iterable[str]) -> tuple[LabelValue, float] | None:
    """Best pair for the alias list, in author priority order."""
    ordered = [norm_label(alias) for alias in aliases if alias and alias.strip()]
    if not ordered:
        return None
    pool = list(pairs)
    for alias in ordered:
        exact = [pair for pair in pool if pair.label == alias]
        if exact:
            return exact[0], 1.0
    for alias in ordered:
        prefixed = [pair for pair in pool if pair.label.startswith(alias)]
        if prefixed:
            return prefixed[0], 0.92
    for alias in ordered:
        if len(alias) < 3:
            continue
        contained = [pair for pair in pool if alias in pair.label]
        if contained:
            return contained[0], 0.82
    return None
