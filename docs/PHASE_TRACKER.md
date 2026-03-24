# Phase Tracker

## Scope

Current delivery target:

* phase 0 foundation
* phase 1 transcript analysis
* phase 2 evidence-backed verification
* phase 3 near-real-time session feed
* phase 4 live audio ingestion

## Status

### Phase 0

Status: complete

Outcomes:

* FastAPI app factory and CLI entrypoint added
* app settings and environment-driven configuration added
* SQLite persistence layer added with SQLAlchemy models
* `LLMClient` and retrieval provider interfaces added
* deterministic local providers added for development and tests

### Phase 1

Status: complete

Outcomes:

* transcript text can be analyzed through `POST /claims/analyze`
* utterances are split into atomic claims
* claims are scored for checkability and importance
* analyzed claims are persisted and retrievable through `GET /claims/{claim_id}`

### Phase 2

Status: complete

Outcomes:

* verification pipeline added with retrieval registry and verdict mapping
* mock evidence retrieval added for deterministic verification
* OpenAI Responses and OpenAI web search adapters added
* Parallel search adapter added as an escalation-capable retrieval provider
* verified claims return verdicts, explanations, and source lists

### Phase 3

Status: complete

Outcomes:

* session creation endpoint added
* transcript chunk ingestion endpoint added
* background processing flow added for session chunks
* session feed endpoint added
* session events endpoint added
* repeated talking points are deduped in the feed

### Phase 4

Status: complete

Outcomes:

* transcription provider abstraction added
* mock transcription provider added for local development and tests
* OpenAI audio transcription adapter added
* live audio chunk ingestion endpoint added
* audio is transcribed and routed through the same claim analysis pipeline

## Test Expectations

The implementation should be validated with:

* API tests for health and claim analysis routes
* persistence tests for stored claims
* service tests for retrieval escalation and verdict logic

Final review checkpoint:

* user verifies architecture
* user verifies behavior
* user decides whether to refine the live path before production hardening

## Verification Outcome

Latest result:

* `uv run pytest --cov=overlay --cov-report=term-missing -q`
* 39 tests passed
* 99% total line coverage
