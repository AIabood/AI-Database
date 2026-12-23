import re

from app.classification.config import DOMAIN_CONFIG, ENTITY_PATTERNS
from app.models.domain import ClassificationResult


class DomainClassifier:
    """Local deterministic classification engine.

    The design is intentionally isolated from Generation, Validation, Export and
    MySQL. Future ML-backed backends can replace only this service while keeping
    the API contract stable.
    """

    def __init__(self) -> None:
        self.domains = DOMAIN_CONFIG
        self.entity_patterns = ENTITY_PATTERNS

    def classify(self, description: str) -> ClassificationResult:
        text = (description or "").strip()
        if not text:
            return ClassificationResult(
                domain="generic",
                confidence=0.0,
                entities=[],
                keywords=[],
                suggested_data_types={},
                explanation="Empty description provided; classification fell back to generic domain with no entities.",
            )

        normalized_text = self._normalize_text(text)
        tokens = self._tokenize(normalized_text)
        token_set = set(tokens)

        domain_scores = []
        for domain_name, pattern in self.domains.items():
            matched_keywords = self._match_keywords(normalized_text, tokens, pattern.keywords)
            matched_keywords_for_domain = list(dict.fromkeys(matched_keywords))
            domain_score = self._calculate_domain_score(
                matched_keywords_for_domain,
                len(pattern.keywords),
                self._entity_coverage(text, tuple(self.entity_patterns.keys())),
            )
            domain_scores.append(
                {
                    "domain": domain_name,
                    "score": domain_score,
                    "matched_keywords": matched_keywords_for_domain,
                    "pattern": pattern,
                }
            )

        scored_domains = [x for x in domain_scores if x["score"] > 0]
        if not scored_domains:
            if self._is_custom_request(text):
                return ClassificationResult(
                    domain="custom",
                    confidence=0.25,
                    entities=["users", "records", "operations", "workflow", "custom_entities"],
                    keywords=self._top_keywords(tokens, max_items=12),
                    suggested_data_types={
                        "created_at": "datetime",
                        "status": "enum",
                        "name": "text",
                    },
                    explanation="The description expresses a bespoke requirement without enough deterministic domain vocabulary, so the classifier falls back to custom.",
                )
            return ClassificationResult(
                domain="generic",
                confidence=0.10,
                entities=[],
                keywords=self._top_keywords(tokens, max_items=12),
                suggested_data_types={
                    "created_at": "datetime",
                    "status": "enum",
                },
                explanation="No domain keyword match was found. The request was classified as generic due to low signal.",
            )

        top_domain = max(scored_domains, key=lambda item: item["score"])
        domain_name = top_domain["domain"]
        pattern = top_domain["pattern"]
        matched_keywords = top_domain["matched_keywords"]

        # Domain-level entity patterns are part of the contract and provide the
        # confidence surface for the selected domain if the text doesn't describe
        # all of them literally.
        domain_entities = list(getattr(pattern, "entity_patterns", tuple()))
        text_entities = self._detect_entities(text)
        entities = self._stable_entity_order(text_entities + domain_entities)

        # Confidence blending: keyword coverage, entity recognition, and domain signal.
        keyword_coverage = len(matched_keywords) / max(1, len(pattern.keywords))
        entity_density = min(1.0, len(entities) / 7.0)
        keyword_strength = min(1.0, len(matched_keywords) / 5.0)
        confidence = self._calculate_confidence(keyword_coverage, keyword_strength, entity_density)

        # A very short/weak description should never force a confident domain.
        if len(tokens) < 2 and confidence > 0.25:
            confidence = 0.25

        explanation = (
            f"Matched {len(matched_keywords)} relevant keyword(s) for '{domain_name}' "
            f"with {len(entities)} discovered entity candidate(s). "
            f"Coverage ratio was {keyword_coverage:.2f}; confidence score is {confidence:.2f}."
        )

        close_domains = [x for x in scored_domains if abs(x["score"] - top_domain["score"]) <= 0.05]
        if len(close_domains) > 1:
            explanation += " Multiple domains showed close score proximity; the highest scoring domain was selected."

        return ClassificationResult(
            domain=domain_name,
            confidence=round(confidence, 2),
            entities=entities,
            keywords=list(dict.fromkeys(matched_keywords + self._top_keywords(tokens, max_items=12)))[:25],
            suggested_data_types=dict(pattern.suggested_data_types),
            explanation=explanation,
        )

    def _normalize_text(self, text: str) -> str:
        return text.strip().lower()

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r"[\w]+", text)

    def _match_keywords(self, normalized_text: str, tokens: list[str], keywords: tuple[str, ...]) -> list[str]:
        token_set = set(tokens)
        matched = []

        for keyword in keywords:
            keyword_norm = keyword.lower().strip()
            keyword_tokens = re.findall(r"[\w]+", keyword_norm)
            if not keyword_tokens:
                continue

            # Exact token or phrase support.
            if any(token in token_set for token in keyword_tokens):
                matched.append(keyword_norm)
                continue

            # Arabified substring fallback: for Arabic morphological variants such as 'تعليمية' vs 'تعليم'.
            if any(token in normalized_text for token in keyword_tokens):
                matched.append(keyword_norm)
                continue

            # Phrase-level support where the phrase's normalised tokens sit inside the text.
            if len(keyword_tokens) > 1:
                phrase_tokens = set(keyword_tokens)
                if phrase_tokens.issubset(token_set):
                    matched.append(keyword_norm)

        return matched

    def _detect_entities(self, text: str) -> list[str]:
        normalized = self._normalize_text(text)
        entities = []
        for entity, variants in self.entity_patterns.items():
            found = False
            for variant in variants:
                variant_lower = variant.lower().strip()
                if variant_lower in normalized:
                    found = True
                    break
                tokens = re.findall(r"[\w]+", variant_lower)
                if tokens and all(token in normalized for token in tokens):
                    found = True
                    break
            if found:
                entities.append(entity)
        return self._stable_entity_order(entities)

    def _entity_coverage(self, text: str, patterns: tuple[str, ...] | list[str]) -> int:
        normalized = self._normalize_text(text)
        entities = self._detect_entities(text)
        return len(entities)

    def _calculate_domain_score(self, matched_keywords: list[str], keyword_pool_size: int, entity_cover: int) -> float:
        if not matched_keywords:
            return 0.0
        coverage = len(matched_keywords) / max(1, keyword_pool_size)
        entity_strength = min(1.0, entity_cover / 5.0)
        keyword_strength = min(1.0, len(matched_keywords) / 5.0)
        return round(min(1.0, (coverage * 0.55) + (entity_strength * 0.20) + (keyword_strength * 0.25)), 4)

    def _calculate_confidence(self, keyword_coverage: float, keyword_strength: float, entity_density: float) -> float:
        weighted = (0.50 * keyword_coverage) + (0.35 * keyword_strength) + (0.15 * entity_density)
        return round(max(0.0, min(1.0, weighted)), 2)

    def _is_custom_request(self, text: str) -> bool:
        normalized = self._normalize_text(text)
        custom_markers = (
            "أريد", "أحتاج", "أبني", "أنشئ", "أقوم", "مشروع", "نظام خاص", "نظامًا خاصًا",
            "خطط", "عمليات", "غير محدد", "مخصص", "تخصيص", "قريب", "توب"
        )
        tokens = self._tokenize(normalized)
        token_set = set(tokens)
        for marker in custom_markers:
            if marker in normalized:
                return True
        return any(token in token_set for token in ("خاص", "مخصص", "أتمتة", "تطبيق"))

    def _stable_entity_order(self, entities: list[str]) -> list[str]:
        ordered = []
        for entity in entities:
            if entity not in ordered:
                ordered.append(entity)
        return ordered

    def _top_keywords(self, tokens: list[str], max_items: int = 12) -> list[str]:
        common = []
        for token in tokens:
            if len(token) > 2:
                common.append(token)
        return list(dict.fromkeys(common))[:max_items]


def classify_description(description: str) -> ClassificationResult:
    """Public function exposed for the current API and tests.

    The return type is a stable schema that can keep the same API contract if a
    future ML classifier replaces the rule-based backend.
    """
    return DomainClassifier().classify(description)


