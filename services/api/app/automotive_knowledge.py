"""Versioned automotive vocabulary and product screening references."""
import json
import os
import re
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "knowledge-base"
if not DEFAULT_ROOT.is_dir():
    DEFAULT_ROOT = Path(__file__).resolve().parents[3] / "knowledge-base"
ROOT = Path(os.getenv("GLOBALLEAD_KNOWLEDGE_DIR", str(DEFAULT_ROOT)))
LANGUAGES = ("zh", "en", "de", "fr", "es", "ja")


@lru_cache
def load(name):
    return json.loads((ROOT / "data" / (name + ".json")).read_text(encoding="utf-8"))


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def product_reference(keyword):
    query = normalize(keyword)
    taxonomy = load("product_taxonomy")
    glossary = load("glossary")
    codes = load("hs_codes")
    buyers = {item["id"]: item for item in load("buyer_matching")["archetypes"]}
    categories = {item["id"]: item for item in taxonomy["categories"]}
    terms = {item["id"]: item for item in glossary["terms"]}
    items = []
    for product in taxonomy["products"]:
        term = terms.get(product.get("term_id"), {})
        translations = {language: term[language] for language in LANGUAGES if term.get(language)}
        names = [product["name_zh"], product["name_en"], *product["keywords"],
                 *product.get("aliases", []), *translations.values()]
        if not query or query not in {normalize(name) for name in names}:
            continue
        items.append({
            "id": product["id"], "name_zh": product["name_zh"], "name_en": product["name_en"],
            "category_id": product["category_id"],
            "category_name": categories[product["category_id"]]["name_zh"],
            "search_terms": translations,
            "buyer_archetypes": [
                {key: buyers[buyer_id][key] for key in ("id", "name_zh", "entry_offer")}
                for buyer_id in product.get("buyer_ids", []) if buyer_id in buyers
            ],
            "hs_candidates": [entry for entry in codes["candidates"] if product["id"] in entry["product_ids"]],
        })
    return {"version": taxonomy["schema_version"], "as_of": taxonomy["as_of"],
            "items": items, "hs_disclaimer": codes["disclaimer"]}


@lru_cache(maxsize=1)
def stable_prefix():
    manifest = json.loads((ROOT / "prompts" / "prefix_manifest.json").read_text(encoding="utf-8"))
    parts = []
    for entry in manifest["stable_prefix"]["files"]:
        content = (ROOT / entry["path"]).read_bytes()
        if len(content) != entry["bytes"] or sha256(content).hexdigest() != entry["sha256"]:
            raise RuntimeError("Automotive prompt prefix does not match its manifest")
        parts.append(content.decode("utf-8"))
    return "\n\n".join(parts)
