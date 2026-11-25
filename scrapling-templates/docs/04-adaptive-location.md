# 04 · Adaptive location

Templates are authored against one page and then run against thousands. When a site is
re-skinned, a CSS selector stops matching. The library offers three declarative ways to
recover, tried in order, and records which one was used.

## 1. Rescue order

```
strategy locator returns nothing
        │
        ├─ 1. anchor          fingerprint relocation (Scrapling relocate + our scorer)
        ├─ 2. text_hint       find the declared words, read their container
        └─ 3. fallback_tag    first <tag> inside the main content region
```

Each is per strategy and can be switched off (`adaptive: false`). A rescued value has a
reduced confidence and `evidence.adaptive = true`, so a direct hit can always be told
apart from a repaired one.

## 2. Anchors

```yaml
- source: css
  selector: "h1.company-name"
  anchor:
    tag: h1
    attributes: { class: "company-name big", itemprop: name }
    text: "ACME Ltd."
    path: [html, body, div, h1]
    parent_name: div
    parent_attributes: { class: wrap }
    siblings: [p]
```

`anchor_from_node()` produces exactly this shape, which is also the descriptor
Scrapling's public `Selector.relocate()` understands. At run time:

1. `relocate(descriptor, percentage=20)` proposes structurally similar candidates;
2. our scorer re-ranks them and reports the reasons;
3. candidates below `min_score` (default **55/100**) are discarded.

### Scoring (0–100)

| signal | points | notes |
| --- | --- | --- |
| same tag | 30 | hard signal |
| class-token Jaccard | ≤ 25 | 25 × overlap |
| `itemprop`/`name`/`role`/`rel`/`typeof` equal | 12 each | stable semantic attributes |
| same `id` | 15 | |
| text similarity (SequenceMatcher) | ≤ 25 | 25 × ratio, only if ratio > 0.4 |
| same parent tag | 5 | |
| path depth within ±1 | 3–5 | |
| identity bonus | 10 | class overlap ≥ 0.9 **and** text ratio ≥ 0.9 |

An identical node scores 100. The threshold of 55 accepts "same tag, same words, changed
classes" and rejects "same tag, different words".

We deliberately re-implement this scoring (≈ 60 lines) instead of relying on Scrapling's
private `_StorageTools` internals: the public `relocate()` supplies candidates, our scorer
supplies the decision and the explanation, and the result stays stable across Scrapling
minor versions.

## 3. Text hints

```yaml
- source: css
  selector: "#contact-details"
  text_hint: "ACME Ltd."
```

`find_by_text(partial=True)` locates the words, then the candidate is scored: exact text
70, starts-with 62, contains 50. Useful when a container id changes but the copy does not.

## 4. Tag fallbacks

```yaml
- source: css
  selector: "h1[itemprop='name'], h1.org-name"
  fallback_tag: h1
```

Searches the main content region first (densest of `main`, `article`, `[role=main]`,
`#content`, `.content`, …) and only then the whole document — so a navigation `h1` does not
win over the real heading.

## 5. What the benchmark shows

The `revamp` corpus renames **every** CSS class, removes JSON-LD and reorders sections.
Accuracy is unchanged at 1.000, and the number of fields won by a non-first strategy rises
from 41 (classic) to 97 (revamp): the recovery is real, and it happens mostly through
label mining, microdata and semantic tags rather than through anchor rescue.

Anchor/text/tag rescue is exercised by `tests/test_adaptive.py` with a hand-built
class-rename + wrapper-insertion drift:

```python
ORIGINAL = '<div class="wrap"><h1 class="company-name big">ACME Ltd.</h1>'
DRIFTED  = '<div class="shell"><div class="hero"><div class="inner"><h1 class="x9f2a">ACME Ltd.</h1>'
```

## 6. Limits

* A rescue cannot invent semantics: if the words change too, nothing can match them.
* Anchor relocation is structural. If the heading becomes an `<h2>` **and** every class
  changes, tag (30) + text (25) + depth (5) ≈ 60 can still pass; if the text also changes,
  it should not pass.
* `text_hint` matches literal text. It is not a semantic search.
* Every rescue lowers confidence and is visible in the evidence. Silently "fixing" a
  field would be worse than leaving it empty.
