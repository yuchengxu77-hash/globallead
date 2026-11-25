# GlobalLead AI — Scrapling 智能采集模板库

Independent, reusable **company-website parsing templates** for GlobalLead AI, built on
[Scrapling](https://github.com/D4Vinci/Scrapling) and
[Trafilatura](https://github.com/adbar/trafilatura), with a declarative JSON/YAML
configuration grammar and field-level evidence.

This repository is a **library, not a crawler**. It performs no network I/O. The caller
hands in HTML it has already been authorised to hold, plus the source URL, and gets back
a standardised company JSON document in which every value cites where it came from.

- Branch: `feat/scrapling-template-library` (delivered independently for Codex integration)
- Package: `globallead_templates` v1.0.0
- Tests: `pytest` — 83 tests, all green
- Benchmark: 35 synthetic pages, 377 expected fields — see [`reports/benchmark.md`](reports/benchmark.md)

---

## 1. What is delivered

| 能力 capability | 位置 where |
| --- | --- |
| 10 个行业模板 ten industry templates | `src/globallead_templates/templates/*.yaml` |
| 声明式配置语言 declarative grammar (JSON/YAML) | `config/models.py`, `config/loader.py`, `schema/template.schema.json` |
| CSS / XPath / JSON-LD / microdata / 标签表 / Trafilatura / 正则 sources | `extract/engine.py`, `extract/jsonld.py`, `extract/table.py` |
| 多语言识别 locale detection with signal trail | `dom/locale.py` |
| 自适应元素定位 adaptive location (anchor / text hint / tag fallback) | `extract/adaptive.py` |
| 字段校验 validation + 归一化 normalisation | `validate/fields.py`, `extract/transforms.py` |
| 字段证据 evidence (selector, DOM path, snippet, offsets, rejected attempts) | `evidence/models.py` |
| 模板版本与兼容性 template versioning + engine guard | `config/models.py`, `config/loader.py` |
| 受约束的 AI 配置生成 constrained AI generation (no code) | `ai/constraints.py`, `ai/proposer.py`, `ai/llm.py` |
| 合成样本基准 synthetic benchmark + reports | `samples/`, `bench/`, `reports/` |
| CLI | `cli.py` (`glt list / extract / auto / validate / probe / bench / schema / grammar`) |

## 2. The ten templates

| ID | Kind | 中文 | Fields |
| --- | --- | --- | --- |
| `generic_corporate_v1` | `generic_corporate` | 通用企业官网（兜底模板） | 22 |
| `automotive_oem_v1` | `oem` | 汽车整车厂 OEM | 23 |
| `automotive_tier1_v1` | `tier1` | 汽车零部件 Tier 1 | 23 |
| `automotive_tier2_v1` | `tier2` | 汽车零部件 Tier 2 | 22 |
| `automotive_dealer_v1` | `dealer` | 经销商 / 授权经销 | 20 |
| `industrial_manufacturing_v1` | `industrial_manufacturing` | 工业制造企业 | 20 |
| `machinery_equipment_v1` | `machinery` | 机械设备企业 | 22 |
| `industry_association_v1` | `association` | 行业协会 / 商会 | 22 |
| `exhibitor_directory_v1` | `exhibitor_directory` | 展会参展商目录（列表模式） | 26 |
| `procurement_notice_v1` | `procurement_notice` | 采购公告 / 招标公告 | 32 |

All ten share the company identity block (`_base_company.yaml`) and add their industry
fields. `generic_corporate` is marked `fallback: true`, so it can never outrank an
industry match.

## 3. Install

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows
pip install -e ".[dev]"
```

Requires Python 3.10+. Runtime dependencies: `scrapling`, `trafilatura`, `pydantic`,
`PyYAML`, `lxml`.

## 4. Quick start

```python
from pathlib import Path
from globallead_templates import extract

html = Path("samples/html/automotive_oem_de.classic.html").read_text(encoding="utf-8")
result = extract(html, "https://www.aurelia-motors.example/unternehmen", "automotive_oem_v1")

print(result.values["company.legal_name"])      # Aurelia Motors AG
print(result.values["company.vehicle_types"])   # ['Passenger cars', 'Electric vehicles', 'Light trucks']

document = result.to_dict()      # standardised JSON
evidence = result.evidence["company.legal_name"]
print(evidence.source, evidence.document_path, evidence.snippet)
```

CLI equivalents:

```bash
glt list
glt auto    --html page.html --url https://example.com/about --explain
glt extract --template automotive_oem_v1 --html page.html --url https://example.com --out out.json
glt validate                     # validate + compile every template
glt bench --samples samples --out reports
glt schema  --out schema/template.schema.json
```

## 5. Output shape

```json
{
  "schema_version": "1.0.0",
  "source": { "url": "...", "retrieved_at": "...", "sha256": "...", "allow_fetching": false },
  "template": { "id": "automotive_oem_v1", "version": "1.0.0", "kind": "oem", "mode": "single" },
  "locale": { "code": "de-DE", "language": "de", "confidence": 0.95, "signals": [...] },
  "company": {
    "legal_name": "Aurelia Motors AG",
    "website": "https://www.aurelia-motors.example",
    "address": { "city": "Stuttgart", "country": "DE" },
    "business": { "vehicle_types": ["Passenger cars", "Electric vehicles", "Light trucks"] }
  },
  "evidence": {
    "company.legal_name": {
      "status": "found",
      "value": "Aurelia Motors AG",
      "source": "jsonld",
      "selector": "jsonld:Organization.legalName",
      "snippet": "Aurelia Motors AG Company profile About ...",
      "match_start": 0, "match_end": 17,
      "confidence": 0.98,
      "adaptive": false,
      "rejected": [{ "strategy_rank": 1, "source": "table", "reason": "no_match" }]
    }
  },
  "quality": {
    "fields_total": 23, "fields_filled": 17, "completeness": 0.739,
    "required_ok": true, "avg_confidence": 0.93, "conflicts": []
  }
}
```

List-mode templates (`exhibitor_directory`) additionally return `items`, each with its own
`company`, `exhibitor`, `evidence` and `quality`.

## 6. Design rules

1. **No network.** No `Fetcher`/`StealthyFetcher`, no HTTP client, no gateway changes.
   `source.allow_fetching` is always `false`.
2. **Configuration is data.** No expression language, no interpolation, no callables.
   Unknown keys are rejected by Pydantic; code-like strings are rejected by
   `ConfigSecurityError`; regexes pass an admission check.
3. **Every value is cited.** A field without a locator, snippet or confidence is a bug.
4. **Validation before acceptance.** A strategy whose value fails validation is rejected
   and the engine moves on — the field stays empty rather than wrong.
5. **Conflicts are surfaced, not overwritten.** When two strategies disagree, the
   document carries a conflict record.
6. **Deterministic.** Same HTML + same template = same output, byte for byte.

## 7. Benchmark (synthetic corpus)

35 pages · 377 expected fields · no live site was fetched.

| Variant | What it is | Accuracy | Completeness | P50 | P95 |
| --- | --- | --- | --- | --- | --- |
| `classic` | labelled pages, JSON-LD, microdata, fact tables | **1.000** | 0.691 | ≈19 ms | ≈43 ms |
| `revamp` | every CSS class renamed, JSON-LD removed, sections reordered | **1.000** | 0.645 | ≈17 ms | ≈21 ms |
| `terse` | same facts as unlabelled prose (held-out stress test) | **0.444** | 0.371 | ≈10 ms | ≈16 ms |
| **all** | | **0.830** | 0.575 | ≈16 ms | ≈38 ms |

Template auto-selection: **34/35 (0.971)**.

`revamp` retains 100% of `classic` accuracy — the templates are scored on labels,
microdata and semantic tags rather than on the CSS classes they were authored against.
`terse` is deliberately not tuned for: it shows where prose-only pages still lose fields
(see [`docs/06-benchmark.md`](docs/06-benchmark.md#limitations)).

Reading the numbers honestly: the corpus is synthetic and the templates were developed
against `classic`/`revamp`, so those two are a **regression baseline**, not an accuracy
claim about the open web. `terse` is the generalisation signal. This is stated again in
the benchmark report itself.

## 8. Constraints honoured

| 要求 | 状态 |
| --- | --- |
| 不自行启用公网采集 | ✅ no HTTP client, no fetcher, no URL download; `allow_fetching: false` |
| 不修改主项目网络网关 | ✅ library lives in `scrapling-templates/`; no root file touched |
| 不连接生产数据库 | ✅ no database code, no ORM, no credentials |
| 独立 Git 分支 | ✅ `feat/scrapling-template-library` |
| 合成/明确许可 HTML 样本 | ✅ generated, `.example` domains, see [`docs/08-samples-and-licensing.md`](docs/08-samples-and-licensing.md) |
| AI 生成受约束配置、不生成代码 | ✅ `ai/constraints.py` validation gate + adversarial tests |

## 9. Documentation

| 文档 | 内容 |
| --- | --- |
| [`docs/01-architecture.md`](docs/01-architecture.md) | layers, data flow, why no network |
| [`docs/02-template-grammar.md`](docs/02-template-grammar.md) | every key, source, op and rule |
| [`docs/03-evidence-and-quality.md`](docs/03-evidence-and-quality.md) | evidence model, quality formula |
| [`docs/04-adaptive-location.md`](docs/04-adaptive-location.md) | anchors, scoring, rescue order |
| [`docs/05-ai-config-generation.md`](docs/05-ai-config-generation.md) | Crawl4AI comparison, validation gate |
| [`docs/06-benchmark.md`](docs/06-benchmark.md) | corpus design, metrics, results |
| [`docs/07-integration-for-codex.md`](docs/07-integration-for-codex.md) | API contract for integration |
| [`docs/08-samples-and-licensing.md`](docs/08-samples-and-licensing.md) | data provenance |
| [`docs/09-limitations-and-roadmap.md`](docs/09-limitations-and-roadmap.md) | known gaps |

## 10. Licence and data

Code: proprietary, GlobalLead AI. Sample HTML: generated for this repository only —
invented companies, reserved `.example` domains, no scraped text. See
[`docs/08-samples-and-licensing.md`](docs/08-samples-and-licensing.md).
