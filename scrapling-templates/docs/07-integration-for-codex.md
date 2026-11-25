# 07 · Integration notes (for Codex)

## 1. What to merge

Branch `feat/scrapling-template-library`. Everything lives under `scrapling-templates/`:

```
scrapling-templates/
├── pyproject.toml               # installable package: globallead-scrapling-templates
├── src/globallead_templates/    # the library
├── templates/                   # inside the package: 10 YAML + _base_company.yaml
├── samples/                     # synthetic corpus + generator
├── schema/template.schema.json  # JSON Schema of the template grammar
├── tests/                       # 83 tests
├── reports/                     # generated benchmark
└── docs/
```

No root file of the main project was modified: no `package.json`, no `next.config.mjs`, no
gateway code, no deployment metadata.

## 2. Contract

### Input

```python
HtmlDocument(
    html: str | bytes,
    url: str,                       # provenance; used to absolutise links and for `source`
    *,
    retrieved_at: str | None = None,
    content_type: str = "text/html",
)
```

The caller is responsible for acquisition, permission and rate limits. The library will
never fetch, retry, render or execute JavaScript.

### Output

`CompanyDocument.to_dict()`:

```python
{
  "schema_version": "1.0.0",
  "engine_version": "1.0.0",
  "source": {"url", "retrieved_at", "content_type", "byte_size", "sha256", "allow_fetching": False},
  "template": {"id", "version", "kind", "title", "mode"},
  "locale": {"code", "language", "confidence", "signals": [...]},
  "company": {...},               # always for single mode
  "notice": {...},                # procurement only
  "exhibitor": {...},             # exhibitor directory items
  "show": {...},                  # exhibitor directory document level
  "items": [{index, company, exhibitor, evidence, quality}],   # list mode only
  "extra": {...},                 # template-specific extra.* fields
  "evidence": {"<field>": {...}},
  "quality": {...}
}
```

Empty lists are preserved so the shape is stable; `None` values are omitted.

### Errors

| code | class | meaning |
| --- | --- | --- |
| `template_load_error` | `TemplateLoadError` | file missing/unreadable/malformed, duplicate ids |
| `template_validation_error` | `TemplateValidationError` | grammar violation, non-canonical field |
| `template_compatibility_error` | `TemplateCompatibilityError` | `requires_engine` unsatisfied |
| `config_security_error` | `ConfigSecurityError` | AI draft outside the grammar |
| `strategy_error` | `StrategyError` | bad selector/op/regex group |
| `document_error` | `DocumentError` | unparseable/empty HTML |
| — | `GlobalLeadError` | base class; every error carries `.code` and `.detail` |

## 3. Usage in a service

```python
from globallead_templates import TemplateRegistry, TemplateEngine, TemplateLoadError

registry = TemplateRegistry.from_package()          # load once per process

def extract_page(html: str, url: str) -> dict:
    document = HtmlDocument(html, url)
    template = registry.select(document)
    if template is None:
        raise ValueError("unrecognised page")
    result = TemplateEngine(template).run(document)
    return result.to_dict()
```

* **Compile once, run many.** `TemplateEngine(template)` performs validation, regex
  compilation and canonical-path checks. Cache one engine per template.
* **Thread safety.** Engines and templates are immutable after construction; documents and
  results are per call. A registry and its engines can be shared across threads.
* **Determinism.** Same input → same output. Safe to deduplicate by
  `source.sha256 + template.id + template.version`.
* **Cost.** P50 ≈ 16 ms per page on the benchmark corpus (P95 ≈ 38 ms). Trafilatura is invoked lazily,
  only when a field declares a `trafilatura` or a text-regex strategy needs the main text.

## 4. Versioning policy

* Package version (`engine_version` in the output) follows semver.
* A template's `version` is independent; `requires_engine` guards compatibility.
* Consumers should store `schema_version`, `template.id`, `template.version` and
  `source.sha256` with each extracted record, so a later template change can be replayed
  against stored HTML.

## 5. Database and gateway

The library has no database code and no gateway code. Integration consists of:

1. adding `pip install -e scrapling-templates` (or the wheel) to the worker image;
2. calling `extract_page(html, url)` **after** the approved acquisition step;
3. persisting the returned JSON.

Nothing in the acquisition path needs to change, and nothing in this branch calls it.

## 6. Review checklist for the integration PR

- [ ] `pytest` green (83 tests) in the worker image
- [ ] `glt bench --samples samples --fail-under 0.80` green
- [ ] no `scrapling.fetchers`, `requests`, `httpx`, `playwright` import in `src/`
- [ ] evidence retained in storage, or explicitly dropped with `include_evidence=False`
- [ ] records carry `source.sha256` and template version
- [ ] `reports/benchmark.md` regenerated if any template changed

## 7. Known integration questions

| Question | Answer |
| --- | --- |
| Can it process gzipped HTML? | No. Decode first; the input is `str`/`bytes` of HTML. |
| Can it follow pagination? | No. One document in, one document out; the caller enumerates pages. |
| Can it merge multiple pages of one company? | Not yet. Add a merge step keyed on `company.website` / legal name; conflicts are already modelled. |
| Does it block on missing fields? | No. Missing fields are reported in `quality.missing_required` and in evidence; extraction never raises for a missing field. |
| What about JS-rendered pages? | Out of scope here: render upstream (approved browser pool) and pass the resulting HTML. |
