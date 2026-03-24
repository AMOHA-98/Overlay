def test_healthcheck_returns_provider_configuration(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "llm_provider": "heuristic",
        "retrieval_provider": "mock",
        "transcription_provider": "mock",
    }
