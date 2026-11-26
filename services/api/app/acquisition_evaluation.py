"""Independent acceptance metrics; unknown labels never become negatives."""
LABELS = {"verified_buyer", "potential", "competitor", "unrelated"}


def evaluate(records, predictions, development_keys=()):
    development = {key.casefold() for key in development_keys}
    seen = set()
    blockers = []
    for row in records:
        key = row["entity_key"].casefold()
        if key in seen or key in development:
            raise ValueError("duplicate_or_development_entity")
        seen.add(key)
        if row["label"] not in LABELS or not row.get("reviewer") or not row.get("source_locator"):
            raise ValueError("independent_human_label_required")
        if row["label"] == "verified_buyer" and not row.get("purchase_evidence_locator"):
            raise ValueError("purchase_evidence_required")
    if not records:
        blockers.append("independent_human_labels_missing")
    if not any(row["label"] == "verified_buyer" for row in records):
        blockers.append("real_purchase_positive_missing")
    if records and {row["label"] for row in records} != LABELS:
        blockers.append("incomplete_label_coverage")
    gold = {row["entity_key"].casefold(): row["label"] for row in records}
    if len({row["entity_key"].casefold() for row in predictions}) != len(predictions):
        raise ValueError("duplicate_prediction")
    judged = [row for row in predictions if row["entity_key"].casefold() in gold]
    recommended = [row for row in judged if row["classification"] == "verified_buyer"]
    tp = sum(gold[row["entity_key"].casefold()] == "verified_buyer" for row in recommended)
    positives = sum(label == "verified_buyer" for label in gold.values())
    return {"status": "blocked" if blockers else "ready", "blockers": blockers,
            "independent_entities": len(records), "judged_predictions": len(judged),
            "unjudged_predictions": len(predictions) - len(judged),
            "human_accuracy": sum(gold[row["entity_key"].casefold()] == row["classification"]
                                  for row in judged) / len(judged) if judged else None,
            "verified_buyer_precision": tp / len(recommended) if recommended else None,
            "verified_buyer_recall": tp / positives if positives else None}
