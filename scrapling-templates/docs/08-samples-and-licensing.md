# 08 · Samples, provenance and licensing

## 1. Statement

**No page in this repository was scraped.** There are no downloaded pages, no archived
snapshots and no copied paragraphs.

The corpus in `samples/html/` is generated from `samples/dataset.py`, which contains
invented organisations. Every URL uses a reserved `.example` domain (`RFC 2606`), so no
real site can be contacted even by mistake. Company names, addresses, phone numbers and
registration data are fictional.

## 2. The entities

| Sample | Kind | Locale | Entity |
| --- | --- | --- | --- |
| `generic_corporate_en` | generic_corporate | en | Northwind Industrial Group Ltd. (Leeds) |
| `generic_corporate_zh` | generic_corporate | zh | 星驰工业集团股份有限公司（上海） |
| `automotive_oem_de` | oem | de | Aurelia Motors AG (Stuttgart) |
| `automotive_oem_zh` | oem | zh | 傲锐汽车集团有限公司（广州） |
| `automotive_tier1_en` | tier1 | en | Kessler Powertrain Systems GmbH |
| `automotive_tier2_zh` | tier2 | zh | 江苏瑞达精密紧固件有限公司（苏州） |
| `dealer_de` | dealer | de | AutoHaus Müller KG (Stuttgart) |
| `industrial_manufacturing_zh` | industrial_manufacturing | zh | 元禾电子制造（深圳）有限公司 |
| `machinery_de` | machinery | de | Bauerwerk Maschinenbau GmbH (Munich) |
| `association_zh` | association | zh | 中国汽车零部件工业协会 |
| `exhibitor_directory_en` | exhibitor_directory | en | Automechanika Frankfurt 2026 (fictional exhibitors) |
| `procurement_notice_zh` | procurement_notice | zh | 临港新片区公共交通有限公司（虚构招标） |

## 3. How the corpus is built

```
samples/dataset.py        facts + expected canonical values
samples/render.py         three HTML renderers per entity (classic / revamp / terse)
samples/build_samples.py  writes html/, expected/, MANIFEST.json
```

`MANIFEST.json` records, for every file: key, kind, locale, variant, URL, SHA-256, byte
size and expected-field count. `python -m samples.build_samples --check` fails if the
committed HTML differs from what the renderer produces, so the corpus cannot drift
silently.

Decoys are deliberate: a footer naming a fictional web agency with its own address and
phone, a cookie banner, a "Related" sidebar. A template that grabs footer text instead of
main content loses accuracy in the benchmark.

## 4. Why synthetic data

* **Ground truth.** Every expected value is known exactly, so accuracy can be measured
  rather than eyeballed.
* **Licensing.** No third-party page content is redistributed.
* **Reproducibility.** The same corpus is rebuilt byte-for-byte on any machine.
* **Controlled variation.** `revamp` and `terse` change only presentation, isolating the
  variable the benchmark wants to test.

The cost is stated plainly in the benchmark: templates were tuned on this corpus, so
classic/revamp scores are a regression baseline, not a claim about the open web.

## 5. Adding a sample

1. Append an entity to `samples/dataset.py` with `key`, `kind`, `locale`, `url`, `facts`,
   `expected` (and optionally `variants`).
2. Map every `expected` key to a canonical path in `output/canonical.py`.
3. Run `python -m samples.build_samples`.
4. Run `pytest tests/test_templates.py` and `glt bench`.
5. Commit the generated HTML together with the dataset change.

## 6. Licence

Code: proprietary, GlobalLead AI. Generated sample HTML: same licence, produced by the
generator in this repository, containing no third-party material.
