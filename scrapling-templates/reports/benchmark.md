# Scrapling 模板库基准报告 / Template benchmark

生成时间 generated_at: `2026-11-24T15:32:58+00:00`

合成样本，非真实站点抓取。Synthetic samples; no live sites were fetched.

阅读说明 / How to read: `classic` and `revamp` are labelled company pages (table, definition list, spec grid, JSON-LD, microdata). `revamp` renames every CSS class, removes JSON-LD and reorders sections, so its accuracy measures structural resilience. `terse` states the same facts as unlabelled prose and is the deliberate generalisation check: its lower score is reported, not hidden. `fallback fields` counts fields won by a strategy other than the template's first choice; CSS-anchor rescue is exercised by the unit tests, not by this corpus.

## 总览 / Totals

| 指标 metric | 值 value |
| --- | --- |
| 样本数 samples | 35 |
| 期望字段 expected fields | 377 |
| 正确字段 correct | 313 |
| 准确率 accuracy | 0.830 |
| 部分准确率 partial accuracy (list Jaccard) | 0.833 |
| 完整率 completeness | 0.575 |
| 质量分 quality score | 0.666 |
| P50 解析耗时 latency p50 (ms) | 16.340 |
| P95 解析耗时 latency p95 (ms) | 37.770 |
| 自适应命中字段 adaptive fields | 0 |
| 回退命中字段 fallback fields | 203 |

## 原版 vs 改版 / Classic vs revamp

| 版本 variant | 样本 | 准确率 | 完整率 | P50 ms | P95 ms | 自适应字段 | 回退字段 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| classic | 12 | 1.000 | 0.691 | 19.130 | 43.470 | 0 | 40 |
| revamp | 12 | 1.000 | 0.645 | 17.290 | 21.280 | 0 | 96 |
| terse | 11 | 0.444 | 0.371 | 9.910 | 15.750 | 0 | 67 |

改版保持率 revamp retention: **1.000** (classic 1.000 → revamp 1.000)

| 行业 kind | classic | revamp | 保持率 retained |
| --- | --- | --- | --- |
| association | 1.000 | 1.000 | 1.000 |
| dealer | 1.000 | 1.000 | 1.000 |
| exhibitor_directory | 1.000 | 1.000 | 1.000 |
| generic_corporate | 1.000 | 1.000 | 1.000 |
| industrial_manufacturing | 1.000 | 1.000 | 1.000 |
| machinery | 1.000 | 1.000 | 1.000 |
| oem | 1.000 | 1.000 | 1.000 |
| procurement_notice | 1.000 | 1.000 | 1.000 |
| tier1 | 1.000 | 1.000 | 1.000 |
| tier2 | 1.000 | 1.000 | 1.000 |

## 分行业 / By kind

| 行业 kind | 样本 | 准确率 | 完整率 | P50 ms |
| --- | --- | --- | --- | --- |
| association | 3 | 0.778 | 0.561 | 14.740 |
| dealer | 3 | 0.833 | 0.600 | 15.600 |
| exhibitor_directory | 3 | 0.861 | 0.315 | 37.770 |
| generic_corporate | 6 | 0.825 | 0.561 | 15.130 |
| industrial_manufacturing | 3 | 0.778 | 0.600 | 17.380 |
| machinery | 3 | 0.733 | 0.621 | 17.290 |
| oem | 6 | 0.794 | 0.565 | 16.900 |
| procurement_notice | 2 | 1.000 | 0.656 | 21.280 |
| tier1 | 3 | 0.861 | 0.652 | 16.910 |
| tier2 | 3 | 0.849 | 0.667 | 15.100 |

## 模板自动识别 / Template selection

命中率 accuracy: **0.971** (34/35)

## 最常出错的字段 / Field diagnostics

| 字段 field | 尝试 | 错误 | 错误率 |
| --- | --- | --- | --- |
| `company.address.city` | 30 | 10 | 0.333 |
| `company.address.country` | 30 | 10 | 0.333 |
| `company.employee_count` | 24 | 8 | 0.333 |
| `company.brand_names` | 15 | 5 | 0.333 |
| `company.business.products` | 9 | 3 | 0.333 |
| `company.business.industries_served` | 6 | 2 | 0.333 |
| `company.business.manufacturing_processes` | 9 | 2 | 0.222 |
| `company.business.parts_categories` | 6 | 2 | 0.333 |
| `company.business.segments` | 6 | 2 | 0.333 |
| `company.business.service_regions` | 6 | 2 | 0.333 |
| `company.founded_year` | 30 | 2 | 0.067 |
| `company.identifiers.stock_exchange` | 6 | 2 | 0.333 |
| `company.identifiers.ticker` | 6 | 2 | 0.333 |
| `company.association.member_count` | 3 | 1 | 0.333 |
| `company.association.member_types` | 3 | 1 | 0.333 |

## 样本明细 / Per sample

| 样本 sample | 版本 | 准确率 | 完整率 | 耗时 ms |
| --- | --- | --- | --- | --- |
| generic_corporate_en | classic | 1.000 | 0.682 | 199.552 |
| generic_corporate_en | revamp | 1.000 | 0.636 | 17.415 |
| generic_corporate_en | terse | 0.455 | 0.364 | 9.127 |
| generic_corporate_zh | classic | 1.000 | 0.682 | 16.149 |
| generic_corporate_zh | revamp | 1.000 | 0.636 | 15.126 |
| generic_corporate_zh | terse | 0.500 | 0.364 | 10.273 |
| automotive_oem_de | classic | 1.000 | 0.696 | 19.214 |
| automotive_oem_de | revamp | 1.000 | 0.652 | 17.633 |
| automotive_oem_de | terse | 0.364 | 0.348 | 9.195 |
| automotive_oem_zh | classic | 1.000 | 0.696 | 17.844 |
| automotive_oem_zh | revamp | 1.000 | 0.652 | 16.897 |
| automotive_oem_zh | terse | 0.400 | 0.348 | 10.603 |
| automotive_tier1_en | classic | 1.000 | 0.783 | 18.033 |
| automotive_tier1_en | revamp | 1.000 | 0.696 | 16.911 |
| automotive_tier1_en | terse | 0.583 | 0.478 | 9.512 |
| automotive_tier2_zh | classic | 1.000 | 0.727 | 16.345 |
| automotive_tier2_zh | revamp | 1.000 | 0.727 | 15.104 |
| automotive_tier2_zh | terse | 0.545 | 0.545 | 11.223 |
| dealer_de | classic | 1.000 | 0.750 | 19.133 |
| dealer_de | revamp | 1.000 | 0.650 | 15.597 |
| dealer_de | terse | 0.500 | 0.400 | 9.906 |
| industrial_manufacturing_zh | classic | 1.000 | 0.700 | 20.165 |
| industrial_manufacturing_zh | revamp | 1.000 | 0.700 | 17.377 |
| industrial_manufacturing_zh | terse | 0.333 | 0.400 | 9.813 |
| machinery_de | classic | 1.000 | 0.818 | 17.669 |
| machinery_de | revamp | 1.000 | 0.727 | 17.285 |
| machinery_de | terse | 0.200 | 0.318 | 9.046 |
| association_zh | classic | 1.000 | 0.727 | 15.441 |
| association_zh | revamp | 1.000 | 0.636 | 14.745 |
| association_zh | terse | 0.333 | 0.318 | 9.978 |
| exhibitor_directory_en | classic | 1.000 | 0.371 | 43.466 |
| exhibitor_directory_en | revamp | 1.000 | 0.371 | 37.773 |
| exhibitor_directory_en | terse | 0.583 | 0.202 | 15.751 |
| procurement_notice_zh | classic | 1.000 | 0.656 | 22.632 |
| procurement_notice_zh | revamp | 1.000 | 0.656 | 21.279 |
