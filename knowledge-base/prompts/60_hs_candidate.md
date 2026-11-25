# Task: HS Code Candidate Analysis

## Input

```
PRODUCT_DESCRIPTION:
{{product_description}}

MATERIAL_AND_CONSTRUCTION:
{{material_and_construction}}

FUNCTION_AND_USE:
{{function_and_use}}

VEHICLE_TYPE_OR_APPLICATION:
{{vehicle_type}}

DESTINATION_MARKET:
{{destination_market}}

ADDITIONAL_FACTS:
{{additional_facts}}
```

## Task

Propose **candidate** HS classifications for screening. This is not a binding ruling and not a customs declaration.

## Method

1. Restate the product in classification terms: material, structure, function, working principle, degree of completion, dedicated use.
2. Identify headings that specifically name the product (e.g., 4011 tyres, 7007 safety glass, 8507 batteries, 8512 lighting, 8544 wiring, 9401 seats, 8482 bearings, 8409 engine parts).
3. If no specific heading applies, consider 8708 for parts solely/principally used with vehicles of 8701-8705; use the correct subheading and explain why 8708.99 is residual.
4. Apply GRI and Section/Chapter Notes. Note any exclusion.
5. Give 1-3 candidates, each with conditions, exclusions, confidence and open questions.
6. Recommend the binding-ruling route for the destination market.

## Rules

- Never say "the official code is" or "confirmed for customs".
- Do not copy a code from a similar product without checking material/function/use.
- Do not ignore national 8/10-digit lines, duty rates, origin rules, anti-dumping/CVD, or import licences.
- If the facts are insufficient, ask for the missing facts before narrowing to one code.
- For EV battery, high-voltage cable, ADAS camera/radar, ECU/BMS and battery enclosure, explicitly flag the common classification disputes.

## Output JSON

```json
{
  "as_of": "YYYY-MM-DD",
  "product_summary": "string",
  "classification_factors": ["string"],
  "candidates": [
    {
      "rank": 1,
      "code": "8708.30",
      "description": "string",
      "confidence": "high|medium|low",
      "applicable_when": ["string"],
      "not_applicable_when": ["string"],
      "why_this_rank": "string",
      "national_check": "string"
    }
  ],
  "preferred_candidate": "string|null",
  "open_questions": ["string"],
  "destination_checks": ["8/10-digit line", "duty rate", "origin", "trade remedies", "licence"],
  "recommended_next_step": "string",
  "disclaimer": "Candidate only; not a binding classification. Obtain a BTI/advance ruling before declaration.",
  "review_required": true
}
```

## Quality checks

- At least two candidates when there is a genuine dispute; one candidate is acceptable only when the heading is unambiguous.
- Every candidate states both inclusion and exclusion conditions.
- `preferred_candidate` is `null` if facts are insufficient.
- `review_required` is always `true`.
