"""Product-level semantic and application matching."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .kb import KnowledgeBase
from .models import Candidate, ProductItem, UserProfile
from .textnorm import overlap_terms, similarity
from .util import clamp, unique_texts


@dataclass
class ProductMatchDetail:
    score: float
    direct_similarity: float
    application_fit: float
    category_fit: float
    material_process_fit: float
    hs_fit: float
    user_category: str | None
    candidate_categories: list[str]
    category_relations: list[dict[str, Any]]
    matched_terms: list[str]
    best_product: str | None
    notes: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 1),
            "direct_similarity": round(self.direct_similarity, 3),
            "application_fit": round(self.application_fit, 3),
            "category_fit": round(self.category_fit, 3),
            "material_process_fit": round(self.material_process_fit, 3),
            "hs_fit": round(self.hs_fit, 3),
            "user_category": self.user_category,
            "candidate_categories": self.candidate_categories,
            "category_relations": self.category_relations,
            "matched_terms": self.matched_terms,
            "best_product": self.best_product,
            "notes": self.notes,
            "unknowns": self.unknowns,
        }


def _hs_match(user_codes: list[str], candidate_codes: list[str]) -> tuple[float, str | None]:
    if not user_codes or not candidate_codes:
        return 0.0, None
    best = 0.0
    best_pair = None
    for left in user_codes:
        for right in candidate_codes:
            length = 0
            for a, b in zip(left, right):
                if a != b:
                    break
                length += 1
            if length >= 6:
                value = 1.0
            elif length >= 4:
                value = 0.75
            elif length >= 2:
                value = 0.40
            else:
                value = 0.0
            if value > best:
                best = value
                best_pair = f"{left}~{right}"
    return best, best_pair


def _token_set(texts: list[str], synonyms: dict[str, str]) -> set[str]:
    from .textnorm import tokenize

    result: set[str] = set()
    for text in texts:
        result.update(tokenize(text, synonyms))
    return result


def _overlap_ratio(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    informative_left = {t for t in left if not t.startswith("cjk:") or len(t) > 5}
    informative_right = {t for t in right if not t.startswith("cjk:") or len(t) > 5}
    left_use = informative_left or left
    right_use = informative_right or right
    return len(left_use & right_use) / max(1, min(len(left_use), len(right_use)))


class ProductMatcher:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def _user_category(self, user: UserProfile) -> tuple[str | None, list[str]]:
        warnings: list[str] = []
        explicit = user.product.category
        if explicit and explicit in self.kb.categories:
            return explicit, warnings
        inferred = self.kb.infer_category(user.product.text)
        if explicit:
            warnings.append(f"Unknown product category {explicit!r}; inferred instead")
        if inferred:
            if explicit and inferred["category"] != explicit:
                warnings.append(
                    f"Inferred category {inferred['category']!r} from product text"
                )
            return inferred["category"], warnings
        warnings.append("Product category could not be inferred")
        return None, warnings

    def _candidate_categories(
        self, candidate: Candidate
    ) -> tuple[list[str], list[dict[str, Any]]]:
        categories: list[str] = []
        evidence: list[dict[str, Any]] = []
        for product in candidate.products:
            category = product.category if product.category in self.kb.categories else None
            inferred = None
            if not category:
                inferred = self.kb.infer_category(product.text)
                category = inferred["category"] if inferred else None
            if category and category not in categories:
                categories.append(category)
                evidence.append(
                    {
                        "category": category,
                        "product": product.name,
                        "source": "explicit" if product.category == category else "inferred",
                        "matched_alias": inferred["matched_alias"] if inferred else None,
                    }
                )
        if not categories:
            inferred = self.kb.infer_category(
                " ".join([candidate.description, *candidate.industry_tags])
            )
            if inferred:
                categories.append(inferred["category"])
                evidence.append(
                    {
                        "category": inferred["category"],
                        "product": candidate.description[:120],
                        "source": "inferred",
                        "matched_alias": inferred["matched_alias"],
                    }
                )
        return categories, evidence

    def match(
        self, user: UserProfile, candidate: Candidate
    ) -> ProductMatchDetail:
        user_category, warnings = self._user_category(user)
        candidate_categories, category_evidence = self._candidate_categories(candidate)
        notes: list[str] = list(warnings)
        unknowns: list[str] = []

        user_codes = unique_texts(
            [*user.product.hs_codes, *self.kb.category_hs_prefixes(user_category)]
        )
        candidate_codes: list[str] = []
        for product in candidate.products:
            candidate_codes.extend(product.hs_codes)
        for category in candidate_categories:
            candidate_codes.extend(self.kb.category_hs_prefixes(category))
        candidate_codes = unique_texts(candidate_codes)
        hs_fit, hs_pair = _hs_match(user_codes, candidate_codes)
        if not user_codes:
            unknowns.append("user_hs_codes")
        if not candidate_codes:
            unknowns.append("candidate_hs_codes")

        direct = 0.0
        best_product = None
        all_terms: list[str] = []
        if candidate.products:
            for product in candidate.products:
                value = similarity(
                    user.product.core_text,
                    product.text,
                    synonyms=self.kb.synonyms,
                )
                if value > direct:
                    direct = value
                    best_product = product.name
                for term in overlap_terms(
                    user.product.core_text, product.text, self.kb.synonyms, limit=8
                ):
                    if term not in all_terms:
                        all_terms.append(term)
        if candidate.description:
            description_sim = similarity(
                user.product.core_text,
                candidate.description,
                synonyms=self.kb.synonyms,
            )
            direct = max(direct, 0.85 * description_sim)
            for term in overlap_terms(
                user.product.core_text, candidate.description, self.kb.synonyms, limit=8
            ):
                if term not in all_terms:
                    all_terms.append(term)
        if not candidate.products and not candidate.description:
            unknowns.append("candidate_products")

        relations: list[dict[str, Any]] = []
        category_fit = 0.0
        for category in candidate_categories:
            relation = self.kb.relation(user_category, category)
            relations.append({"category": category, **relation})
            if relation["kind"] == "same":
                value = 1.0
            elif relation["kind"] == "downstream":
                value = {1: 0.82, 2: 0.68, 3: 0.56}.get(relation["distance"], 0.45)
            elif relation["kind"] == "upstream":
                value = 0.22
            elif relation["kind"] == "same_sector":
                value = 0.38
            else:
                value = 0.05
            category_fit = max(category_fit, value)

        # If the product name itself signals the same category as the user,
        # do not let a weak lexical score hide a real like-for-like overlap.
        if any(r["kind"] == "same" for r in relations):
            direct = max(direct, 0.55)

        user_apps = set(user.product.applications)
        candidate_apps: set[str] = set(candidate.industry_tags)
        for product in candidate.products:
            candidate_apps.update(product.applications)
        for category in candidate_categories:
            candidate_apps.update(self.kb.category_applications(category))
        if user_category:
            user_apps.update(self.kb.category_applications(user_category))
        shared_apps = user_apps & candidate_apps
        app_fit = _overlap_ratio(user_apps, candidate_apps)
        if not user_apps:
            user_apps = {"industrial", "automotive"}
            app_fit = 0.5

        # A downstream manufacturing category is itself an application bridge.
        downstream_bridge = 0.0
        for relation in relations:
            if relation["kind"] == "downstream":
                downstream_bridge = {1: 0.92, 2: 0.82, 3: 0.68}.get(
                    relation["distance"], 0.60
                )
        if downstream_bridge:
            app_fit = max(app_fit, downstream_bridge)
        if app_fit == 0 and user_apps and candidate_apps:
            app_fit = 0.05
        if not shared_apps and downstream_bridge == 0:
            notes.append("No shared application or downstream bridge")

        user_materials = _token_set(user.product.materials, self.kb.synonyms)
        user_processes = _token_set(user.product.processes, self.kb.synonyms)
        candidate_materials = _token_set(
            [*candidate.processes, *candidate.certifications, candidate.description], self.kb.synonyms
        )
        candidate_processes = _token_set(candidate.processes, self.kb.synonyms)
        material_fit = _overlap_ratio(user_materials, candidate_materials)
        process_fit = _overlap_ratio(user_processes, candidate_processes)
        material_process_fit = max(material_fit, process_fit)
        # Assembly / downstream process capability is complementary to a
        # precision-component supplier even when the exact processes differ.
        combined = " ".join(candidate.processes).casefold()
        if any(word in combined for word in ("assembly", "welding", "stamping", "production", "装配", "焊接")):
            material_process_fit = max(material_process_fit, 0.45)
        if not user.product.materials and not user.product.processes:
            unknowns.append("user_materials_processes")

        score = 100.0 * (
            0.38 * clamp(direct)
            + 0.28 * clamp(app_fit)
            + 0.18 * clamp(category_fit)
            + 0.10 * clamp(material_process_fit)
            + 0.06 * clamp(hs_fit)
        )
        if not candidate_categories:
            notes.append("Candidate category is unresolved; product score relies on text")
        if hs_pair:
            notes.append(f"HS prefix overlap: {hs_pair}")

        return ProductMatchDetail(
            score=round(clamp(score, 0.0, 100.0), 1),
            direct_similarity=direct,
            application_fit=app_fit,
            category_fit=category_fit,
            material_process_fit=material_process_fit,
            hs_fit=hs_fit,
            user_category=user_category,
            candidate_categories=candidate_categories,
            category_relations=relations,
            matched_terms=all_terms[:10],
            best_product=best_product,
            notes=notes,
            unknowns=sorted(set(unknowns)),
        )
