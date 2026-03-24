from enum import StrEnum


class ClaimType(StrEnum):
    NUMERIC_STATISTICAL = "numeric_statistical"
    LEGAL_PROCEDURAL = "legal_procedural"
    HISTORICAL_EVENT = "historical_event"
    POLICY_RECORD = "policy_record"
    CAUSAL_CLAIM = "causal_claim"
    GENERAL_FACTUAL = "general_factual"


class CheckabilityLabel(StrEnum):
    CHECKABLE = "checkable"
    PARTLY_CHECKABLE = "partly_checkable"
    NOT_CHECKABLE = "not_checkable"


class ImportanceLabel(StrEnum):
    MAJOR = "major"
    MINOR = "minor"


class InternalVerdict(StrEnum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    MIXED_EVIDENCE = "mixed_evidence"
    MISLEADING_NEEDS_CONTEXT = "misleading_needs_context"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NOT_CHECKABLE = "not_checkable"


class PublicVerdict(StrEnum):
    CORRECT = "correct"
    CONTESTED = "contested"
    NOT_TRUE = "not_true"


class EvidenceStance(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    MIXED = "mixed"
    CONTEXT = "context"
    UNKNOWN = "unknown"
