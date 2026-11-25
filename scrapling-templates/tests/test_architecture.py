"""Architectural invariants: no network, no code execution, no database.

These are the promises the integration relies on, so they are tested by scanning
the source rather than by trusting review.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

FORBIDDEN_MODULES = {
    "requests",
    "httpx",
    "aiohttp",
    "urllib3",
    "socket",
    "playwright",
    "selenium",
    "scrapy",
    "sqlite3",
    "psycopg2",
    "sqlalchemy",
    "pymongo",
    "redis",
    "os",  # no shell escapes from the library
    "subprocess",
}

FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}


def source_files(repo_root: Path) -> list[Path]:
    return sorted((repo_root / "src" / "globallead_templates").rglob("*.py"))


def test_no_network_or_database_imports(repo_root):
    offenders: list[str] = []
    for path in source_files(repo_root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in FORBIDDEN_MODULES:
                        offenders.append(f"{path.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                if root in FORBIDDEN_MODULES:
                    offenders.append(f"{path.name}: from {node.module} import ...")
    assert not offenders, offenders


def test_no_scrapling_fetchers(repo_root):
    offenders = []
    for path in source_files(repo_root):
        text = path.read_text(encoding="utf-8")
        if re.search(r"scrapling\.fetchers|StealthyFetcher|DynamicFetcher|\bFetcher\b", text):
            offenders.append(path.name)
    assert not offenders, offenders


def test_no_dynamic_execution(repo_root):
    offenders: list[str] = []
    for path in source_files(repo_root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_CALLS:
                    offenders.append(f"{path.name}:{node.lineno} {node.func.id}()")
    assert not offenders, offenders


def test_fetching_is_never_enabled(repo_root):
    text = (repo_root / "src/globallead_templates/dom/document.py").read_text(encoding="utf-8")
    assert "allow_fetching: bool = False" in text


def test_templates_only_declare_known_sources(repo_root):
    from globallead_templates.config.loader import discover_templates, load_template
    from globallead_templates.config.models import Strategy

    allowed = set(Strategy.model_fields["source"].annotation.__args__)
    for path in discover_templates():
        config = load_template(path)
        for field in config.fields:
            for strategy in field.strategies:
                assert strategy.source in allowed, f"{path.name}: {strategy.source}"
