# Task: Generate B2B Outreach

## Input

```
COMPANY_PROFILE_JSON:
{{company_profile_json}}

SCORE_JSON (optional):
{{score_json}}

SELLER_OFFERING:
{{seller_offering}}

TARGET_PERSONA:
{{target_persona}}

LANGUAGE:
{{language}}

VERIFIED_TRIGGER:
{{verified_trigger}}
```

## Task

Draft a short, specific, evidence-based B2B outreach sequence. The goal is a reply or a 15-minute call, not an immediate order.

## Rules

- Use only verified facts from the profile. Label any assumption explicitly.
- Open with a specific trigger (new plant, localisation, RFQ, new model, certification, expansion), not a generic introduction.
- Connect the seller's capability to the buyer's likely need in 1-2 sentences.
- Include one credible proof point (certification, process, similar programme, capacity) only if supported.
- Ask for a small next step: 15-minute call, RFQ review, sample, or supplier registration.
- No attachments, no price list, no false urgency, no fake familiarity, no "Dear Sir/Madam" if a name/role is known.
- Keep the first email 90-140 words. Follow-ups 50-90 words.
- Include an opt-out line and a lawful-basis note for the sender's jurisdiction.
- German: formal `Sie`; French: `vous`; Spanish: `usted`; Japanese: polite business Japanese; Chinese: concise professional Chinese.
- If the score is D or a disqualifier/compliance hold is present, do not draft outreach; return `do_not_contact`.

## Output JSON

```json
{
  "as_of": "YYYY-MM-DD",
  "entity_id": "string",
  "language": "zh|en|de|fr|es|ja",
  "persona": "procurement|engineering|quality|general_manager|unknown",
  "do_not_contact": false,
  "reason_if_blocked": "string|null",
  "subject_lines": ["string", "string", "string"],
  "emails": [
    {
      "variant": "direct|technical|localisation",
      "subject": "string",
      "body": "string",
      "cta": "string",
      "proof_points": ["string"],
      "personalisation_evidence": [{"id": "E1", "url": "string|null", "quote": "string"}],
      "word_count": 0
    }
  ],
  "follow_ups": [
    {"day": 3, "subject": "string", "body": "string"},
    {"day": 7, "subject": "string", "body": "string"}
  ],
  "compliance_notes": ["string"],
  "review_required": true
}
```

## Quality checks

- Every personalised claim maps to an evidence item.
- No sentence could be sent unchanged to 100 other companies.
- The CTA is one clear action, not three.
- The email does not promise a certification, capacity or price that is not verified.
- If the target is in the EU/UK/Canada, include the applicable opt-out/consent note.
