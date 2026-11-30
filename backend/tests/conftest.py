from __future__ import annotations

import os
import tempfile
from pathlib import Path

TMP_DIR = Path(tempfile.mkdtemp(prefix="uzvision-tests-"))

os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DIR / 'test.db'}"
os.environ["MEDIA_DIR"] = str(TMP_DIR / "media")
os.environ["SECRET_KEY"] = "test-only-secret"
os.environ["DEV_AUTH_ENABLED"] = "true"
os.environ["ALLOW_OFFLINE_TEMPLATE"] = "true"
os.environ["FREE_ONLY_MODE"] = "true"
os.environ["PAID_API_REQUIRES_APPROVAL"] = "true"
os.environ["AUTO_PAID_FALLBACK"] = "false"
os.environ["NO_UNAUTHORIZED_BILLING"] = "true"
os.environ["DEFAULT_BUDGET_USD"] = "0"
for key in (
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "OPENROUTER_API_KEY",
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
):
    os.environ.pop(key, None)

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    from app import main as main_module

    main_module._rate_buckets.clear()
    yield
    main_module._rate_buckets.clear()


@pytest.fixture(autouse=True)
def _drain_background_jobs():
    """Let any background workflow tasks finish so they don't leak locks into the next test."""
    import time

    from app.director import orchestrator

    yield
    deadline = time.time() + 20.0
    while time.time() < deadline:
        tasks = [task for task in orchestrator._tasks.values() if not task.done()]
        if not tasks:
            break
        time.sleep(0.1)


@pytest.fixture(scope="session")
def token(client: TestClient) -> str:
    response = client.post("/api/auth/dev-login")
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture()
def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
