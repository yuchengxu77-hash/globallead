"""The extraction engine.

A compiled template walks its fields in order. For each field it tries the
declared strategies one by one until a value both normalises and validates. Failures
are recorded, not swallowed; when a later strategy disagrees with the winner the
disagreement becomes a conflict on the document instead of being overwritten.

Everything here is deterministic. No network, no code execution, no model calls.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

from scrapling.parser import Selector

from ..config.models import FieldSpec, Strategy, TemplateConfig
from ..dom.document import HtmlDocument, node_attr, node_html, node_text
from ..dom.locale import LocaleGuess, detect_locale
from ..errors import StrategyError, TemplateValidationError
from ..evidence.models import FieldEvidence, RejectedAttempt
from .adaptive import Rescue, anchor_rescue, tag_rescue, text_rescue
from .jsonld import find_nodes, scalar_values
from .regexsafe import MAX_SCAN_CHARS, assert_safe_regex
from .table import LabelValue, collect_pairs, find_pair
from .transforms import (
    OpContext,
    apply_ops,
    clean_scalar,
    compile_ops,
)
from ..output.canonical import is_canonical
from ..validate.fields import FieldValidator
from ..validate.quality import Conflict, QualityReport, aggregate_quality, compute_quality

_ADAPTIVE_FACTOR = {"anchor": 0.78, "text_hint": 0.68, "fallback_tag": 0.58}


@dataclass
class Match:
    value: str | list[str]
    raw: str
    source: str
    selector: str | None = None
    document_path: str | None = None
    confidence: float = 0.9
    adaptive: bool = False
    adaptive_via: str | None = None
    adaptive_score: float | None = None
    note: str | None = None


@dataclass
class CompiledField:
    spec: FieldSpec
    validator: FieldValidator
    ops: list[tuple[str, Any, Any]]
    index: int


@dataclass
class ItemResult:
    index: int
    values: dict[str, Any]
    evidence: dict[str, FieldEvidence]
    quality: QualityReport


@dataclass
class ExtractionResult:
    template: TemplateConfig
    document: HtmlDocument
    locale: LocaleGuess
    values: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, FieldEvidence] = field(default_factory=dict)
    quality: QualityReport = field(default_factory=QualityReport)
    items: list[ItemResult] = field(default_factory=list)
    elapsed_ms: float = 0.0
    conflicts: list[Conflict] = field(default_factory=list)

    def to_dict(self, **kwargs: Any) -> dict[str, Any]:
        from ..output.company import build_document

        return build_document(self).to_dict(**kwargs)

    def to_json(self, **kwargs: Any) -> str:
        from ..output.company import build_document

        return build_document(self).to_json(**kwargs)

    def value(self, key: str) -> Any | None:
        return self.values.get(key)


class _Cache:
    """Per-run caches: label/value pairs, compiled regexes."""

    def __init__(self, doc: HtmlDocument) -> None:
        self.doc = doc
        self._pairs_document: list[LabelValue] | None = None
        self._pairs_scoped: dict[int, list[LabelValue]] = {}
        self._regex: dict[str, Any] = {}

    def pairs(self, scope: Selector | None = None) -> list[LabelValue]:
        if scope is None:
            if self._pairs_document is None:
                self._pairs_document = collect_pairs(self.doc)
            return self._pairs_document
        key = id(scope)
        if key not in self._pairs_scoped:
            self._pairs_scoped[key] = collect_pairs(self.doc, scope)
        return self._pairs_scoped[key]

    def regex(self, pattern: str, ignore_case: bool = True) -> Any:
        import re

        key = f"{int(ignore_case)}:{pattern}"
        if key not in self._regex:
            flags = re.IGNORECASE if ignore_case else 0
            self._regex[key] = re.compile(
                assert_safe_regex(pattern, where="regex_text"), flags
            )
        return self._regex[key]


class TemplateEngine:
    """Compile once, run over many documents."""

    def __init__(self, config: TemplateConfig, *, check_conflicts: bool = True) -> None:
        self.config = config
        self.check_conflicts = check_conflicts
        self.fields: list[CompiledField] = []
        self.document_fields: list[CompiledField] = []
        self.item_fields: list[CompiledField] = []
        self._compile()

    # ------------------------------------------------------------- compilation
    def _compile(self) -> None:
        specs: list[FieldSpec] = []
        for index, spec in enumerate(self.config.fields):
            if not is_canonical(spec.key):
                raise TemplateValidationError(
                    f"template '{self.config.template.id}': field '{spec.key}' is not a canonical path",
                    detail={"hint": "use output.canonical.PATHS or an 'extra.*' key"},
                )
            self._assert_strategy_safety(spec)
            compiled = CompiledField(
                spec=spec,
                validator=FieldValidator(spec),
                ops=compile_ops(spec.normalize, field_key=spec.key),
                index=index,
            )
            specs.append(spec)
            self.fields.append(compiled)
            if self.config.output.mode == "list" and spec.scope == "document":
                self.document_fields.append(compiled)
            else:
                self.item_fields.append(compiled)

    def _assert_strategy_safety(self, spec: FieldSpec) -> None:
        for strategy in spec.strategies:
            if strategy.source == "regex_text" and strategy.pattern:
                assert_safe_regex(strategy.pattern, where=f"{spec.key}.regex_text")
        if spec.checks:
            if spec.checks.pattern:
                assert_safe_regex(spec.checks.pattern, where=f"{spec.key}.validation.pattern")
            for pattern in spec.checks.reject_patterns or []:
                assert_safe_regex(pattern, where=f"{spec.key}.validation.reject_patterns")
        for op in spec.normalize:
            if op.op in {"regex_replace", "regex_extract", "split_list"}:
                pattern = op.args.get("pattern")
                if pattern:
                    assert_safe_regex(pattern, where=f"{spec.key}.{op.op}")

    # ------------------------------------------------------------------ running
    def probe(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        *,
        locale: LocaleGuess | None = None,
        scope: Selector | None = None,
    ) -> int:
        """Count matches for one strategy without running the whole template.

        Used by the proposal layer to decide which blueprint strategies actually
        apply to a given page.
        """
        guess = locale or detect_locale(document)
        cache = _Cache(document)
        try:
            return len(list(self._execute(document, strategy, guess, scope, cache)))
        except Exception:  # pragma: no cover - a probe must never raise
            return 0

    def run(self, document: HtmlDocument | str | bytes, *, url: str | None = None) -> ExtractionResult:
        started = time.perf_counter()
        if not isinstance(document, HtmlDocument):
            if not url:
                raise StrategyError("a source URL is required when passing raw HTML")
            document = HtmlDocument(document, url)
        locale = detect_locale(document)
        cache = _Cache(document)

        if self.config.output.mode == "single":
            values, evidence, conflicts = self._extract_fields(
                document, self.fields, locale, None, cache, prefix=""
            )
            result = ExtractionResult(
                template=self.config,
                document=document,
                locale=locale,
                values=values,
                evidence=evidence,
                quality=compute_quality([f.spec for f in self.fields], evidence, conflicts),
                conflicts=conflicts,
            )
        else:
            result = self._run_list(document, locale, cache)

        result.elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        return result

    def _run_list(self, document: HtmlDocument, locale: LocaleGuess, cache: _Cache) -> ExtractionResult:
        output = self.config.output
        assert output.base_selector is not None
        nodes = document.css(output.base_selector)[: output.max_items]

        document_values, document_evidence, document_conflicts = self._extract_fields(
            document, self.document_fields, locale, None, cache, prefix=""
        )
        items: list[ItemResult] = []
        for index, node in enumerate(nodes):
            values, evidence, conflicts = self._extract_fields(
                document, self.item_fields, locale, node, cache, prefix=f"items[{index}]."
            )
            if not any(item.value is not None for item in evidence.values()):
                continue
            items.append(
                ItemResult(
                    index=index,
                    values=values,
                    evidence=evidence,
                    quality=compute_quality(
                        [f.spec for f in self.item_fields],
                        _plain_evidence(self.item_fields, evidence, prefix=f"items[{index}]."),
                        conflicts,
                    ),
                )
            )

        item_reports = [item.quality for item in items]
        if item_reports:
            quality = aggregate_quality(item_reports, items_total=len(items))
            if self.document_fields:
                doc_quality = compute_quality(
                    [f.spec for f in self.document_fields], document_evidence, document_conflicts
                )
                quality = _merge_document_quality(quality, doc_quality)
        else:
            quality = compute_quality([f.spec for f in self.item_fields], {}, [])

        return ExtractionResult(
            template=self.config,
            document=document,
            locale=locale,
            values=document_values,
            evidence=document_evidence,
            quality=quality,
            items=items,
            conflicts=document_conflicts,
        )

    # ------------------------------------------------------------------- fields
    def _extract_fields(
        self,
        document: HtmlDocument,
        fields: Iterable[CompiledField],
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
        *,
        prefix: str,
    ) -> tuple[dict[str, Any], dict[str, FieldEvidence], list[Conflict]]:
        values: dict[str, Any] = {}
        evidence: dict[str, FieldEvidence] = {}
        conflicts: list[Conflict] = []
        op_ctx = OpContext(doc=document, locale=locale.language)

        for compiled in fields:
            value, record, field_conflicts = self._resolve_field(
                document, compiled, locale, scope, cache, op_ctx
            )
            key = compiled.spec.key
            if value is not None:
                values[key] = value
            record.field = key
            evidence_key = prefix + key
            evidence[evidence_key] = record
            for conflict in field_conflicts:
                conflict.field = evidence_key
                conflicts.append(conflict)
        return values, evidence, conflicts

    def _resolve_field(
        self,
        document: HtmlDocument,
        compiled: CompiledField,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
        op_ctx: OpContext,
    ) -> tuple[Any | None, FieldEvidence, list[Conflict]]:
        spec = compiled.spec
        rejected: list[RejectedAttempt] = []
        winner: tuple[Any, Match, int] | None = None

        for rank, strategy in enumerate(spec.strategies):
            try:
                matches = list(self._execute(document, strategy, locale, scope, cache))
            except Exception as exc:  # a broken strategy must not kill the field
                rejected.append(
                    RejectedAttempt(
                        strategy_rank=rank,
                        source=strategy.source,
                        reason=f"error:{type(exc).__name__}",
                    )
                )
                continue
            if not matches:
                rejected.append(
                    RejectedAttempt(strategy_rank=rank, source=strategy.source, reason="no_match")
                )
                continue
            for match in matches:
                normalized = self._normalize(compiled, match, strategy, op_ctx)
                if normalized in (None, "", []):
                    rejected.append(
                        RejectedAttempt(
                            strategy_rank=rank,
                            source=strategy.source,
                            value=str(match.raw)[:120],
                            reason="empty_after_normalize",
                        )
                    )
                    continue
                outcome = compiled.validator.validate(normalized)
                if not outcome.ok:
                    rejected.append(
                        RejectedAttempt(
                            strategy_rank=rank,
                            source=strategy.source,
                            value=str(normalized)[:120],
                            reason=outcome.reason or "invalid",
                        )
                    )
                    continue
                winner = (outcome.value, match, rank)
                break
            if winner:
                break

        conflicts: list[Conflict] = []
        if winner is None:
            record = FieldEvidence(
                field=spec.key,
                status="missing",
                confidence=0.0,
                rejected=rejected,
                note="required" if spec.required else "no strategy produced a valid value",
            )
            return None, record, conflicts

        value, match, rank = winner
        if self.check_conflicts:
            conflicts = self._collect_conflicts(document, compiled, locale, scope, cache, op_ctx, value, rank, match)

        record = self._make_evidence(document, spec, value, match, rank, rejected, conflicts)
        return value, record, conflicts

    def _collect_conflicts(
        self,
        document: HtmlDocument,
        compiled: CompiledField,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
        op_ctx: OpContext,
        chosen: Any,
        chosen_rank: int,
        chosen_match: Match,
    ) -> list[Conflict]:
        spec = compiled.spec
        alternatives: list[dict[str, Any]] = []
        for rank, strategy in enumerate(spec.strategies):
            if rank <= chosen_rank:
                continue
            try:
                matches = list(self._execute(document, strategy, locale, scope, cache))
            except Exception:
                continue
            for match in matches:
                normalized = self._normalize(compiled, match, strategy, op_ctx)
                if normalized in (None, "", []):
                    continue
                outcome = compiled.validator.validate(normalized)
                if not outcome.ok:
                    continue
                if _same_value(outcome.value, chosen):
                    continue
                if match.confidence < chosen_match.confidence - 0.25:
                    continue
                alternatives.append(
                    {
                        "value": outcome.value,
                        "source": match.source,
                        "confidence": round(match.confidence, 3),
                        "document_path": match.document_path,
                    }
                )
        if not alternatives:
            return []
        return [
            Conflict(
                field=spec.key,
                chosen=chosen,
                chosen_confidence=round(chosen_match.confidence, 3),
                alternatives=alternatives,
            )
        ]

    def _make_evidence(
        self,
        document: HtmlDocument,
        spec: FieldSpec,
        value: Any,
        match: Match,
        rank: int,
        rejected: list[RejectedAttempt],
        conflicts: list[Conflict],
    ) -> FieldEvidence:
        needle = _first_scalar(value) or match.raw
        snippet, start, end, match_start, match_end = _locate_snippet(document.visible_text, needle)
        return FieldEvidence(
            field=spec.key,
            status="conflict" if conflicts else "found",
            value=value,
            raw=(match.raw[:400] if match.raw else None),
            source=match.source,
            selector=match.selector,
            document_path=match.document_path,
            snippet=snippet,
            snippet_start=start,
            snippet_end=end,
            match_start=match_start,
            match_end=match_end,
            confidence=round(match.confidence, 3),
            strategy_rank=rank,
            adaptive=match.adaptive,
            adaptive_via=match.adaptive_via,
            adaptive_score=match.adaptive_score,
            rejected=rejected,
            note=match.note,
        )

    # ------------------------------------------------------------ normalisation
    def _normalize(self, compiled: CompiledField, match: Match, strategy: Strategy, op_ctx: OpContext) -> Any:
        spec = compiled.spec
        raw = match.value
        if isinstance(raw, list):
            if not spec.is_list:
                raw = strategy.join.join(
                    item for item in (clean_scalar(entry) for entry in raw) if item
                )
            else:
                raw = [clean_scalar(item) for item in raw if clean_scalar(item)]
        elif spec.is_list:
            raw = [clean_scalar(raw)] if raw else []
        else:
            raw = clean_scalar(raw)
        if raw in ("", [], None):
            return None
        return apply_ops(raw, compiled.ops, op_ctx, is_list=spec.is_list)

    # ------------------------------------------------------------------ sources
    def _execute(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        # Inside a list item, document-level sources would repeat the page's own
        # organisation on every card. Only the item's own markup may answer.
        if scope is not None and strategy.source in {"jsonld", "meta", "trafilatura", "url"}:
            return
        handler = getattr(self, f"_src_{strategy.source}", None)
        if handler is None:  # pragma: no cover - guarded by the models
            raise StrategyError(f"unsupported source {strategy.source!r}")
        yield from handler(document, strategy, locale, scope, cache)

    def _src_css(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        assert strategy.selector
        nodes = document.css(strategy.selector, scope)
        if nodes:
            yield from self._nodes_to_matches(document, nodes, strategy, scope)
            return
        yield from self._adaptive_matches(document, strategy, scope)

    def _src_xpath(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        assert strategy.xpath
        nodes = document.xpath(strategy.xpath, scope)
        if nodes:
            yield from self._nodes_to_matches(document, nodes, strategy, scope)
            return
        yield from self._adaptive_matches(document, strategy, scope)

    def _src_itemprop(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        assert strategy.itemprop
        if scope is None:
            nodes = document.css(f'[itemprop="{strategy.itemprop}"]')
        else:
            nodes = document.css(f'[itemprop="{strategy.itemprop}"]', scope)
        if scope is None and not nodes:
            nodes = document.css(f'[itemprop="{strategy.itemprop}"]')
        values: list[str] = []
        paths: list[str] = []
        for node in nodes:
            value = _itemprop_value(node)
            if value:
                values.append(value)
                paths.append(_node_path(node))
        if not values:
            return
        if strategy.all:
            yield Match(
                value=values,
                raw=" | ".join(values[:6]),
                source="itemprop",
                selector=f'[itemprop="{strategy.itemprop}"]',
                document_path=paths[0] if paths else None,
                confidence=strategy.confidence,
            )
            return
        index = strategy.index or 0
        if index >= len(values):
            return
        yield Match(
            value=values[index],
            raw=values[index],
            source="itemprop",
            selector=f'[itemprop="{strategy.itemprop}"]',
            document_path=paths[index],
            confidence=strategy.confidence,
        )

    def _nodes_to_matches(
        self,
        document: HtmlDocument,
        nodes: list[Selector],
        strategy: Strategy,
        scope: Selector | None,
    ) -> Iterator[Match]:
        if strategy.all:
            values = [self._extract_value(node, strategy) for node in nodes]
            values = [value for value in values if value]
            if not values:
                return
            yield Match(
                value=values,
                raw=" | ".join(values[:6]),
                source=strategy.source,
                selector=strategy.selector or strategy.xpath,
                document_path=_node_path(nodes[0]),
                confidence=strategy.confidence,
            )
            return
        index = strategy.index or 0
        if index >= len(nodes):
            return
        node = nodes[index]
        value = self._extract_value(node, strategy)
        if not value:
            return
        yield Match(
            value=value,
            raw=value,
            source=strategy.source,
            selector=strategy.selector or strategy.xpath,
            document_path=_node_path(node),
            confidence=strategy.confidence,
        )

    def _extract_value(self, node: Selector, strategy: Strategy) -> str:
        mode = strategy.extract
        if mode == "attr":
            return node_attr(node, strategy.attribute or "") or ""
        if mode == "html":
            return node_html(node)
        if mode == "value":
            return node_attr(node, "value") or node_text(node)
        return node_text(node)

    def _src_meta(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        assert strategy.meta_key
        value = document.meta(strategy.meta_key)
        if not value:
            return
        yield Match(
            value=value,
            raw=value,
            source="meta",
            selector=f'meta["{strategy.meta_key}"]',
            confidence=strategy.confidence * 0.95,
        )

    def _src_jsonld(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        assert strategy.ld_path
        nodes = document.jsonld_nodes
        typed = find_nodes(nodes, strategy.ld_type) if strategy.ld_type else nodes
        confidence = strategy.confidence
        note = None
        if not typed and strategy.ld_type:
            typed = nodes
            confidence *= 0.75
            note = "ld_type_fallback"
        values: list[str] = []
        for node in typed:
            values.extend(scalar_values(node, strategy.ld_path))
        if not values:
            return
        if strategy.all:
            yield Match(
                value=values,
                raw=" | ".join(values[:6]),
                source="jsonld",
                selector=f"jsonld:{strategy.ld_type or '*'}.{strategy.ld_path}",
                confidence=confidence,
                note=note,
            )
            return
        index = strategy.index or 0
        if index >= len(values):
            return
        yield Match(
            value=values[index],
            raw=values[index],
            source="jsonld",
            selector=f"jsonld:{strategy.ld_type or '*'}.{strategy.ld_path}",
            confidence=confidence,
            note=note,
        )

    def _src_table(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        aliases = strategy.locale_labels(locale.language)
        if not aliases:
            aliases = strategy.locale_labels("default")
        if not aliases:
            return
        if scope is not None and str(getattr(scope, "tag", "")).lower() == "tr":
            from .table import row_column_value

            row_hit = row_column_value(scope, aliases)
            if row_hit:
                pair, quality = row_hit
                yield Match(
                    value=pair.value,
                    raw=pair.value,
                    source="table",
                    selector=f"column[{pair.raw_label}]",
                    document_path=pair.node_path,
                    confidence=strategy.confidence * quality,
                    note="table_row",
                )
                return
        pairs = cache.pairs(scope)
        if strategy.all:
            wanted = [alias.lower() for alias in aliases]
            values = [
                pair.value
                for pair in pairs
                if any(pair.label.startswith(alias) or pair.label == alias for alias in wanted)
            ]
            seen: set[str] = set()
            unique = [value for value in values if not (value in seen or seen.add(value))]
            if unique:
                yield Match(
                    value=unique,
                    raw=" | ".join(unique[:6]),
                    source="table",
                    selector="label/value",
                    confidence=strategy.confidence * 0.95,
                )
            return
        found = find_pair(pairs, aliases)
        if not found:
            return
        pair, quality = found
        yield Match(
            value=pair.value,
            raw=pair.value,
            source="table",
            selector=f"label[{pair.raw_label}]",
            document_path=pair.node_path,
            confidence=strategy.confidence * quality,
            note=None if pair.via in {"table", "dl"} else f"via_{pair.via}",
        )

    def _src_trafilatura(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        data = document.trafilatura_data
        if not data:
            return
        raw = data.get(strategy.trafilatura_field or "")
        if isinstance(raw, list):
            values = [str(item).strip() for item in raw if str(item).strip()]
            if not values:
                return
            yield Match(
                value=values,
                raw=" | ".join(values[:6]),
                source="trafilatura",
                selector=f"trafilatura:{strategy.trafilatura_field}",
                confidence=strategy.confidence * 0.9,
            )
            return
        if not raw:
            return
        yield Match(
            value=str(raw),
            raw=str(raw)[:400],
            source="trafilatura",
            selector=f"trafilatura:{strategy.trafilatura_field}",
            confidence=strategy.confidence * 0.9,
        )

    def _src_regex_text(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        assert strategy.pattern
        pattern = cache.regex(strategy.pattern, strategy.ignore_case)
        sources: list[tuple[str, str]] = []
        if scope is not None:
            sources.append((node_text(scope), "item_text"))
        sources.append((document.main_text, "main_text"))
        sources.append((document.visible_text, "visible_text"))
        for text, label in sources:
            if not text:
                continue
            window = text[:MAX_SCAN_CHARS]
            if strategy.all:
                found = pattern.findall(window)
                values = [item if isinstance(item, str) else " ".join(item) for item in found]
                values = [value.strip() for value in values if value and value.strip()]
                if values:
                    yield Match(
                        value=values,
                        raw=" | ".join(values[:6]),
                        source="regex_text",
                        selector=f"regex:{strategy.pattern}",
                        confidence=strategy.confidence * 0.9,
                        note=label,
                    )
                    return
                continue
            match = pattern.search(window)
            if not match:
                continue
            group = strategy.group or 0
            if group > (pattern.groups or 0):
                raise StrategyError(f"regex group {group} > {pattern.groups}")
            value = match.group(group)
            if value:
                yield Match(
                    value=value,
                    raw=match.group(0)[:400],
                    source="regex_text",
                    selector=f"regex:{strategy.pattern}",
                    confidence=strategy.confidence * 0.88,
                    note=label,
                )
                return

    def _src_url(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        parsed = document.parsed_url
        mapping = {
            "host": parsed.netloc,
            "origin": f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else "",
            "path": parsed.path,
            "url": document.url,
            "tld": parsed.netloc.rsplit(".", 1)[-1] if "." in parsed.netloc else "",
        }
        value = mapping.get(strategy.url_field or "url", "")
        if not value:
            return
        yield Match(
            value=value,
            raw=value,
            source="url",
            selector=f"url:{strategy.url_field}",
            confidence=strategy.confidence,
        )

    def _src_literal(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        locale: LocaleGuess,
        scope: Selector | None,
        cache: _Cache,
    ) -> Iterator[Match]:
        if strategy.literal is None:
            return
        value = strategy.literal
        if isinstance(value, list):
            values = [str(item) for item in value if str(item).strip()]
            if not values:
                return
            yield Match(
                value=values,
                raw=" | ".join(values),
                source="literal",
                selector="literal",
                confidence=strategy.confidence,
            )
            return
        text = str(value)
        if not text:
            return
        yield Match(
            value=text,
            raw=text,
            source="literal",
            selector="literal",
            confidence=strategy.confidence,
        )

    # ---------------------------------------------------------------- adaptation
    def _adaptive_matches(
        self,
        document: HtmlDocument,
        strategy: Strategy,
        scope: Selector | None,
    ) -> Iterator[Match]:
        if not strategy.adaptive:
            return
        rescue: Rescue | None = None
        if strategy.anchor:
            candidates = anchor_rescue(document, strategy.anchor, scope=scope)
            rescue = candidates[0] if candidates else None
        if rescue is None and strategy.text_hint:
            candidates = text_rescue(document, strategy.text_hint, scope=scope)
            rescue = candidates[0] if candidates else None
        if rescue is None and strategy.fallback_tag:
            candidates = tag_rescue(document, strategy.fallback_tag, scope=scope)
            rescue = candidates[0] if candidates else None
        if rescue is None:
            return
        value = self._extract_value(rescue.node, strategy)
        if not value:
            return
        factor = _ADAPTIVE_FACTOR.get(rescue.via, 0.6)
        yield Match(
            value=value,
            raw=value,
            source=strategy.source,
            selector=f"adaptive:{rescue.via}",
            document_path=rescue.path,
            confidence=strategy.confidence * factor,
            adaptive=True,
            adaptive_via=rescue.via,
            adaptive_score=round(rescue.score, 1),
            note=";".join(rescue.reasons[:4]) or None,
        )


def _node_path(node: Selector) -> str:
    from ..dom.document import node_path

    return node_path(node)


def _itemprop_value(node: Selector) -> str:
    for attribute in ("content", "datetime", "href", "src", "value"):
        value = node_attr(node, attribute)
        if value:
            if attribute in {"href", "src"}:
                return value
            return value
    return node_text(node)


def _first_scalar(value: Any) -> str:
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value) if value is not None else ""


def _same_value(left: Any, right: Any) -> bool:
    if isinstance(left, list) or isinstance(right, list):
        return [str(item) for item in (left or [])] == [str(item) for item in (right or [])]

    def normalise(value: Any) -> str:
        text = str(value).strip().casefold()
        # "https://x.example/" and "https://x.example" are the same website.
        if text.startswith(("http://", "https://")):
            text = text.rstrip("/")
        return " ".join(text.split())

    return normalise(left) == normalise(right)


def _locate_snippet(
    text: str, needle: str, *, width: int = 70
) -> tuple[str | None, int | None, int | None, int | None, int | None]:
    """Find the value in the visible text and return a citation window + offsets."""
    if not text or not needle:
        return None, None, None, None, None
    needle = " ".join(str(needle).split())
    if not needle or len(needle) > 300:
        return None, None, None, None, None
    haystack = text if len(text) < MAX_SCAN_CHARS else text[:MAX_SCAN_CHARS]
    index = haystack.find(needle)
    if index < 0:
        index = haystack.lower().find(needle.lower())
    if index < 0:
        return None, None, None, None, None
    start = max(0, index - width)
    end = min(len(haystack), index + len(needle) + width)
    snippet = " ".join(haystack[start:end].split())
    return snippet, start, end, index, index + len(needle)


def _plain_evidence(
    fields: Iterable[CompiledField],
    evidence: dict[str, FieldEvidence],
    *,
    prefix: str,
) -> dict[str, FieldEvidence]:
    """Re-key prefixed item evidence back to canonical field names for scoring."""
    out: dict[str, FieldEvidence] = {}
    for compiled in fields:
        key = prefix + compiled.spec.key
        if key in evidence:
            out[compiled.spec.key] = evidence[key]
    return out


def _merge_document_quality(item_quality: QualityReport, document_quality: QualityReport) -> QualityReport:
    """Combine the per-item roll-up with document-level (show.*) fields."""
    total = item_quality.fields_total + document_quality.fields_total
    filled = item_quality.fields_filled + document_quality.fields_filled
    required_total = item_quality.required_total + document_quality.required_total
    required_filled = item_quality.required_filled + document_quality.required_filled
    completeness = filled / total if total else 0.0
    required_ratio = required_filled / required_total if required_total else 1.0
    confidence = (
        (
            item_quality.avg_confidence * item_quality.fields_filled
            + document_quality.avg_confidence * document_quality.fields_filled
        )
        / filled
        if filled
        else 0.0
    )
    score = 0.5 * item_quality.score + 0.5 * (
        0.45 * completeness + 0.25 * required_ratio + 0.30 * confidence
    )
    return item_quality.model_copy(
        update={
            "fields_total": total,
            "fields_filled": filled,
            "fields_invalid": item_quality.fields_invalid + document_quality.fields_invalid,
            "fields_missing": item_quality.fields_missing + document_quality.fields_missing,
            "required_total": required_total,
            "required_filled": required_filled,
            "required_ok": item_quality.required_ok and document_quality.required_ok,
            "completeness": round(completeness, 4),
            "avg_confidence": round(confidence, 4),
            "adaptive_fields": item_quality.adaptive_fields + document_quality.adaptive_fields,
            "invalid_fields": item_quality.invalid_fields + document_quality.invalid_fields,
            "missing_required": item_quality.missing_required + document_quality.missing_required,
            "conflicts": item_quality.conflicts + document_quality.conflicts,
            "score": round(max(0.0, min(1.0, score)), 4),
        }
    )
