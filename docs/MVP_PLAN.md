# Overlay MVP Plan

## Objective

Build a lean claim-checking backend that can:

1. accept transcript text in chunks
2. extract atomic factual claims
3. decide whether each claim is checkable
4. prioritize major claims over minor ones
5. retrieve evidence from the web
6. return a conservative verdict with citations

The first production target should be **near-real-time transcript checking**, not full live audio verification.

The preferred v1 direction is now a **hybrid LLM architecture**:

* OpenAI handles orchestration, claim reasoning, verification, and explanation
* retrieval stays behind provider adapters so OpenAI web search and Parallel can both be used

## Product Cut For v1

### In scope

* English transcript chunks
* debate, podcast, interview, and speech-style content
* atomic claim extraction
* checkability classification
* major vs minor claim prioritization
* evidence retrieval from controlled web sources
* conservative verdicting
* simple API feed for a frontend

### Out of scope

* direct microphone ingestion
* custom speech-to-text
* sub-second live TV overlays
* open-ended web crawling
* causal or opinion-heavy claims
* perfect automation for ambiguous rhetoric

## Core Product Decision

There are really two products hidden in the vision:

1. a **transcript fact-checker**
2. a **live fact-checker**

The transcript checker should be built first. If that works, live mode becomes a transport problem rather than a product-definition problem.

That means the first system should assume an upstream source is already sending text like:

```json
{
  "session_id": "podcast_001",
  "speaker": "Host",
  "text": "violent crime is up 40 percent this year",
  "start_ms": 12000,
  "end_ms": 16000
}
```

## LLM-First Architecture Decision

The product should lean into LLMs heavily, but not let any single model response become the source of truth.

Recommended division of responsibilities:

* LLMs perform extraction, decomposition, normalization, planning, contradiction detection, synthesis, and explanation
* retrieval providers gather live evidence from the web
* the application layer enforces source policy, verdict mapping, storage, and auditability

This keeps the system agentic without turning it into an untraceable black box.

## Claim Model

Each utterance can produce zero or more atomic claims.

Example:

> "We cut inflation, created two million jobs, and passed the bill in March."

Should become:

* inflation fell
* two million jobs were created
* the bill passed in March

Each atomic claim should be scored on **three separate axes**:

### 1. Checkability

* `checkable`
* `partly_checkable`
* `not_checkable`

### 2. Verdict

Internal:

* `supported`
* `contradicted`
* `mixed_evidence`
* `misleading_needs_context`
* `insufficient_evidence`
* `not_checkable`

Public:

* `correct`
* `contested`
* `not_true`

### 3. Importance

This is the missing product dimension behind "minor versus major".

Recommended v1 labels:

* `major`
* `minor`

Use importance to drive queue priority and frontend prominence, not truth standards.

## What Counts As Major vs Minor

### Major claim

A claim should be marked `major` if one or more of these are true:

* it is central to the speaker's argument
* it contains a specific number, rate, ranking, or trend
* it concerns crime, immigration, jobs, inflation, tax, war, health, elections, or legislation
* it accuses a person, party, or institution of a concrete action
* it is likely to be clipped, quoted, or repeated by viewers

Examples:

* "violent crime rose 40 percent this year"
* "my opponent voted against the border bill"
* "we created two million jobs"

### Minor claim

A claim should be marked `minor` if it is factual but lower-stakes:

* supporting detail rather than the core argument
* low-impact timeline detail
* narrow attribution detail with limited public consequence
* factual but not worth delaying more important claims

Examples:

* "that meeting happened on a Tuesday"
* "the report came out in April"

### Important rule

`major` does not mean "more likely false". It only means "more valuable to check first".

## Lean Technical Architecture

### Recommended stack

* `FastAPI` for HTTP API
* `Pydantic` for request and response contracts
* `SQLite` for v1 persistence
* `SQLAlchemy` for models and queries
* `httpx` for provider integrations and page fetches
* `OpenAI Responses API` for orchestration and tool-using reasoning
* provider adapters for retrieval

### Recommended provider split

* `OpenAI` for:
  * claim extraction
  * claim normalization
  * checkability scoring
  * importance scoring
  * verification reasoning
  * short and long explanation writing
  * multi-step orchestration
* `OpenAI web_search` for:
  * broad live web lookup
  * fast prototyping
  * a default retrieval path for many claims
* `Parallel` for:
  * deeper async research on higher-value claims
  * multi-hop evidence gathering
  * transcript batch analysis or escalations

The important implementation detail is that retrieval should not be hard-wired to one vendor.

### What not to add yet

Do not add these in the first iteration unless a concrete need appears:

* Postgres
* Redis
* Celery
* a vector database
* a browser automation stack
* direct audio ingestion

SQLite is enough for the first version because you need persistence, caching, auditability, and repeatable tests, but not heavy write throughput yet.

Also avoid building a custom agent framework too early. Start with a small number of explicit internal services and add more agent behavior only where it improves quality or latency.

### Why a database is still worth it

Even for a lean build, a database is useful because you need to store:

* transcript chunks
* extracted claims
* verdict state
* evidence source metadata
* retries and failures
* cached duplicate claims

For v1, use SQLite locally. If the product becomes truly live or multi-user, move the same model to Postgres.

## Service Boundaries

Keep the code modular, but do not split into separate deployable services yet.

Suggested modules:

* `ingestion`
* `claim_extraction`
* `checkability`
* `normalization`
* `importance`
* `orchestration`
* `retrieval`
* `verification`
* `explanations`
* `storage`

This should stay as one FastAPI app with well-separated internal services.

## Agent Topology

The clean v1 pattern is not "one giant agent". It is a small set of focused agent-like stages.

Recommended stages:

* `claim agent`
  * extracts atomic claims
  * labels rhetoric vs factual assertion
* `triage agent`
  * scores checkability
  * scores importance as major or minor
* `query planner agent`
  * generates one or more retrieval plans per claim
  * decides whether the cheap path is enough
* `retrieval workers`
  * run external search and fetch steps in parallel
* `verifier agent`
  * compares evidence against the normalized claim
  * chooses an internal verdict
* `explanation agent`
  * produces the UI-facing reason text and citations

These can all be implemented as normal services first. "Agent" here means role and responsibility, not necessarily a separate runtime.

## Retrieval Strategy

The retrieval system is the highest-risk part of the product. Keep it narrow.

Source priority:

1. official sources
2. public records
3. established fact-check organizations
4. reputable reporting

For v1, retrieval should be provider-driven rather than crawler-driven:

* submit a search query
* collect top candidates
* score and deduplicate them
* fetch a small number of pages
* extract only the evidence needed

That keeps the system controllable and auditable.

### Retrieval adapter model

Define a simple retrieval interface from the start, for example:

* `plan_queries(claim) -> list[query]`
* `search(query) -> list[source_candidate]`
* `fetch(source_candidate) -> source_document`
* `extract_evidence(claim, source_document) -> evidence_snippet`

Initial adapters:

* `openai_web_search`
* `parallel_search`

That lets the app route claims based on cost, latency, and difficulty.

### Routing policy

Recommended v1 routing:

* use `openai_web_search` as the default first-pass retrieval path
* escalate to `parallel_search` when:
  * the claim is `major`
  * evidence is mixed
  * the first pass returns weak or conflicting coverage
  * a transcript batch run can tolerate more latency

## Processing Flow

### Transcript mode

1. transcript chunk arrives
2. system stores raw chunk
3. claim agent emits atomic claims
4. triage scores checkability and importance
5. only checkable claims continue
6. major claims go to the front of the queue
7. query planner creates retrieval queries
8. retrieval adapter gathers evidence candidates
9. verifier produces internal verdict and confidence
10. public verdict is mapped
11. explanation service formats the result
12. frontend feed is updated

### Live mode later

Live mode can reuse the exact same pipeline, with only two additions:

* upstream streaming transcription
* websocket or server-sent events for client updates

## Minimal API Shape

Recommended first endpoints:

* `POST /sessions`
* `POST /sessions/{session_id}/chunks`
* `POST /claims/analyze`
* `GET /claims/{claim_id}`
* `GET /sessions/{session_id}/feed`

Recommended internal-only or future endpoints:

* `POST /claims/{claim_id}/verify`
* `POST /claims/{claim_id}/recheck`
* `GET /sessions/{session_id}/events`

The `POST /claims/analyze` route is useful for direct testing before the full session flow is finished.

## Suggested Data Model

Tables or equivalent models:

* `sessions`
* `transcript_chunks`
* `claims`
* `sources`
* `claim_sources`
* `verdicts`

Recommended fields on `claims`:

* `id`
* `session_id`
* `chunk_id`
* `speaker`
* `raw_text`
* `normalized_text`
* `claim_type`
* `checkability_label`
* `checkability_score`
* `importance_label`
* `importance_score`
* `status`
* `retrieval_strategy`

Recommended fields on `sources`:

* `id`
* `claim_id`
* `provider`
* `source_type`
* `title`
* `url`
* `snippet`
* `published_at`
* `retrieved_at`
* `quality_score`

## First Build Sequence

### Phase 0: foundation

* set up app structure
* add typed schemas
* add SQLite models
* add local config management
* add basic tests
* define interfaces for LLM orchestration and retrieval adapters

### Phase 1: offline transcript claim analyzer

* accept transcript chunk input
* extract atomic claims
* assign checkability and importance
* return placeholder verdict objects without live retrieval

This gives a usable internal tool fast.

### Phase 2: evidence-backed verification

* add OpenAI orchestration client
* add `openai_web_search` adapter
* add evidence ranking
* add verifier
* attach citations and short explanations

This is the first version that should be shown to users.

### Phase 3: near-real-time session feed

* background processing
* feed endpoint
* polling or push updates
* dedupe repeated talking points
* add `parallel_search` escalation path for major or ambiguous claims

### Phase 4: live audio mode

* connect transcription service
* chunk streaming input
* latency optimization

## Recommended Immediate Next Steps

These are the next practical moves for the repo:

1. create the real FastAPI app structure from the vision doc
2. add a SQLite-backed persistence layer
3. define `LLMClient` and `RetrievalProvider` interfaces
4. implement `POST /claims/analyze` first
5. stub the pipeline with deterministic interfaces
6. add a transcript fixture test set with obvious true, false, rhetorical, and ambiguous claims

If the first endpoint can reliably produce:

* atomic claims
* checkability
* importance
* placeholder verdict state

then the backend shape is correct and retrieval can be added without rewriting the system.

## Open Decisions

These do not need to be fully settled before coding starts:

* which OpenAI model to use by default for each stage
* when a claim should escalate from OpenAI web search to Parallel
* whether background work stays in-process or moves to a queue
* whether the frontend uses polling, SSE, or websockets

They should stay behind interfaces from day one.

## Bottom Line

The lean path is:

* start with transcript chunks
* use one FastAPI app
* keep persistence in SQLite
* use OpenAI as the orchestration brain
* treat retrieval as a swappable provider layer
* separate claim importance from claim truth
* start with OpenAI web search and add Parallel as an escalation path
* defer live audio until the transcript pipeline is reliable

That is the shortest path to a useful system instead of an overbuilt one.
