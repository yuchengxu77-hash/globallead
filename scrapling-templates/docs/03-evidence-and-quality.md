# 03 · Evidence and quality

## 1. Why evidence is a first-class object

A lead record is only as good as its provenance. Every field therefore carries a citation
that a reviewer can check without re-running the extraction:

* which strategy won, and where in the DOM it matched;
* the exact text that was read, plus a ±70-character window and its offsets;
* every attempt that failed, with a reason code;
* a confidence value that separates a JSON-LD fact from a rescued guess.

The evidence map is always present, including for missing fields.

## 2. `FieldEvidence`

| field | meaning |
| --- | --- |
| `field` | canonical path, e.g. `company.legal_name` |
| `status` | `found` · `missing` · `invalid` · `conflict` |
| `value` | the accepted value (typed) |
| `raw` | matched text before normalisation (≤ 400 chars) |
| `source` | `jsonld`, `css`, `xpath`, `meta`, `itemprop`, `table`, `trafilatura`, `regex_text`, `url`, `literal` |
| `selector` | the locator that matched, or `adaptive:<via>` |
| `document_path` | absolute XPath of the matched node |
| `snippet` | ±70 chars of visible text around the value |
| `snippet_start` / `snippet_end` | offsets of that window in `visible_text` |
| `match_start` / `match_end` | offsets of the **value itself** in `visible_text` |
| `confidence` | 0–1, see §3 |
| `strategy_rank` | 0 = the template's first choice (used by the fallback metric) |
| `adaptive` / `adaptive_via` / `adaptive_score` | set when a rescue produced the value |
| `rejected` | list of `{strategy_rank, source, value, reason}` |
| `note` | e.g. `main_text`, `table_row`, `ld_type_fallback` |

Evidence keys in list mode are prefixed by item: `items[0].company.legal_name`, while the
item's own `evidence` map uses plain field keys.

## 3. Confidence

Confidence is a product, not a guess:

```
confidence = strategy.confidence            # author's trust in the locator
           × source_quality                 # table match quality, ld_type fallback, ...
           × adaptation_factor              # 1.0 direct, 0.78 anchor, 0.68 text hint, 0.58 tag
```

| mechanism | factor |
| --- | --- |
| direct match | 1.00 |
| anchor relocation | 0.78 |
| text-hint rescue | 0.68 |
| tag fallback | 0.58 |
| `ld_type` fallback | 0.75 |
| table exact / prefix / substring | 1.00 / 0.92 / 0.82 |
| Trafilatura metadata | 0.90 |

A rescued value is always trusted less than a direct one, and the evidence says which
mechanism produced it.

## 4. Rejections and conflicts

**Rejection** — a strategy matched but the value failed normalisation or validation:

```json
"rejected": [
  {"strategy_rank": 0, "source": "css", "value": "Home", "reason": "rejected_pattern"},
  {"strategy_rank": 1, "source": "table", "reason": "no_match"}
]
```

The engine then tries the next strategy. A field is never filled with a value that failed
its own rules.

**Conflict** — after a winner is chosen, the remaining strategies are still probed. When
one produces a *different* valid value with confidence within 0.25 of the winner, the
document records:

```json
{
  "field": "company.legal_name",
  "chosen": "ACME Legal Ltd.",
  "chosen_confidence": 0.98,
  "alternatives": [
    {"value": "ACME", "source": "css", "confidence": 0.9, "document_path": "/html/body/h1"}
  ]
}
```

The winner is kept (higher confidence, earlier strategy), the disagreement is exposed, and
the evidence status becomes `conflict`. Downstream can choose to hold such records for
review. Comparing values ignores URL trailing slashes, whitespace and case, so
`https://x.example/` and `https://x.example` are not a conflict.

## 5. Quality report

```json
{
  "fields_total": 23,
  "fields_filled": 17,
  "fields_invalid": 1,
  "fields_missing": 5,
  "required_total": 1,
  "required_filled": 1,
  "required_ok": true,
  "completeness": 0.739,
  "weighted_completeness": 0.751,
  "avg_confidence": 0.93,
  "adaptive_fields": [],
  "invalid_fields": ["company.address.postal_code"],
  "missing_required": [],
  "conflicts": [],
  "score": 0.841
}
```

Definitions:

* `completeness` = filled fields / declared fields.
* `weighted_completeness` = sum of weights of filled fields / total weight.
* `avg_confidence` = mean confidence over filled fields.
* `required_ok` = every required field filled.
* `score` = `0.45·completeness + 0.25·required_ratio + 0.30·avg_confidence − penalty`,
  penalty = `min(0.2, 0.05 × conflicts)`.

The score exists to rank candidate documents in a pipeline. It is deliberately not used
inside the extraction itself: a high score cannot make a field valid.

For list mode, item reports are aggregated (weighted by field count) and merged with the
document-level `show.*` report. `_merge_document_quality` keeps conflicts and adaptive
fields from both sides.

## 6. Reading a document

```python
result.evidence["company.address.city"].status        # "found"
result.evidence["company.address.city"].snippet       # "…Headquarters: Stuttgart, Germany…"
result.quality.missing_required                       # []
result.quality.conflicts                              # [Conflict(...)]
```

`result.to_dict(include_evidence=False)` drops the evidence map for storage-constrained
consumers; `include_quality=False` does the same for quality. Neither changes any value.
