from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.routes import JOBS
from app.config import get_settings
from app.main import app


@pytest.fixture(autouse=True)
def clear_jobs() -> None:
    JOBS.clear()


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = get_settings()
    settings.enable_auth = False
    settings.storage_dir = tmp_path / "storage"
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return TestClient(app)
