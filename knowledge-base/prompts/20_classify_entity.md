# Task: Classify Customer vs Competitor vs Unknown

## Input

```
COMPANY_PROFILE_JSON:
{{company_profile_json}}

SELLER_OFFERING:
{{seller_offering}}

TARGET_MARKET_OR_CHANNEL (optional):
{{target_market_or_channel}}
```

## Task

Classify the entity at the **legal-entity and product-line** level. Output one row per relevant product line if the entity has mixed roles.

## Rules

- Use only the evidence in the profile. Do not infer a purchase relationship from a website, catalog or trade-show listing.
- Customer evidence: PO, invoice, approved supplier code, signed contract, RFQ/sample, active procurement need.
- Competitor evidence: substitutable product/process, same buyer segment, same channel, direct bid/win evidence.
- If both ≥2 → `coopetition`; if insufficient → `unknown`.
- A distributor is a channel customer unless it manufactures a competing private-label product.
- An OEM is not automatically a customer; check whether it buys this commodity and whether it sells a competing part.
- A Tier label is not evidence. Use invoice flow, design responsibility and PPAP flow.
- If sanctions/export control/forced labour is flagged, output `compliance_hold` and stop commercial recommendation.

## Output JSON

```json
{
  "as_of": "YYYY-MM-DD",
  "entity_id": "string",
  "legal_name": "string",
  "classifications": [
    {
      "product_line": "string",
      "taxonomy_id": "string|null",
      "classification": "customer|prospect|competitor|supplier|partner|coopetition|unknown|compliance_hold",
      "confidence": "high|medium|low",
      "scores": {
        "product_overlap": 0,
        "buyer_overlap": 0,
        "channel_overlap": 0,
        "customer_evidence": 0,
        "competitor_evidence": 0,
        "compliance_flag": 0
      },
      "reason_codes": ["PRODUCT_OVERLAP", "PURCHASE_EVIDENCE", "INSUFFICIENT_EVIDENCE"],
      "evidence": [{"id": "E1", "url": "string|null", "quote": "string"}],
      "counter_evidence": ["string"],
      "review_required": true,
      "recommended_action": "string"
    }
  ],
  "group_level_note": "string",
  "next_evidence_to_collect": ["string"]
}
```

## Quality checks

- Every non-unknown classification has at least two independent evidence items or one primary source plus a clear rationale.
- `coopetition` names which line is customer and which is competitor.
- `unknown` is a valid outcome and must include what evidence would resolve it.
- The output does not expose personal data or confidential pricing.
