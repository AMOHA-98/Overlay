from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from overlay.api.app import create_app
from overlay.core.config import Settings


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'overlay-test.db'}",
        llm_provider="heuristic",
        retrieval_provider="mock",
    )


@pytest.fixture()
def client(settings: Settings) -> TestClient:
    app = create_app(settings)
    return TestClient(app)
