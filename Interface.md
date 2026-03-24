# Overlay Interface

## Purpose

This document defines the concrete frontend build spec for Overlay.

It covers:

* the product shell
* the browser extension surfaces
* the link-analysis workflow
* the UI components
* frontend state and API mapping
* MVP implementation scope

This spec is intentionally concrete enough to build from.

## Product Shape

Overlay should ship as **one browser extension product** with two entry paths:

* `Mode 1`: paste a link and analyze it
* `Mode 2`: analyze the current browser tab and follow results in a companion panel

Mode 1 is not a separate product. It is a workflow inside the extension.

The main shell is:

* browser extension popup
* browser extension side panel

Optional later additions such as a small overlay can be considered future enhancements, but they are out of scope for this spec.

## Primary UX Decision

The **side panel** is the primary interface.

Reasons:

* it can show citations and nuance without cluttering the video
* it can support both async and near-live sessions
* it maps directly to the backend feed model
* it is easier to trust than an intrusive on-screen overlay

## Supported Content Types

Initial supported content:

* YouTube videos
* debate replay links
* livestream pages where a transcript or stream text is available

Fallback input:

* pasted transcript text later if needed

## Extension Surfaces

### 1. Popup

The popup is the control surface.

Responsibilities:

* detect current supported page
* allow pasted-link analysis
* open the side panel
* show current session state
* list a few recent sessions

The popup is small and task-oriented. It should not attempt to show the full claim timeline.

### 2. Side Panel

The side panel is the main workspace.

Responsibilities:

* display session status
* display the active claim
* display the rolling timeline feed
* allow filtering
* expose source links and expanded evidence
* sync to playback time when possible

This is where the user spends most of their time.

## Core Flows

## Flow A

### Paste link and analyze

1. user opens popup
2. user pastes a YouTube or debate link
3. user presses `Analyze link`
4. extension creates a backend session
5. extension starts ingesting transcript chunks
6. side panel opens automatically
7. side panel shows loading state, then live-updating claim feed

This is mode 1.

## Flow B

### Analyze current tab

1. user is already on a supported video page
2. user opens popup
3. user presses `Analyze current tab`
4. extension reads current page URL
5. extension creates a backend session
6. transcript processing starts
7. side panel opens and follows the session

This is mode 2.

## Flow C

### Continue watching with companion panel

1. analysis is already running
2. user watches content normally
3. side panel updates as claims arrive
4. current playback time is compared with claim timestamps
5. nearest claim is highlighted

## UI Information Hierarchy

The interface should prioritize information in this order:

1. active claim
2. verdict
3. explanation
4. sources
5. older claims
6. metadata and controls

The user should always be able to tell:

* what claim is active now
* what the current verdict is
* why the system said that
* where the evidence came from

## Popup Spec

## Layout

The popup should be around a compact vertical layout with four sections:

### Section 1

Brand and status:

* product name
* short one-line status

Example status text:

* `Ready to analyze this video`
* `No supported media detected`
* `Session running`

### Section 2

Current-tab actions:

* `Analyze current tab`
* `Open panel`

Rules:

* disable `Analyze current tab` if the page is unsupported
* if a session is already running for the same URL, label changes to `Resume analysis`

### Section 3

Paste-link input:

* single text input
* `Analyze link` button

Behavior:

* validate URL format lightly
* support direct paste and submit
* on submit, start a new session and open side panel

### Section 4

Recent sessions:

* last 3 to 5 sessions
* title or URL host
* status
* open button

## Popup States

The popup must support:

* idle
* unsupported page
* starting session
* session running
* session failed

## Popup Components

Required components:

* `CurrentTabCard`
* `LinkInputForm`
* `RecentSessionsList`
* `SessionStatusPill`

## Side Panel Spec

## Layout

The side panel should have five vertical sections:

### Section 1

Session header:

* source title
* source URL host
* session state
* last updated time

Actions:

* `Refresh`
* `Recheck later`
* `Open source`

### Section 2

Playback and sync strip:

* current playback time
* sync status
* active speaker if known

If playback sync is not available, show:

* `Timeline sync unavailable`

### Section 3

Active claim card:

This is the most important card.

It should show:

* speaker
* timestamp
* raw quote
* normalized claim
* verdict badge
* confidence
* short explanation
* top 1 to 3 sources
* expand button

### Section 4

Filters and summary:

* verdict filter
* speaker filter
* major-only toggle
* contested-only toggle
* total claims count

### Section 5

Timeline feed:

Scrollable list of claim cards ordered by time.

Behavior:

* active or nearest claim is highlighted
* duplicate repeated claims are collapsed by default
* user can expand duplicates to inspect repeated occurrences later if needed

## Side Panel States

The side panel must support:

* no session selected
* session initializing
* transcript loading
* claim feed live-updating
* completed analysis
* error state

### Empty state

Show:

* short explanation of what Overlay does
* `Analyze current tab`
* `Paste link`

### Loading state

Show:

* session title or URL
* skeleton active claim card
* timeline placeholders
* text such as `Analyzing transcript and checking claims`

### Error state

Show:

* plain-language error
* retry button
* raw technical details hidden behind a disclosure

## Claim Card Spec

The claim card is the core reusable UI object.

## Compact card fields

Required:

* verdict badge
* timestamp
* speaker
* raw quote
* short explanation
* one top source

Optional:

* confidence
* occurrence count
* active marker

## Expanded card fields

Required:

* normalized claim
* internal verdict
* confidence
* source list
* longer explanation if available
* all linked timestamps or occurrences if deduped

Actions:

* `Open source`
* `Jump to time`

## Verdict Badge Spec

The verdict badge should use a consistent visual system:

* `correct`
* `contested`
* `not true`

Recommended tone:

* `correct`: calm green
* `contested`: muted amber
* `not true`: restrained red

Do not use aggressive styling or flashing UI.

## Filters Spec

Initial filters:

* all
* major only
* correct
* contested
* not true
* speaker

Behavior:

* filters should update instantly on the client using fetched feed data
* the default view is all claims

## Session Data Model For Frontend

The frontend should treat this as the minimal session state:

```ts
type SessionState = {
  sessionId: string;
  sourceUrl?: string;
  title?: string;
  status: "idle" | "starting" | "running" | "completed" | "error";
  lastCursor: number;
  activeTimestampMs?: number;
  activeClaimId?: string;
};
```

The feed item shape should map to the backend feed endpoint:

```ts
type FeedItem = {
  claim_id: string;
  speaker?: string | null;
  quote: string;
  claim: string;
  verdict?: "correct" | "contested" | "not_true" | null;
  internal_verdict?: string | null;
  confidence?: number | null;
  reason_short?: string | null;
  sources: Array<{
    provider: string;
    title: string;
    url: string;
    source_type: string;
  }>;
  occurrence_count: number;
  created_at: string;
};
```

## Backend API Mapping

The current frontend should rely on these routes:

### Session creation

`POST /sessions`

Used when:

* user pastes a link
* user analyzes current tab

### Chunk ingestion

`POST /sessions/{session_id}/chunks`

Used when:

* transcript chunks are available in text form

### Audio ingestion

`POST /sessions/{session_id}/audio-chunks`

Used when:

* live or near-live audio is being processed

### Feed polling

`GET /sessions/{session_id}/feed`

Used by:

* side panel
* session resume

### Events polling

`GET /sessions/{session_id}/events?after=<cursor>`

Used by:

* session progress updates
* incremental UI status changes

### Claim detail

`GET /claims/{claim_id}`

Used when:

* user expands a claim deeply

## Frontend State Strategy

Recommended frontend state model:

* local UI state for filters, expansion, active tab, loading states
* session store for current session metadata
* feed store keyed by `session_id`
* event cursor store keyed by `session_id`

Do not overcomplicate this with heavy client state tooling initially.

A simple store model is enough:

* React context plus reducer
* or Zustand if preferred

## Polling Strategy

For MVP, polling is acceptable.

Recommended polling:

* `events`: every 2 to 3 seconds while session is active
* `feed`: refresh after event updates or every 5 seconds while active

Later, this can move to SSE or websockets if needed.

## Playback Sync Strategy

For YouTube or supported media pages:

* read current video time from the page
* compare it with claim timestamps
* select the nearest claim within a small tolerance window

Recommended tolerance:

* about 8 to 12 seconds

If no claim is close enough:

* keep the timeline visible
* remove active highlight

Do not fake precision the system does not have.

## Site Integration Rules

The extension should support a thin site adapter layer.

Initial adapter:

* YouTube

Responsibilities:

* detect video URL
* detect title if easy
* read current playback time
* trigger re-sync when video time changes

Do not tightly couple the whole extension to YouTube-specific DOM selectors. Keep that logic behind a site adapter module.

## Suggested Frontend Architecture

Recommended structure:

```text
extension/
  manifest.json
  popup/
    PopupApp.tsx
    components/
  sidepanel/
    SidePanelApp.tsx
    components/
  content/
    youtubeAdapter.ts
    pageBridge.ts
  shared/
    api/
    store/
    models/
    hooks/
    utils/
```

## Component Inventory

### Popup

* `PopupApp`
* `CurrentTabCard`
* `LinkInputForm`
* `RecentSessionItem`
* `StatusPill`

### Side panel

* `SidePanelApp`
* `SessionHeader`
* `PlaybackSyncBar`
* `ActiveClaimCard`
* `FilterBar`
* `TimelineFeed`
* `TimelineClaimCard`
* `EvidenceDrawer`
* `EmptyState`
* `LoadingState`
* `ErrorState`

## Design Direction

The UI should feel editorial and precise, not gamer-style or dashboard sludge.

Guidelines:

* light theme first
* strong typography hierarchy
* restrained color system
* verdict colors should be clear but not loud
* evidence links should feel primary
* whitespace should carry most of the layout clarity

Avoid:

* neon colors
* overly animated verdict transitions
* giant confidence meters
* cluttered cards

## Accessibility Requirements

Minimum requirements:

* keyboard navigable popup and side panel
* sufficient color contrast
* verdict not encoded by color alone
* expandable cards usable without a mouse
* source links clearly labeled

## MVP Build Scope

## Must build now

* extension popup
* side panel
* pasted-link analysis flow
* analyze-current-tab flow
* session feed display
* active claim card
* source links
* verdict filters
* event polling

## Can wait

* full transcript paste fallback UI
* advanced source-type filters
* user notes
* saved bookmarks
* account system

## Success Criteria

The interface is good enough when a user can:

1. open a YouTube debate
2. click the extension
3. start analysis in one action
4. watch a live-updating feed of claims
5. understand the current claim and verdict quickly
6. inspect the evidence in one click

And separately:

1. paste a link
2. receive a structured claim timeline
3. review verdicts by timestamp without watching live

## Final Build Recommendation

Build the frontend in this order:

1. popup with pasted-link submission
2. side panel with session header and timeline feed
3. claim card and evidence drawer
4. current-tab detection and playback sync
5. recent sessions and polish

This gives you a usable product quickly while keeping the frontend aligned with the backend you already built.
