# GlobalLead AI — Prompt Pack

This folder contains a **stable prompt prefix** plus task prompts and JSON schemas for DeepSeek-based automotive lead generation.

## Files

| File | Purpose |
|---|---|
| `00_system_prefix.md` | Stable role, rules, definitions and output contract. Put this first. |
| `01_kb_context.md` | Stable compact map of the knowledge base. Put this second. |
| `10_extract_company.md` | Raw text/URL → company profile JSON. |
| `20_classify_entity.md` | Customer / competitor / unknown classification. |
| `30_match_products.md` | Seller catalog → buyer archetype/product match. |
| `40_score_lead.md` | Evidence-based 0-100 lead score. |
| `50_generate_outreach.md` | Personalised email sequence. |
| `60_hs_candidate.md` | HS code candidates with conditions and disclaimer. |
| `schemas/` | JSON Schema (draft 2020-12) for outputs. |
| `prefix_manifest.json` | SHA-256, token estimates and cache-key hint. |
| `examples/` | Minimal input/output examples. |

## Assembly order (important for cache hits)

```
00_system_prefix.md
01_kb_context.md
<TASK_PROMPT>.md
--- DYNAMIC INPUT BELOW THIS LINE ---
<company data / user request / retrieved records>
```

Do **not** put company data, timestamps, session IDs or random text before the stable prefix. DeepSeek's context cache works on repeated identical prefixes; any change at the start invalidates the cached prefix.

The stable prefix is deliberately static. The dynamic part goes after the task prompt or after a fixed delimiter. Never edit the prefix in the middle of a campaign — bump `prefix_version` and re-warm the cache instead.

## Cache strategy

DeepSeek documents context caching for repeated prefixes (`https://api-docs.deepseek.com/guides/kv_cache/`). Practical rules:

1. Send the exact same prefix bytes, in the same order, with the same model/provider settings.
2. Keep the prefix at the start of the message array; do not interleave dynamic content.
3. Bump `prefix_version` only when the rules/context change; update `prefix_manifest.json`.
4. After a bump, expect the first request to miss the cache; subsequent requests with the same prefix can hit.
5. Cache TTL, minimum cacheable length and billing are governed by the provider's current documentation. Do not promise a specific hit rate.
6. If you switch model/provider, the cache does not carry over.

## Recommended token budget

| Block | Approx. tokens | Notes |
|---|---:|---|
| `00_system_prefix.md` | ~2,000-2,500 | Static; cache this. |
| `01_kb_context.md` | ~2,500-3,500 | Static; cache this. |
| Task prompt | ~500-1,200 | Static per task. |
| Dynamic input | variable | Keep under 6,000 tokens for a single company. |

Exact counts depend on the tokenizer. Use `prefix_manifest.json` for an estimate, not a billing guarantee.

## Minimal Python assembly

```python
from pathlib import Path

ROOT = Path("knowledge-base/prompts")
prefix = (ROOT / "00_system_prefix.md").read_text(encoding="utf-8")
context = (ROOT / "01_kb_context.md").read_text(encoding="utf-8")
task = (ROOT / "40_score_lead.md").read_text(encoding="utf-8")
dynamic = '{"company_profile_json": {...}}'

prompt = f"{prefix}\n\n{context}\n\n{task}\n\n--- DYNAMIC INPUT ---\n{dynamic}"
```

Or run:

```bash
python tools/assemble_prompt.py --task 40_score_lead --input input.json
```

## Output rules

- If you ask for JSON, set the API to JSON mode and validate against `schemas/`.
- Do not accept a score without evidence; the schema requires it.
- Every HS answer must carry the disclaimer and `review_required: true`.
- Every customer/competitor answer must allow `unknown`.

## Security

- Never put API keys, customer passwords or personal data in the stable prefix.
- Keep the prefix in version control; review changes like code.
- Do not include confidential seller pricing in a cached prefix shared across users.

## Versioning

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-11-24 | Initial prompt pack and KB context. |
