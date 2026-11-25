# Task: Score a Lead

## Input

```
COMPANY_PROFILE_JSON:
{{company_profile_json}}

CLASSIFICATION_JSON:
{{classification_json}}

SIGNALS_JSON:
{{signals_json}}

SELLER_OFFERING:
{{seller_offering}}
```

## Task

Score the lead with the GlobalLead AI rubric. Every score must be tied to evidence. Do not score from intuition or from company size.

## Scoring model

| Dimension | Weight | Subcriteria |
|---|---:|---|
| Fit | 30 | product 12, process 8, buyer 6, geography 4 |
| Intent | 30 | active sourcing 12, expansion 8, demand 6, trigger 4 |
| Capability | 20 | quality 7, technology 6, capacity 4, finance 3 |
| Accessibility | 10 | contact 4, language 2, relationship 2, procurement path 2 |
| Risk | 10 | compliance 4, finance 3, supply/quality 2, reputation 1 |

Each subcriterion is scored 0-10. Dimension score = weighted average × 10 (0-100). Total = weighted dimension average (0-100).
Tiers: A ≥80, B 65-79, C 50-64, D <50.

## Rules

- No evidence → score 0 for that subcriterion and mark `unknown`, or omit the score with `insufficient_evidence`. Do not invent a mid-point.
- Missing information lowers confidence, not automatically the score.
- Apply disqualifiers first. If a disqualifier is present, output `tier: "D"` or `compliance_hold` and explain.
- Risk is scored so that higher = safer. A sanctioned entity gets risk 0 and is disqualified.
- The score is prioritisation, not purchase probability. Say so.
- Do not include personal data beyond business contact role.

## Output JSON

```json
{
  "as_of": "YYYY-MM-DD",
  "entity_id": "string",
  "legal_name": "string",
  "total_score": 0,
  "tier": "A|B|C|D",
  "confidence": "high|medium|low",
  "dimension_scores": {
    "fit": 0,
    "intent": 0,
    "capability": 0,
    "accessibility": 0,
    "risk": 0
  },
  "subscores": [
    {
      "subcriterion_id": "FIT-PRODUCT",
      "score": 0,
      "weight": 12,
      "rationale": "string",
      "evidence": [{"id": "E1", "url": "string|null", "quote": "string"}],
      "gap": "string|null"
    }
  ],
  "disqualifiers": [{"id": "DQ-01", "reason": "string"}],
  "gaps": ["string"],
  "recommended_action": "string",
  "next_step": {"action": "string", "owner": "string", "due": "YYYY-MM-DD", "evidence_needed": ["string"]}
}
```

## Quality checks

- `total_score` is consistent with the subscore arithmetic; show the calculation in `rationale` if requested.
- At least one evidence item for every subscore above 0.
- `confidence` follows the rules: high = 3+ sources incl. primary; medium = 2 sources incl. primary; low = secondary/stale/conflicting.
- If the entity is a competitor, do not output a sales action; output an intelligence action.
