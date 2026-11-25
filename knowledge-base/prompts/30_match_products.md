# Task: Match Products to Buyer Archetypes

## Input

```
COMPANY_PROFILE_JSON:
{{company_profile_json}}

SELLER_CATALOG_OR_CAPABILITIES:
{{seller_catalog}}

TARGET_MARKETS (optional):
{{target_markets}}
```

## Task

Match the seller's products/processes to the target company's likely buying categories and buyer archetype. Then propose the most credible entry point.

## Rules

- Use the taxonomy IDs (`SYS-*`, `CAT-*`, `P-*`), process IDs (`PROC-*`), buyer IDs (`B*`) where the match is explicit.
- Do not match on broad labels ("automotive", "metal parts") without a specific product/process overlap.
- A company can be a buyer for one product and a competitor for another; state the line.
- Prefer a fit that matches the company's actual buying role, not just its end market.
- If the company is an OEM, check whether it buys the commodity externally; if it is a Tier 1, check whether it makes or buys the part.
- Output `not_a_fit` when there is no credible overlap; do not force a match.

## Output JSON

```json
{
  "as_of": "YYYY-MM-DD",
  "entity_id": "string",
  "seller_offering": "string",
  "matches": [
    {
      "match_id": "string",
      "seller_product": "string",
      "taxonomy_id": "string|null",
      "buyer_archetype_id": "string|null",
      "fit": "high|medium|low|not_a_fit",
      "rationale": "string",
      "entry_point": "string",
      "likely_rfq_requirements": ["string"],
      "qualification_gaps": ["string"],
      "competitor_risk": "high|medium|low|unknown",
      "evidence": [{"id": "E1", "url": "string|null", "quote": "string"}],
      "next_action": "string"
    }
  ],
  "best_entry_point": "string",
  "do_not_pursue": ["string"],
  "confidence": "high|medium|low"
}
```

## Quality checks

- Each high/medium fit has at least one product-specific evidence item.
- `qualification_gaps` is concrete (IATF scope, process, capacity, certificate, customer approval), not generic.
- `next_action` is one step that can be done in 7 days.
- If the company is a distributor, match on channel/category fit, not on manufacturing process.
