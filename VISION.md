# Debate Fact Checker v1 Spec

## Goal

Build a debate fact-checking system that listens to candidate speech, extracts atomic factual claims, decides whether those claims are checkable, retrieves evidence, and returns a simple viewer-facing status:

* **correct**
* **contested**
* **not true**

The system is **not** a universal truth machine. It is an evidence-backed claim analysis system for political debate content.

The product goal is to help viewers quickly understand whether a candidate just made a measurable, evidence-checkable statement, and what the best available sources say about it.

For v1, the system should prioritize:

* measurable and documentable claims
* clean extraction of atomic claims from messy speech
* evidence-backed outputs with citations
* conservative verdicting when evidence is weak or mixed
* near-real-time or short-lag processing rather than hard live interruption

## Product framing

The system should be framed as a **debate claim analyzer** rather than a pure truth detector.

A debate utterance may contain:

* checkable factual claims
* partially checkable claims
* rhetoric
* insults or ad hominems
* opinions and value judgments
* predictions or hypotheticals

The system should only attempt verdicts on the parts that are meaningfully checkable.

## v1 Scope

Recommended v1 scope:

* political debate or interview transcript input
* English only
* text-first pipeline, with audio handled upstream or via a separate transcription service
* only claims that are tied to measurable facts, public records, official statistics, or well-documented events
* ignore or down-rank pure rhetoric, values, opinions, and predictions
* return one of three public states:

  * **correct**
  * **contested**
  * **not true**

Internally, the system should use a richer state model and compress to the public UI state.

## Core product behavior

### Input

The system receives transcript chunks such as:

> "we created 2 million jobs last year"

or

> "crime is out of control"

### Processing

The system should:

1. segment speech into candidate utterances
2. detect whether an utterance contains any check-worthy claim
3. extract one or more atomic claims
4. score each atomic claim for checkability
5. discard or mark rhetorical content as non-checkable
6. retrieve evidence for checkable claims
7. compare claim vs evidence
8. produce an internal verdict
9. map internal verdict to a viewer-facing state
10. return short explanation plus links to sources

### Output

Each processed claim should return:

* atomic claim text
* checkability classification
* public verdict
* internal verdict
* confidence
* short explanation
* source list
* optional expanded explanation

## What counts as a checkable claim

A claim is checkable if it:

* asserts something about the world
* can be tied to a measurable or documentable reference point
* has enough specificity to verify or falsify
* could plausibly be checked against a source

Examples:

### Checkable

* "we created 2 million jobs last year"
* "inflation fell from 8% to 3%"
* "this bill passed in march"
* "violent crime increased in 2024"

### Not checkable as stated

* "my opponent is a disaster"
* "the country is broken"
* "people feel less safe"
* "crime is out of control"

Some claims are not directly checkable as stated but may be **recoverable** through normalization.

Example:

* raw utterance: "crime is out of control"
* recovered measurable interpretation: "recorded violent crime has increased year-on-year"

That recovered interpretation should only be used if the system can do so conservatively and transparently.

## Public verdict model

### Viewer-facing states

* **correct**
* **contested**
* **not true**

### Internal verdict states

The internal system should use richer categories:

* supported
* contradicted
* mixed_evidence
* misleading_needs_context
* insufficient_evidence
* not_checkable

### Mapping

* supported -> correct
* contradicted -> not true
* mixed_evidence -> contested
* misleading_needs_context -> contested
* insufficient_evidence -> contested
* not_checkable -> no verdict or suppressed from live viewer surface

## High-level architecture

FastAPI should be the orchestration layer for the whole system.

Recommended architecture:

* **FastAPI app** for APIs and orchestration
* **LLM layer** for extraction, normalization, checkability judgment, and explanation
* **retrieval layer** for search and source collection
* **verification layer** for evidence comparison and verdicting
* **storage layer** for transcripts, claims, evidence, verdicts, and cached results
* **worker layer** for asynchronous processing

### Main flow

1. transcript chunk arrives
2. claim detection pipeline runs
3. atomic claims are created
4. each claim gets a checkability score
5. checkable claims enter evidence retrieval
6. evidence packets are assembled
7. verifier produces internal verdict
8. public verdict is derived
9. result is stored and returned to frontend

## Service architecture

Suggested service boundaries:

### 1. Ingestion service

Responsible for receiving transcript chunks.

Responsibilities:

* accept transcript chunk or utterance
* attach debate/session metadata
* attach speaker metadata if known
* push chunk into processing pipeline

### 2. Claim extraction service

Responsible for deciding whether a chunk contains factual claims and splitting into atomic claims.

Responsibilities:

* identify check-worthy content
* extract zero or more atomic claims
* preserve quote span and source utterance
* classify rhetoric vs factual assertion

### 3. Checkability service

Responsible for deciding whether an atomic claim is suitable for evidence retrieval.

Responsibilities:

* assign checkability score
* label as:

  * checkable
  * partly_checkable
  * not_checkable
* identify missing dimensions such as timeframe or metric

### 4. Claim normalization service

Responsible for rewriting messy speech into clean factual propositions.

Responsibilities:

* resolve pronouns if possible
* identify entities
* identify implied metric
* identify timeframe and geography
* generate a normalized claim string

Example:

Raw:

> "we created 2 million jobs last year"

Normalized:

> "The government created 2 million jobs in the country during the last calendar year"

### 5. Retrieval planning service

Responsible for deciding what kind of evidence the claim needs.

Responsibilities:

* classify claim type
* select search strategy
* determine likely source categories

Claim types may include:

* numeric_statistical
* legal_procedural
* historical_event
* quote_or_attribution
* policy_record
* causal_claim

### 6. Evidence retrieval service

Responsible for gathering source material.

Responsibilities:

* search official sources first
* search prior fact-checks second
* search reputable secondary reporting third
* deduplicate results
* collect snippets and metadata

### 7. Verification service

Responsible for comparing normalized claim against evidence.

Responsibilities:

* compare claim with retrieved evidence
* detect support, contradiction, or mixed evidence
* detect context mismatch or ambiguity
* produce internal verdict and confidence

### 8. Explanation service

Responsible for writing user-facing output.

Responsibilities:

* generate a short explanation
* generate expandable long explanation
* attach citations and source labels
* keep tone neutral and concise

### 9. Result storage service

Responsible for storing all intermediate and final artifacts.

Responsibilities:

* save utterances
* save atomic claims
* save evidence packets
* save verdicts
* cache repeated claims

## Suggested FastAPI project structure

```text
src/
  backend/
    core/
      config.py
      logging.py
      security.py
    api/
      routes/
        health.py
        ingest.py
        claims.py
        verdicts.py
        debates.py
      schemas/
        ingest.py
        claims.py
        verdicts.py
        common.py
    app/
      services/
        ingestion_service.py
        claim_extraction_service.py
        checkability_service.py
        normalization_service.py
        retrieval_planner_service.py
        evidence_retrieval_service.py
        verification_service.py
        explanation_service.py
        verdict_mapping_service.py
      prompts/
        claim_extraction.py
        checkability.py
        normalization.py
        verification.py
        explanation.py
      models/
        debate.py
        transcript_chunk.py
        atomic_claim.py
        evidence_packet.py
        verdict.py
    storage/
      connection.py
      debates_store.py
      transcript_store.py
      claims_store.py
      evidence_store.py
      verdicts_store.py
    workers/
      tasks.py
    tests/
      test_claim_extraction.py
      test_checkability.py
      test_verification.py
```

## Core data model

### DebateSession

```json
{
  "id": "debate_123",
  "title": "Prime Minister Debate",
  "started_at": "2026-03-24T20:00:00Z",
  "status": "active"
}
```

### TranscriptChunk

```json
{
  "id": "chunk_123",
  "debate_id": "debate_123",
  "speaker": "Candidate A",
  "text": "we created 2 million jobs last year",
  "start_ms": 124000,
  "end_ms": 129000,
  "created_at": "2026-03-24T20:10:00Z"
}
```

### AtomicClaim

```json
{
  "id": "claim_123",
  "chunk_id": "chunk_123",
  "raw_span": "we created 2 million jobs last year",
  "normalized_text": "The government created 2 million jobs during the last year",
  "claim_type": "numeric_statistical",
  "checkability_score": 0.93,
  "checkability_label": "checkable"
}
```

### EvidencePacket

```json
{
  "id": "evidence_123",
  "claim_id": "claim_123",
  "sources": [
    {
      "title": "Labour market overview",
      "publisher": "Official Statistics Office",
      "url": "https://example.com",
      "snippet": "Employment increased by ...",
      "source_type": "official_stat"
    }
  ]
}
```

### Verdict

```json
{
  "id": "verdict_123",
  "claim_id": "claim_123",
  "internal_verdict": "supported",
  "public_verdict": "correct",
  "confidence": 0.84,
  "reason_short": "Official labour data supports the employment increase, though the exact figure depends on the time window used.",
  "reason_long": "...",
  "created_at": "2026-03-24T20:10:09Z"
}
```

## API surface

### POST /ingest/transcript-chunk

Submit a new transcript chunk.

Request:

```json
{
  "debate_id": "debate_123",
  "speaker": "Candidate A",
  "text": "we created 2 million jobs last year",
  "start_ms": 124000,
  "end_ms": 129000
}
```

Response:

```json
{
  "chunk_id": "chunk_123",
  "status": "accepted"
}
```

### POST /claims/extract

Extract atomic claims from raw text.

### POST /claims/checkability

Return checkability score and label.

### POST /claims/verify

Run retrieval plus verification for a claim.

### GET /verdicts/{claim_id}

Fetch final verdict for a claim.

### GET /debates/{debate_id}/feed

Return processed claim cards for frontend rendering.

## Processing mode

For v1, use asynchronous processing instead of strict synchronous live response.

Recommended mode:

* transcript chunk accepted immediately
* processing pipeline runs in background worker
* frontend polls or subscribes for results

This gives flexibility for:

* slower evidence retrieval
* retries
* caching
* better source collection

## LLM responsibilities

The LLM should be used for:

* claim extraction
* atomic decomposition
* checkability scoring
* normalization
* evidence comparison
* explanation writing

The LLM should **not** be trusted as a source of truth without retrieval.

All factual verdicts must be grounded in retrieved evidence.

## Retrieval strategy

Suggested retrieval priority:

1. official primary sources
2. public records and legislative records
3. established fact-check organizations
4. reputable reporting and explainers

The system should prefer fewer high-quality sources over many noisy ones.

## Confidence and safety rules

The system should be conservative.

Rules:

* do not output **correct** or **not true** unless evidence quality is high enough
* map weak or mixed evidence to **contested**
* suppress verdicts for clearly rhetorical or opinion-only utterances
* store non-checkable claims for analysis, but do not surface them as fact checks

## Frontend output shape

The frontend should receive a compact claim card:

* speaker
* raw quote
* atomic claim
* public verdict
* confidence
* short explanation
* 1 to 3 source links
* expandable details

Example:

```json
{
  "speaker": "Candidate A",
  "quote": "we created 2 million jobs last year",
  "claim": "The government created 2 million jobs during the last year",
  "verdict": "correct",
  "confidence": 0.84,
  "reason_short": "Official labour data broadly supports the claim.",
  "sources": [
    {
      "title": "Labour market overview",
      "url": "https://example.com"
    }
  ]
}
```

## Non-goals for v1

Do not try to solve all of these in v1:

* perfect real-time on-air classification at sub-second latency
* universal political truth judgments
* deep multimodal verification
* robust cross-language support
* broad open-web crawling without source controls
* heavy causal inference or counterfactual claims

## Practical implementation notes

* Start with text input before live audio.
* Add audio transcription later as a separate service.
* Cache repeated claims aggressively because political debates repeat the same talking points.
* Save both raw utterance and normalized claim so audit is possible.
* Keep prompts modular and strongly typed with JSON outputs.
* Use background workers for retrieval and verification.
* Add a manual review mode later if needed.

## v1 Success criteria

A successful v1 should:

* detect check-worthy claims reliably enough to filter out most rhetoric
* split bundled statements into atomic claims
* retrieve relevant evidence for a narrow political domain
* return conservative, source-backed verdicts
* expose a clean API that a frontend can consume during debates or interviews

## Summary

This system is trying to achieve one thing well:

**turn messy political speech into evidence-backed atomic claim judgments that can be shown to users in a simple, defensible way**

FastAPI should serve as the orchestration and API layer, with separate services for claim extraction, checkability, normalization, retrieval, verification, and explanation.
