# 09 · Limitations and roadmap

Written to be useful to whoever integrates this next. Each item is a known gap, not a
surprise.

## 1. What the templates do not extract

| Gap | Evidence in the benchmark | Why it is open |
| --- | --- | --- |
| Facts stated only as prose | `terse` accuracy 0.444 | sentence-level fact extraction needs a different mechanism (see §2) |
| Employee count from prose | `company.employee_count` fails on every terse page | no prose strategy exists today; adding one needs care about precision ("1,200 customers" ≠ employees) |
| Headquarters from prose | `company.address.city/country` fail on terse pages | same; label/JSON-LD routes cover structured pages |
| Brand and product enumerations in sentences | `company.brand_names`, `company.business.*` fail on terse pages | enumerations are ambiguous without markup |
| Ticker / exchange in prose | both identifier fields missing on terse pages | pattern would be dangerously broad without a label |

## 2. Deliberate architectural limits

* **No JavaScript execution.** Templates read the HTML they are given. SPA-rendered pages
  must be rendered upstream by the approved browser pool.
* **No crawling.** One document in, one document out. Pagination, sitemaps and
  multi-page company profiles are the caller's job.
* **No entity resolution.** Two pages of the same company produce two documents. Merging
  would need a key (website / registration number) and a conflict policy; the evidence
  model already supports the conflict part.
* **No anti-bot handling.** Out of scope by design — acquisition is a separate, approved
  stage.
* **No database.** Nothing in this package persists or reads state.

## 3. Precision risks worth watching

| Risk | Mitigation today | Residual risk |
| --- | --- | --- |
| Regex over whole visible text catching footer/agency text | main text (Trafilatura) is searched before visible text | a footer inside main content could still match |
| `country_code` mapping "Georgia" (country vs US state) | longest-name-first matching | ambiguous names remain ambiguous |
| `take_part` on city splitting at a comma | pattern `[,，]` | a city containing a comma would truncate |
| Certification regex picking up a partner's certificate | label/table strategies run first | prose-only pages can still over-capture |
| Phone normalisation of extensions | extension detection when `keep_extension` is set | unusual formats degrade to the readable original |
| Label aliases are locale-specific | `en`, `zh`, `de` are strongest; `fr`, `es`, `ja` partial | pages in under-covered locales fall back to CSS/JSON-LD |

## 4. Template coverage by locale

| Locale | Coverage | Notes |
| --- | --- | --- |
| `en` | full | all label aliases, prose patterns |
| `zh` | full | full-width punctuation handled (`：，、；`), CJK dates (`2026年12月9日`) |
| `de` | full | incl. `Gegründet`, `Geschäftsbereiche`, `USt-IdNr.` |
| `fr`, `es` | partial | core labels only |
| `ja` | partial | core labels only |
| other | fallback | JSON-LD, microdata, CSS heuristics still work |

## 5. Roadmap (not implemented)

1. **Prose fallback strategies** for headcount and headquarters, with strict context
   patterns and a lower confidence, measured against `terse` before/after.
2. **Page merger**: combine several documents of one company, using the existing conflict
   model.
3. **Template review tooling**: `glt diff <draft> <template>` to make promotion cheaper.
4. **Broader locale vocabularies** (`fr`, `es`, `ja`, `pt`, `it`) driven by labelled
   samples rather than guesswork.
5. **Structured `extra.*` fields** for industry-specific facts that do not belong in the
   canonical contract.
6. **Optional Playwright-assisted *snapshot* adapter** for the acquisition layer, kept
   strictly outside this package.

## 6. Maintenance notes

* Adding an alias or fixing a selector is a **patch** bump; adding a field is **minor**;
  changing a field's meaning is **major**.
* Regenerate `reports/benchmark.md` in the same commit as any template change, so the
  published number always describes the shipped templates.
* `python -m samples.build_samples --check` should stay green; a red check means the corpus
  was edited without committing the regenerated HTML.
