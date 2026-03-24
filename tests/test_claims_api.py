def test_analyze_extracts_atomic_claims(client):
    response = client.post(
        "/claims/analyze",
        json={
            "speaker": "Candidate A",
            "text": "We created 2 million jobs last year and my opponent voted against the bill.",
            "verify": False,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 2
    assert payload["claims"][0]["checkability_label"] == "checkable"
    assert payload["claims"][0]["importance_label"] == "major"
    assert payload["claims"][0]["verdict"] is None
    assert payload["claims"][1]["claim_type"] == "legal_procedural"


def test_analyze_marks_rhetoric_as_not_checkable(client):
    response = client.post(
        "/claims/analyze",
        json={
            "speaker": "Candidate A",
            "text": "My opponent is a disaster and the country is broken.",
            "verify": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 2
    assert {claim["checkability_label"] for claim in payload["claims"]} == {"not_checkable"}
    assert all(claim["verdict"] is None for claim in payload["claims"])


def test_analyze_with_verification_returns_supported_verdict(client):
    response = client.post(
        "/claims/analyze",
        json={
            "speaker": "Candidate A",
            "text": "We created 2 million jobs last year.",
            "verify": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    claim = payload["claims"][0]
    assert claim["verdict"]["internal_verdict"] == "supported"
    assert claim["verdict"]["public_verdict"] == "correct"
    assert claim["verdict"]["sources"][0]["title"] == "Labour market overview"


def test_analyze_with_verification_returns_contradicted_verdict(client):
    response = client.post(
        "/claims/analyze",
        json={
            "speaker": "Candidate A",
            "text": "Violent crime rose 40 percent this year.",
            "verify": True,
        },
    )

    assert response.status_code == 200
    claim = response.json()["claims"][0]
    assert claim["verdict"]["internal_verdict"] == "contradicted"
    assert claim["verdict"]["public_verdict"] == "not_true"


def test_get_claim_returns_persisted_claim(client):
    analyze_response = client.post(
        "/claims/analyze",
        json={
            "speaker": "Candidate A",
            "text": "Inflation fell from 8% to 3%.",
            "verify": True,
        },
    )
    claim_id = analyze_response.json()["claims"][0]["claim_id"]

    response = client.get(f"/claims/{claim_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["claim_id"] == claim_id
    assert payload["verdict"]["public_verdict"] == "correct"
    assert payload["verdict"]["sources"][0]["provider"] == "mock"


def test_get_claim_returns_404_for_missing_claim(client):
    response = client.get("/claims/claim_missing")

    assert response.status_code == 404
