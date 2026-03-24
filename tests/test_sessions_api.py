import base64


def test_session_chunk_ingestion_populates_feed_and_events(client):
    session_response = client.post("/sessions", json={"title": "Debate Night"})
    session_id = session_response.json()["session_id"]

    ingest_response = client.post(
        f"/sessions/{session_id}/chunks",
        json={
            "speaker": "Candidate A",
            "text": "We created 2 million jobs last year.",
            "verify": True,
            "start_ms": 1000,
            "end_ms": 2000,
        },
    )

    assert ingest_response.status_code == 200
    assert ingest_response.json()["status"] == "accepted"

    feed_response = client.get(f"/sessions/{session_id}/feed")
    events_response = client.get(f"/sessions/{session_id}/events")

    assert feed_response.status_code == 200
    feed = feed_response.json()
    assert feed["count"] == 1
    assert feed["items"][0]["verdict"] == "correct"

    assert events_response.status_code == 200
    events = events_response.json()["events"]
    assert [event["event_type"] for event in events] == [
        "session.created",
        "chunk.accepted",
        "chunk.processed",
    ]


def test_session_feed_dedupes_repeated_talking_points(client):
    session_id = client.post("/sessions", json={"title": "Interview"}).json()["session_id"]
    payload = {
        "speaker": "Candidate A",
        "text": "We created 2 million jobs last year.",
        "verify": True,
    }

    client.post(f"/sessions/{session_id}/chunks", json=payload)
    client.post(f"/sessions/{session_id}/chunks", json=payload)

    deduped = client.get(f"/sessions/{session_id}/feed").json()
    raw = client.get(f"/sessions/{session_id}/feed", params={"dedupe": "false"}).json()

    assert deduped["count"] == 1
    assert deduped["items"][0]["occurrence_count"] == 2
    assert raw["count"] == 2


def test_session_audio_chunk_ingestion_transcribes_and_processes(client):
    session_id = client.post("/sessions", json={"title": "Podcast"}).json()["session_id"]
    transcript_text = "Violent crime rose 40 percent this year."
    audio_base64 = base64.b64encode(transcript_text.encode("utf-8")).decode("utf-8")

    response = client.post(
        f"/sessions/{session_id}/audio-chunks",
        json={
            "audio_base64": audio_base64,
            "mime_type": "audio/wav",
            "speaker": "Host",
            "verify": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript_text"] == transcript_text

    feed = client.get(f"/sessions/{session_id}/feed").json()
    events = client.get(f"/sessions/{session_id}/events").json()["events"]

    assert feed["items"][0]["verdict"] == "not_true"
    assert "audio.transcribed" in [event["event_type"] for event in events]


def test_session_events_support_cursor_filtering(client):
    session_id = client.post("/sessions", json={"title": "Cursor Test"}).json()["session_id"]
    client.post(
        f"/sessions/{session_id}/chunks",
        json={"speaker": "Candidate A", "text": "Inflation fell from 8% to 3%.", "verify": True},
    )

    all_events = client.get(f"/sessions/{session_id}/events").json()
    later_events = client.get(
        f"/sessions/{session_id}/events",
        params={"after": 1},
    ).json()

    assert all_events["next_cursor"] >= 3
    assert all(event["cursor"] > 1 for event in later_events["events"])


def test_session_routes_return_404_for_missing_session(client):
    response = client.get("/sessions/sess_missing/feed")

    assert response.status_code == 404
