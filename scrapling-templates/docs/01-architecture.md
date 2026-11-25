# 01 · Architecture

## 1. Position in the system

```
  approved acquisition pipeline          this library                    downstream
 ┌──────────────────────────┐   HTML + URL   ┌────────────────────┐   CompanyDocument   ┌──────────────┐
 │ fetcher / browser pool   │ ─────────────► │ globallead_templates│ ──────────────────► │ lead scoring │
 │ (outside this repo)      │                │  (no network I/O)  │   JSON + evidence   │ enrichment   │
 └──────────────────────────┘                └────────────────────┘                     └──────────────┘
```

The library's input is **HTML the caller already holds**, never a URL to fetch. This is
enforced structurally, not by convention:

* there is no HTTP client, browser driver or socket import anywhere in `src/`;
* `SourceDescriptor.allow_fetching` is a constant `False` that travels into the output;
* the only Scrapling import is `scrapling.parser` (the parser), never `scrapling.fetchers`;
* tests assert the above with a source scan (`tests/test_architecture.py`).

## 2. Layers

| Layer | Module | Responsibility | Knows about |
| --- | --- | --- | --- |
| Grammar | `config/models.py` | the declarative template shape; rejects anything outside it | pydantic |
| Loading | `config/loader.py` | YAML/JSON, `extends` merge, semver + engine guard | grammar |
| Registry | `config/registry.py` | list / match / select templates for a page | grammar, DOM |
| DOM | `dom/document.py` | parse once through Scrapling; text, meta, JSON-LD, Trafilatura views | Scrapling, Trafilatura |
| Locale | `dom/locale.py` | language with a signal trail and confidences | DOM |
| Extraction | `extract/engine.py` | ordered strategies, validation gate, conflicts, evidence | all of the above |
| Sources | `extract/jsonld.py`, `extract/table.py`, `extract/transforms.py` | JSON-LD paths, label/value mining, normalisation registry | DOM |
| Adaptation | `extract/adaptive.py` | anchor relocation, text hints, tag fallbacks | DOM |
| Evidence | `evidence/models.py` | the citation record attached to every field | — |
| Validation | `validate/fields.py`, `validate/quality.py` | type coercion, field rules, document quality | grammar |
| Output | `output/canonical.py`, `output/company.py` | canonical paths and the public JSON document | evidence, quality |
| AI | `ai/constraints.py`, `ai/proposer.py`, `ai/llm.py` | constrained draft generation | grammar, engine |
| Benchmark | `bench/` | scoring, aggregation, reports | everything |

Dependencies point **downwards only**: `ai` and `bench` use the engine; the engine never
imports them. `output/canonical.py` has no dependencies, which is what lets both the
engine and the AI layer validate field keys without a cycle.

## 3. One extraction run

```
HtmlDocument(html, url)
   │
   ├─ locale = detect_locale(doc)                     # html lang → og:locale → hreflang → trafilatura → script
   │
   ├─ for each field (in template order):
   │     for each strategy (in author order):
   │         execute(source) ──► Match | no match
   │         no match ──► adaptive rescue (anchor → text hint → tag)
   │         match ──► normalise (named ops) ──► validate (type + rules)
   │                     invalid ──► record rejection, try next strategy
   │                     valid   ──► winner
   │     remaining strategies are still probed for conflicts
   │
   ├─ quality = compute_quality(fields, evidence, conflicts)
   └─ CompanyDocument  (company / notice / exhibitor / show / items + evidence + quality)
```

Two details matter for correctness:

* **No fallback mutates state.** Every strategy executes against the immutable parsed
  document; caches (label/value pairs, compiled regexes) are per run.
* **Evidence is built even on failure.** A missing field still records every attempted
  strategy and why it failed, which is what makes template debugging tractable.

## 4. Determinism and performance

* Parsing happens once (`Adaptor`), and derived views (`meta_map`, `jsonld_nodes`,
  `trafilatura_data`, `visible_text`, `main_root`) are cached per document.
* Label/value pairs are mined once per document, and once per list item, then reused by
  every field that needs them.
* Regexes are compiled once at run start; every pattern passes
  `extract/regexsafe.py` admission (length, no nested quantifiers, no backreferences) and
  scans are capped at 200 000 characters.
* No randomness, no wall-clock branching, no hash-order dependence. The same
  HTML + template produce the same JSON on every run (tested).

Typical latency on the synthetic corpus (35 pages, 377 expected fields):
**P50 ≈ 16 ms, P95 ≈ 38 ms per page**, including Trafilatura when a field needs it.

## 5. Extending the library

| Goal | Where |
| --- | --- |
| New industry template | copy a YAML, set `extends: _base_company.yaml`, add fields |
| New data source (e.g. RDFa) | add a `source` literal in `config/models.py`, a `_src_*` handler in `extract/engine.py`, and tests |
| New normaliser | add an args model + function + registry entry in `extract/transforms.py` |
| New canonical field | add to `output/canonical.py` **and** the matching section model in `output/company.py` |
| New output section | add a model, register it in `_MODELS`, add paths with that section |

The grammar is strict on purpose: a new capability is a reviewed code change, not
something a configuration can invent at runtime.
