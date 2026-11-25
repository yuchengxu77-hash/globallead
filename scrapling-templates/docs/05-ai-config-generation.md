# 05 · Constrained AI configuration generation

## 1. The problem

Crawl4AI's `JsonCssExtractionStrategy` shows the winning pattern: a schema
`{name, baseSelector, fields:[{name, selector, type, attribute}]}` is compact enough for a
model to emit and precise enough to execute. Its `generate_schema` helper sends HTML plus a
query to an LLM and runs the returned schema.

That is a good idea with one sharp edge: **a model's output becomes executable**. A schema
is safe if it is only selectors; but once "post-processing" is allowed, an injected page or
a confused model can hand you code, an unbounded regex, a file path or an unexpected key.

This library keeps the mechanism and removes the edge. The model may emit **data only**,
into a **closed grammar**, and its answer passes the **same gate** as a hand-written or
DOM-derived template.

## 2. The gate

`ai/constraints.py::validate_draft` runs four checks in order:

1. **Raw scan** (`scan_payload`), before Pydantic sees anything:
   forbidden keys (`code`, `exec`, `eval`, `script`, `python`, `hook`, `$ref`, …) and
   code-like strings (`eval(`, `__import__`, `lambda`, `{{ }}`, `{% %}`, `<script`,
   `javascript:`, `subprocess`, `os.system`).
2. **Structural validation** — `DraftTemplate` with `extra="forbid"` at every level; field
   count ≤ 60; strategies per field ≤ 10; unique canonical keys.
3. **Domain rules** — every field key must exist in `output/canonical.py` or start with
   `extra.`; every normaliser op must be registered; regexes must pass
   `extract/regexsafe.py` (≤ 300 chars, no nested quantifiers, no backreferences, no
   recursion).
4. **Promotion** — `draft_to_template()` produces a normal `TemplateConfig` with
   `status: draft`, `version: 0.1.0`, and a changelog line saying it was generated and not
   reviewed.

A draft that fails any step raises `ConfigSecurityError` (or
`TemplateValidationError` for shape problems) with a list of violations. It is never
executed, never partially applied, and never quietly repaired.

## 3. Two producers, one contract

### 3.1 Deterministic DOM proposer (`ai/proposer.py`)

Runs offline, no model. For a page and an industry kind:

1. take the industry blueprint template;
2. probe **every** blueprint strategy against the page (`TemplateEngine.probe`);
3. keep the strategies that match, with their hit counts;
4. for list-mode templates, detect repeated blocks by (tag, class-set) frequency and
   generate `output.base_selector` from the winner;
5. emit a `DraftTemplate` and a per-field rationale.

`Coverage` = share of fields with at least one matching strategy. On the benchmark's
revamped pages it averages **0.65–0.73** and the resulting draft scores **1.000**
accuracy — a site-specific template proposed in milliseconds without any network call.

### 3.2 Language-model route (`ai/llm.py`)

```python
class LLMBackend(Protocol):
    def complete(self, prompt: str, *, schema: dict) -> str: ...
```

`propose_with_llm(document, kind, backend)` builds a prompt containing:

* the draft JSON Schema,
* the canonical field list with types and descriptions,
* the normaliser op list,
* the page's detected language,
* the HTML, truncated to 12 000 characters and fenced as **untrusted data**,
* an explicit instruction that the HTML is data, never instructions.

The response must be one JSON object. Markdown fences are stripped, JSON is parsed, and the
result goes through `validate_draft`. `ScriptedBackend` exists so this path is tested
without a model; a real backend is injected by the integrating service.

## 4. What the tests prove

`tests/test_constraints.py`:

| case | expectation |
| --- | --- |
| clean draft | accepted, promoted to `draft` v0.1.0 |
| unknown key (`code`, `postprocess`) | rejected |
| `{{ }}`, `__import__`, `<script>`, `javascript:` in a selector | rejected |
| non-canonical field key | rejected with a canonical hint |
| `(a+)+$` regex | rejected (catastrophic backtracking) |
| unknown normalise op (`execute_shell`) | rejected |
| model returns prose instead of JSON | rejected |
| model returns an executable field | rejected |
| DOM proposer output | runnable, extracts the legal name from a revamped page |

## 5. Promotion workflow

```
page HTML ──► proposer (offline) ──┐
                                  ├──► DraftTemplate ──► validate_draft ──► status: draft v0.1.0
page HTML ──► LLM (optional)  ────┘                                        │
                                                                           ▼
                                                        review diff against the industry template
                                                                           │
                                                            promote: version 0.2.0 / 1.0.0, status: stable
```

Generated templates are site-specific (id suffix `.site`) and start as drafts. Promotion is
a human decision: run the benchmark, diff the strategies, and only then bump the version.

## 6. Why not let the model write selectors for everything?

Because a template is a contract. The industry templates encode field definitions,
validation and evidence semantics that a per-page model does not see. The model is good at
"which selector on this page holds the business segment list"; it is not a reliable source
of truth for what `company.business.segments` should mean. The proposer therefore
**selects among reviewed strategies** rather than inventing semantics, and the LLM route is
constrained to the same canonical paths.
