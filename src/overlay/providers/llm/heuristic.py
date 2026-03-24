import re

from overlay.domain.enums import CheckabilityLabel, ClaimType, ImportanceLabel
from overlay.domain.models import ClaimAnalysis, RetrievalPlan, VerdictDecision


class HeuristicLLMClient:
    name = "heuristic"

    _NON_CHECKABLE_PATTERNS = (
        "disaster",
        "broken",
        "out of control",
        "feel less safe",
        "terrible",
        "amazing",
    )
    _MAJOR_KEYWORDS = {
        "crime",
        "jobs",
        "inflation",
        "tax",
        "war",
        "health",
        "election",
        "bill",
        "law",
        "border",
        "immigration",
        "vote",
        "voted",
        "passed",
        "created",
        "cut",
    }
    _MONTHS = {
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
    }

    def extract_claims(self, text: str, speaker: str | None = None) -> list[ClaimAnalysis]:
        claims: list[ClaimAnalysis] = []
        for segment in self._split_atomic_claims(text):
            claims.append(self._classify_segment(segment, speaker))
        return claims or [self._classify_segment(text.strip(), speaker)]

    def plan_retrieval(self, claim: ClaimAnalysis) -> RetrievalPlan:
        queries = [claim.normalized_text]
        if claim.raw_text != claim.normalized_text:
            queries.append(claim.raw_text)
        if claim.claim_type == ClaimType.NUMERIC_STATISTICAL:
            queries.append(f"{claim.normalized_text} official statistics")
        elif claim.claim_type == ClaimType.LEGAL_PROCEDURAL:
            queries.append(f"{claim.normalized_text} official record")
        return RetrievalPlan(
            queries=list(dict.fromkeys(query for query in queries if query)),
            strategy="single_pass_web_search",
            rationale="Heuristic planner prioritizes direct claim text and one evidence-oriented variant.",
        )

    def explain_verdict(self, claim: ClaimAnalysis, verdict: VerdictDecision) -> VerdictDecision:
        if verdict.sources:
            source_titles = ", ".join(source.title for source in verdict.sources[:2])
            verdict.reason_long = (
                verdict.reason_long
                or f"Claim checked against {len(verdict.sources)} source(s), including {source_titles}."
            )
        else:
            verdict.reason_long = verdict.reason_long or "No sources were available for verification."
        return verdict

    def _split_atomic_claims(self, text: str) -> list[str]:
        working = re.sub(r"\s+", " ", text.strip())
        if not working:
            return []
        sentences = re.split(r"[.!?;]+", working)
        segments: list[str] = []
        for sentence in sentences:
            for part in re.split(r"\b(?:and|but)\b", sentence, flags=re.IGNORECASE):
                candidate = part.strip(" ,\"'")
                if not candidate:
                    continue
                segments.append(candidate)
        return segments

    def _classify_segment(self, segment: str, speaker: str | None) -> ClaimAnalysis:
        lowered = segment.lower()
        checkability_label, checkability_score = self._score_checkability(lowered)
        importance_label, importance_score = self._score_importance(lowered)
        return ClaimAnalysis(
            raw_text=segment,
            normalized_text=self._normalize_text(segment),
            speaker=speaker,
            claim_type=self._detect_claim_type(lowered),
            checkability_label=checkability_label,
            checkability_score=checkability_score,
            importance_label=importance_label,
            importance_score=importance_score,
        )

    def _normalize_text(self, text: str) -> str:
        normalized = text.strip()
        replacements = {
            r"\bwe\b": "the speaker's side",
            r"\bour\b": "the speaker's side's",
            r"\bmy opponent\b": "the opponent",
        }
        for pattern, replacement in replacements.items():
            normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
        normalized = normalized[:1].upper() + normalized[1:] if normalized else normalized
        return normalized

    def _score_checkability(self, lowered: str) -> tuple[CheckabilityLabel, float]:
        if any(pattern in lowered for pattern in self._NON_CHECKABLE_PATTERNS):
            return CheckabilityLabel.NOT_CHECKABLE, 0.1
        if re.search(r"\b\d+(?:\.\d+)?\b", lowered) or "%" in lowered:
            return CheckabilityLabel.CHECKABLE, 0.93
        if any(month in lowered for month in self._MONTHS) or re.search(r"\b20\d{2}\b", lowered):
            return CheckabilityLabel.CHECKABLE, 0.82
        if any(keyword in lowered for keyword in ("voted", "passed", "signed", "introduced", "created")):
            return CheckabilityLabel.CHECKABLE, 0.78
        if any(keyword in lowered for keyword in ("crime", "inflation", "unemployment", "immigration")):
            return CheckabilityLabel.PARTLY_CHECKABLE, 0.58
        return CheckabilityLabel.NOT_CHECKABLE, 0.22

    def _score_importance(self, lowered: str) -> tuple[ImportanceLabel, float]:
        if re.search(r"\b\d+(?:\.\d+)?\b", lowered) or any(keyword in lowered for keyword in self._MAJOR_KEYWORDS):
            return ImportanceLabel.MAJOR, 0.86
        return ImportanceLabel.MINOR, 0.32

    def _detect_claim_type(self, lowered: str) -> ClaimType:
        if re.search(r"\b\d+(?:\.\d+)?\b", lowered) or "%" in lowered:
            return ClaimType.NUMERIC_STATISTICAL
        if any(keyword in lowered for keyword in ("bill", "law", "voted", "passed", "signed")):
            return ClaimType.LEGAL_PROCEDURAL
        if any(month in lowered for month in self._MONTHS) or re.search(r"\b20\d{2}\b", lowered):
            return ClaimType.HISTORICAL_EVENT
        if any(keyword in lowered for keyword in ("policy", "administration", "government", "record")):
            return ClaimType.POLICY_RECORD
        if "because" in lowered or "caused" in lowered:
            return ClaimType.CAUSAL_CLAIM
        return ClaimType.GENERAL_FACTUAL
