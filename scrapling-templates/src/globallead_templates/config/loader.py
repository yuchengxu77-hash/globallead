"""Template loading: YAML/JSON, ``extends`` inheritance, engine compatibility."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

import yaml
from pydantic import ValidationError

from ..errors import (
    TemplateCompatibilityError,
    TemplateLoadError,
    TemplateValidationError,
)
from .models import ENGINE_VERSION, FieldSpec, TemplateConfig

TEMPLATE_DIR = Path(__file__).resolve().parent / ".." / "templates"
TEMPLATE_SUFFIXES = {".yaml", ".yml", ".json"}

_SPEC_CLAUSE = re.compile(r"^(<=|>=|==|<|>)\s*(\d+)\.(\d+)\.(\d+)$")


def parse_version(text: str) -> tuple[int, int, int]:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", text.strip())
    if not match:
        raise TemplateCompatibilityError(f"not a version: {text!r}")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def check_engine_compat(spec: str, engine: str = ENGINE_VERSION) -> None:
    """Raise when the running engine does not satisfy ``requires_engine``."""
    current = parse_version(engine)
    for clause in spec.split(","):
        clause = clause.strip()
        if not clause:
            continue
        match = _SPEC_CLAUSE.match(clause)
        if not match:
            raise TemplateCompatibilityError(f"unsupported engine spec clause: {clause!r}")
        operator, *raw = match.groups()
        wanted = tuple(int(part) for part in raw)
        ok = {
            "<": current < wanted,
            "<=": current <= wanted,
            ">": current > wanted,
            ">=": current >= wanted,
            "==": current == wanted,
        }[operator]
        if not ok:
            raise TemplateCompatibilityError(
                f"template requires engine {spec}, running {engine}"
            )


def _read_document(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover - filesystem guard
        raise TemplateLoadError(f"cannot read template {path}: {exc}") from exc
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            raw = json.loads(text)
        else:
            raw = yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise TemplateLoadError(f"cannot parse template {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise TemplateLoadError(f"template {path} must be a mapping at the top level")
    return raw


_STRATEGY_KEYS = (
    "source",
    "selector",
    "xpath",
    "scope",
    "ld_type",
    "ld_path",
    "meta_key",
    "itemprop",
    "trafilatura_field",
    "url_field",
    "labels",
    "pattern",
    "literal",
    "extract",
    "attribute",
    "all",
    "group",
    "index",
)


def _strategy_signature(strategy: Any) -> str:
    if not isinstance(strategy, dict):
        return repr(strategy)
    return json.dumps(
        {key: strategy.get(key) for key in _STRATEGY_KEYS if key in strategy},
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )


def _merge_field(base_item: dict, child_item: dict) -> dict:
    """Child strategies go first; child normalisers are appended; rest replaced."""
    merged = dict(base_item)
    for key, value in child_item.items():
        if key in {"strategies", "normalize", "validate"}:
            continue
        merged[key] = value
    if "strategies" in child_item:
        base_strategies = list(base_item.get("strategies") or [])
        child_strategies = list(child_item.get("strategies") or [])
        seen = {_strategy_signature(item) for item in child_strategies}
        merged["strategies"] = child_strategies + [
            item for item in base_strategies if _strategy_signature(item) not in seen
        ]
    if "normalize" in child_item:
        merged["normalize"] = list(base_item.get("normalize") or []) + list(
            child_item.get("normalize") or []
        )
    if "validate" in child_item:
        merged["validate"] = child_item["validate"]
    return merged


def _merge_fields(base: list[dict], child: list[dict]) -> list[dict]:
    """Child fields extend base fields with the same key, keeping base order."""
    child_by_key = {item["key"]: item for item in child if isinstance(item, dict) and "key" in item}
    merged: list[dict] = []
    used: set[str] = set()
    for item in base:
        key = item.get("key")
        if key in child_by_key:
            merged.append(_merge_field(item, child_by_key[key]))
            used.add(key)
        else:
            merged.append(item)
    for item in child:
        if isinstance(item, dict) and item.get("key") not in used:
            merged.append(item)
    return merged


def _merge(base: dict[str, Any], child: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in child.items():
        if key in {"extends", "api_version"}:
            result[key] = value
        elif key == "template" and isinstance(value, dict) and isinstance(result.get("template"), dict):
            merged = dict(result["template"])
            merged.update(value)
            result["template"] = merged
        elif key == "fields" and isinstance(value, list) and isinstance(result.get("fields"), list):
            result["fields"] = _merge_fields(result["fields"], value)
        elif key == "output" and isinstance(value, dict) and isinstance(result.get("output"), dict):
            merged = dict(result["output"])
            merged.update(value)
            result["output"] = merged
        else:
            result[key] = value
    return result


def _resolve(raw: dict[str, Any], path: Path, seen: tuple[Path, ...] = ()) -> dict[str, Any]:
    parent_name = raw.get("extends")
    if not parent_name:
        return raw
    parent_path = (path.parent / str(parent_name)).resolve()
    if parent_path in seen:
        raise TemplateLoadError(f"circular 'extends' involving {parent_path.name}")
    if not parent_path.exists():
        raise TemplateLoadError(f"template {path.name} extends missing template {parent_path.name}")
    parent = _resolve(_read_document(parent_path), parent_path, seen + (parent_path,))
    return _merge(parent, raw)


def load_template(path: str | Path) -> TemplateConfig:
    """Load, resolve and validate one template file."""
    path = Path(path).resolve()
    if not path.exists():
        raise TemplateLoadError(f"template not found: {path}")
    raw = _resolve(_read_document(path), path)
    try:
        config = TemplateConfig.model_validate(raw)
    except ValidationError as exc:
        raise TemplateValidationError(
            f"template {path.name} failed validation", detail=exc.errors(include_url=False)
        ) from exc
    check_engine_compat(config.template.requires_engine)
    return config


def load_templates(paths: Iterable[str | Path]) -> list[TemplateConfig]:
    loaded = [load_template(path) for path in paths]
    ids = [item.template.id for item in loaded]
    if len(set(ids)) != len(ids):
        raise TemplateLoadError(f"duplicate template ids: {sorted(ids)}")
    return loaded


def discover_templates(directory: str | Path | None = None) -> list[Path]:
    root = Path(directory) if directory else TEMPLATE_DIR
    if not root.exists():
        raise TemplateLoadError(f"template directory not found: {root}")
    paths = sorted(
        path for path in root.iterdir() if path.suffix.lower() in TEMPLATE_SUFFIXES
    )
    # Files starting with '_' are shared bases, not standalone templates.
    return [path for path in paths if not path.name.startswith("_")]


def fields_by_section(config: TemplateConfig) -> dict[str, list[FieldSpec]]:
    sections: dict[str, list[FieldSpec]] = {}
    for field in config.fields:
        section = field.key.split(".", 1)[0]
        sections.setdefault(section, []).append(field)
    return sections
