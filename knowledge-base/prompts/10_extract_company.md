# Task: Extract a Company Profile

## Input

```
RAW_TEXT_OR_URL:
{{raw_text_or_url}}

SELLER_CONTEXT (optional):
{{seller_context}}
```

## Task

Turn the raw material into a structured company profile for automotive B2B matching. Resolve the legal entity first; do not merge parent, subsidiary, brand and plant unless the evidence supports it.

## Rules

- Every populated field must have at least one evidence item with a URL or a quoted fragment from the input.
- If a field is not supported, use `null` and add it to `unknowns`. Do not guess.
- Separate `products` (what it sells) from `processes` (how it makes) and `buyer_types` (who it sells to).
- Use taxonomy IDs only if the match is explicit; otherwise use free text and `taxonomy_status: "unmatched"`.
- Do not infer revenue, employees, certifications or customer names from company size or industry.
- If the input contains multiple entities, output one profile per legal entity.

## Output JSON

```json
{
  "as_of": "YYYY-MM-DD",
  "entity": {
    "entity_id": "string",
    "legal_name": "string",
    "aliases": ["string"],
    "website": "string|null",
    "country": "string|null",
    "headquarters": "string|null",
    "legal_form": "string|null",
    "founded_year": null,
    "employees": null,
    "revenue": {"value": null, "currency": null, "year": null},
    "ownership": "string|null",
    "plants": [{"location": "string", "products": ["string"], "evidence_ids": ["string"]}]
  },
  "business": {
    "summary": "string",
    "products": [{"name": "string", "taxonomy_id": "string|null", "taxonomy_status": "matched|adjacent|unmatched", "evidence_ids": ["string"]}],
    "processes": [{"name": "string", "process_id": "string|null", "evidence_ids": ["string"]}],
    "materials": ["string"],
    "buyer_types": [{"name": "string", "buyer_id": "string|null", "evidence_ids": ["string"]}],
    "channels": ["OEM", "Tier 1", "aftermarket", "export", "unknown"],
    "certifications": [{"name": "string", "version": "string|null", "status": "claimed|verified|unknown", "evidence_ids": ["string"]}]
  },
  "signals": [{"signal_id": "string|null", "summary": "string", "date": "YYYY-MM-DD|null", "evidence_ids": ["string"]}],
  "evidence": [{"id": "E1", "url": "string|null", "quote": "string", "source_type": "primary|secondary|user_input", "retrieved_at": "YYYY-MM-DD"}],
  "unknowns": ["string"],
  "confidence": "high|medium|low",
  "review_required": true
}
```

## Quality checks

- Legal name, website and country are the minimum for a usable profile.
- At least one product and one buyer type, or explain why not.
- No certification is marked `verified` without a certificate number or official database check.
- `review_required` is `true` if the entity is ambiguous, the data is stale, or a compliance red flag appears.
