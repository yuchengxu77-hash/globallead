# GlobalLead AI — 智能客户评分引擎

面向工业品与汽车零部件出口企业的**独立 Python 客户匹配 / 评分引擎**。输入贵司产品资料、目标国家、目标客户类型，以及候选企业的官网证据、制造能力、贸易记录和采购信号，输出：

- 产品语义匹配
- 上下游供应链匹配
- 客户 / 竞争对手 / 供应商识别
- 企业类型识别
- 目标市场匹配
- 采购潜力评分
- 数据可信度评分
- 企业开发优先级（A/B/C/D）
- 可解释理由、证据引用、未知项与下一步动作
- 基于人工反馈的受约束权重优化

> 本目录是独立交付，不依赖生产数据库，不修改主项目（Next.js 前端）代码。所有算法、测试、数据和文档均在 `scoring-engine/` 内。

---

## 1. 交付清单

| 交付物 | 位置 |
|---|---|
| 算法代码 | [`globallead/`](globallead/) |
| 行业知识库 | [`globallead/knowledge/knowledge_base.json`](globallead/knowledge/knowledge_base.json) |
| 示例输入 | [`data/sample_input.json`](data/sample_input.json)、[`data/sample_batch.json`](data/sample_batch.json) |
| 人工标注测试集 | [`data/labeled_test_set.jsonl`](data/labeled_test_set.jsonl)（27 例） |
| 反馈数据示例 | [`data/feedback.json`](data/feedback.json) |
| 反馈优化示例 | [`reports/feedback_optimization.json`](reports/feedback_optimization.json)、[`out/feedback_weights.json`](out/feedback_weights.json) |
| 评分公式 | [`docs/scoring_formula.md`](docs/scoring_formula.md) |
| 接口文档 | [`docs/api.md`](docs/api.md) |
| 评估方法与结果 | [`docs/evaluation.md`](docs/evaluation.md)、[`reports/evaluation.md`](reports/evaluation.md) |
| 定制说明 | [`docs/customization.md`](docs/customization.md) |
| JSON Schema | [`data/schema/`](data/schema/) |
| 单元 / 集成测试 | [`tests/`](tests/)（60 项） |
| 示例输出 | [`out/sample_score.json`](out/sample_score.json)、[`out/sample_batch_score.json`](out/sample_batch_score.json) |

---

## 2. 快速开始

要求 Python 3.11+。**运行时零第三方依赖**，仅使用标准库。

```bash
cd scoring-engine

# 单企业评分（结果写文件）
python -m globallead score \
  --input data/sample_input.json \
  --output out/sample_score.json

# 批量评分
python -m globallead batch \
  --input data/sample_batch.json \
  --output out/sample_batch_score.json

# 人工标注集评估（准确率、误报率、稳定性）
python -m globallead evaluate \
  --dataset data/labeled_test_set.jsonl \
  --output reports/evaluation.json \
  --markdown reports/evaluation.md

# 根据用户反馈优化权重
python -m globallead learn \
  --feedback data/feedback.json \
  --output reports/feedback_optimization.json \
  --profile-output out/feedback_weights.json

# 用优化后的权重重新评分
python -m globallead score \
  --input data/sample_input.json \
  --weights out/feedback_weights.json \
  --output out/sample_score_feedback.json
```

若使用工作区自带的虚拟环境：

```powershell
G:\globallead\.venv\Scripts\python.exe -m pytest -q
```

`score` 不带 `--output` 时输出到 stdout；`--language en` 可切换英文解释。完整命令见 [`docs/api.md`](docs/api.md)。

---

## 3. 示例结果

`data/sample_batch.json` 的 6 家候选企业，评分结果摘要：

| 企业 | 关系 | 匹配 | 潜力 | 可信度 | 信号 | 优先级 |
|---|---|---:|---:|---:|---|---|
| Rheinwerk Automotive Systems GmbH | customer | 80.6 | 79.5 | 82.6 | observed（RFQ + 海关） | **A 73.3** |
| Nordwest Industriebedarf GmbH | channel_customer | 79.8 | 76.2 | 80.9 | observed（供应商征集） | B 62.7 |
| Mueller Zerspanungstechnik GmbH | competitor | 56.0 | 48.3 | 53.3 | absent | D 3.1 |
| AluMetall Handel GmbH | supplier | 48.2 | 42.4 | 53.3 | absent | D 10.1 |
| US Brake Components Inc. | customer | 72.7 | 71.3 | 71.6 | observed | C 48.0（市场准入未证明） |
| Baeckerei Sonne GmbH | unrelated | 28.0 | 25.7 | 62.2 | absent | D 5.3 |

注意最后两行：**结构匹配不等于可开发线索**。US Brake 的产品与供应链关系都成立，但没有证据表明其服务德国市场，因此优先级的“市场准入”上限生效；面包店则被判定为无关系。

单企业输出包含：

```json
{
  "scores": {
    "product_match": 60.0,
    "supply_chain_fit": 94.0,
    "customer_type_fit": 93.0,
    "market_fit": 99.5,
    "procurement_signal": 74.9,
    "commercial_scale": 74.9,
    "match_score": 80.6,
    "purchase_potential": 79.5,
    "data_confidence": 82.6,
    "priority": 73.3
  },
  "classification": {
    "relationship": "customer",
    "customer_type": "automotive_tier1",
    "market_access": "direct",
    "procurement_state": "observed"
  },
  "priority_band": "A",
  "priority_label": "优先开发",
  "explanation": {
    "summary": "Rheinwerk Automotive Systems GmbH（德国）判定为终端客户……",
    "reasons": [{"code": "PROCUREMENT_SIGNAL", "evidence_ids": ["ev:signal:sig-rheinwerk-rfq"]}],
    "unknowns": [],
    "next_actions": [{"code": "CONTACT_PROCUREMENT", "priority": 2}]
  }
}
```

（以上为节选；`out/sample_score.json` 是完整结构。）

---

## 4. 核心设计：三维分离

这是本引擎最重要的设计约束：

| 维度 | 衡量什么 | 不衡量什么 | 输出 |
|---|---|---|---|
| **匹配度 `match_score`** | 产品语义、上下游、企业类型、目标市场的结构适配 | 不使用证据数量、不因“搜到的网页多”而升高 | 0–100 |
| **证据可信度 `data_confidence`** | 来源质量、字段覆盖、独立互证、时效、冲突 | 不提高匹配度，只折减优先级 | 0–100 |
| **采购信号 `procurement_signal`** | 有来源的 RFQ、海关进口、招标、扩产、招聘等 | 不把“没搜到”当成“没有需求” | 0–100 + 状态 |

`priority` 的计算是：

```text
priority = purchase_potential
         × relationship_factor
         × (confidence_floor + (1 - confidence_floor) × confidence / 100)
然后应用硬上限：竞争者、供应商、无关、市场未准入、低可信度……
```

因此：

- 一家“产品完全一样”的同行会被识别为 **competitor**，优先级被压到 15 以下；
- 一家“结构匹配很好但没有外部证据”的企业会被可信度上限压到 46 以下；
- 一家“结构匹配很好、但只在美国”的企业会被市场准入上限压到 48 以下；
- 一家“结构匹配一般、但有真实 RFQ + 海关进口记录”的企业仍可以获得较高优先级。

具体公式见 [`docs/scoring_formula.md`](docs/scoring_formula.md)。

### 未知信息处理

- 没有证据的字段标记为 `unknown`，不补全、不猜测、不当作已证实事实。
- 采购信号状态分为 `observed` / `inferred` / `absent` / `unknown`。
- `absent` 只表示“在已检索来源中未发现”，不等于“没有需求”。
- 仅有企业自述时，证据以 `source_type=input_claim`、`external=false` 保留，可信度被限制在 30 分以内。
- 所有 `unknowns` 都带 `impact` 与 `next_check`，可直接转成调研任务。

### 证据引用

每个理由都带 `evidence_ids`；每条证据都带：

- `source_url`、`source_type`、`retrieved_at`
- `external`、`linkable`、`reliability`
- `used_in`（被哪些理由引用）

没有 URL 的输入声明仍然保留，但 `linkable=false`、`reliability` 低，并在可信度中体现。

### 规则 + AI

“AI”在本项目中是**可离线运行的语义与学习层**，不依赖外部大模型：

1. 中英德文归一化、轻量词干、领域同义词/概念扩展；
2. 加权 token 余弦 + 包含度 + 字符 n-gram + 模糊词匹配；
3. 供应链图上的关系推理；
4. 受约束的反馈权重学习（pairwise ranking + 先验惩罚）。

因此评分是**确定性的、可复现的、无需联网的**。这避免了“LLM 编造证据”的问题；如果生产环境需要接入 LLM 做摘要或抽取，必须把输出标记为 `inferred` 并保留来源，不能直接抬高匹配度。

---

## 5. 目录结构

```text
scoring-engine/
├── globallead/
│   ├── engine.py            # 编排与输出装配
│   ├── models.py            # 输入模型与容错解析
│   ├── textnorm.py          # 归一化、分词、同义词、语义相似度
│   ├── kb.py                # 知识库、别名、供应链图、国家/类型
│   ├── product.py           # 产品语义匹配
│   ├── supply_chain.py      # 上下游 / 渠道 / 同业
│   ├── company_type.py      # 企业类型识别与目标类型适配
│   ├── relationship.py      # 客户/竞争对手/供应商判定
│   ├── market.py            # 目标市场、需求、合规
│   ├── signals.py           # 采购信号与贸易记录
│   ├── evidence.py          # 证据目录、来源可靠性、可信度
│   ├── scoring.py           # 权重、规模、匹配/潜力/优先级
│   ├── explain.py           # 理由、未知项、下一步动作
│   ├── feedback.py          # 受约束权重优化
│   ├── evaluation.py        # 准确率、误报率、稳定性
│   ├── cli.py / __main__.py # 命令行
│   └── knowledge/           # 行业知识库 JSON
├── data/
│   ├── sample_input.json
│   ├── sample_batch.json
│   ├── labeled_test_set.jsonl
│   ├── feedback.json
│   ├── custom_weights.json
│   ├── kb_overlay_example.json
│   └── schema/
├── docs/
│   ├── scoring_formula.md
│   ├── api.md
│   ├── evaluation.md
│   └── customization.md
├── tests/
├── reports/
├── out/
└── pyproject.toml
```

---

## 6. 测试与评估

```bash
python -m pytest -q
# 60 passed
```

人工标注集：27 例（11 条好线索、16 条非好线索），标签依据“采购角色 + 目标市场 + 证据充分性”，不是按模型输出反填。当前结果：

| 指标 | 结果 |
|---|---:|
| 客户线索分类准确率 | **92.59%**（95% Wilson CI 76.63%–97.94%） |
| 误报率 FPR | **0.00%**（0/16） |
| 漏报率 FNR | 18.18%（2/11） |
| 精确率 / 召回率 / F1 | 100% / 81.82% / 90.00% |
| 关系分类准确率 | 100% |
| 企业类型准确率 | 100%（有标签子集） |
| 重复运行最大分数变化 | 0.00 |
| 输入顺序反转 / 重复证据 / 大小写变化 | 0.00 |
| 证据消融平均优先级变化 | 1.15 分 |

两例漏报是 `cand-hanse`（57.3，经销商，信号偏弱）和 `cand-bavaria`（57.7，工业 OEM，仅有扩产推断），都落在 B 阈值 58 以下。引擎在“宁可少报、不要误报”的方向上偏保守；若业务更重视召回，可下调 B 阈值或增加采购信号权重——这属于**业务校准**，不是模型自动决定。

完整混淆矩阵、逐例结果、稳定性检验见 [`docs/evaluation.md`](docs/evaluation.md) 和 [`reports/evaluation.md`](reports/evaluation.md)。

---

## 7. 自定义

### 行业权重

```bash
python -m globallead score \
  --input data/sample_input.json \
  --weights data/custom_weights.json
```

`data/custom_weights.json` 只覆盖六个权重；也可在知识库中新增 `industries.<id>.weights`。

### 知识库覆盖

```bash
python -m globallead score \
  --input data/sample_input.json \
  --kb data/kb_overlay_example.json
```

覆盖是深合并：可新增品类、别名、下游关系、市场或行业权重，无需复制整个知识库。详见 [`docs/customization.md`](docs/customization.md)。

### 反馈优化

反馈记录包含六项组件分与 `good`/`bad` 标签；优化器只在这六个可见维度上做**有界**调整（相对 ±35%、绝对 ±0.05、非负、和为 1），并带先验惩罚。默认要求至少 6 条、好/坏各 2 条；少于 20 条会给出 `SMALL_FEEDBACK_SAMPLE` 警告。它不能修复缺失证据、错误品类或错误标签。

示例 `data/feedback.json`（14 条，7 好 / 7 坏）的结果：

```text
accuracy       78.57% → 85.71%
Brier           0.1516 → 0.1416
ranking acc.   100%  → 100%
good mean       75.2  → 76.1
bad mean        46.8  → 45.5
```

说明：这批示例反馈的排序本身已经可分，优化主要改善绝对校准与边界；真实使用应使用 holdout 验证。

---

## 8. 限制与使用边界

- **小样本评估**：27 例用于回归和方向校验，不能外推为总体准确率；上线前应使用真实历史成交/失单做时间切分验证。
- **知识库是领域先验**：供应链边、别名、国家需求指数是人工维护的近似，不是行业事实数据库；应定期由业务专家复核。
- **证据不等于真相**：官网自述、新闻、目录都可能夸大或过期；`reliability` 是来源类型先验，不是事实核验。
- **采购信号有时效**：默认 540 天半衰期；过期 RFQ 不应继续当作强信号。
- **不替代人工尽调**：优先级用于排序和分配调研精力，不应用于自动拒单、自动报价或信用决策。
- **合规**：使用公开网页、海关或第三方数据时，应遵守来源条款、GDPR/个人信息规则和当地竞争法；不要抓取个人联系方式。

---

## 9. 复现

```bash
cd scoring-engine
python -m pytest -q
python -m globallead evaluate --dataset data/labeled_test_set.jsonl \
  --output reports/evaluation.json --markdown reports/evaluation.md
python -m globallead learn --feedback data/feedback.json \
  --output reports/feedback_optimization.json --profile-output out/feedback_weights.json
```

重新生成示例数据（含人工标签定义）：

```bash
python scripts/build_demo_data.py
```

`scripts/build_demo_data.py` 中的 `LABELS` 是人工标签与理由；修改标签后重跑即可回归。
