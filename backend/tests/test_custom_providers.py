from __future__ import annotations

import httpx
import pytest

from app.providers.adapters import OpenAICompatibleAdapter
from app.providers.registry import ProviderRouter


@pytest.fixture(autouse=True)
def _isolate_network(monkeypatch):
    async def _fail(*_args, **_kwargs):
        raise RuntimeError("network disabled in custom provider tests")

    monkeypatch.setattr(httpx.AsyncClient, "post", _fail)
    monkeypatch.setattr(httpx.AsyncClient, "request", _fail)


def test_custom_provider_crud_and_isolation(client, auth):
    created = client.post(
        "/api/providers/custom",
        json={
            "name": "my-free-llm",
            "display_name": "My Free LLM",
            "base_url": "https://llm.example.com/v1",
            "model": "local-free-model",
            "api_key": "custom-secret-123456",
            "note": "free tier",
        },
        headers=auth,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    provider_id = body["id"]
    assert body["configured"] is True
    assert body["free_tier_status"] == "user_declared_free"
    assert "custom-secret-123456" not in created.text

    listed = client.get("/api/providers", headers=auth).json()
    names = [item["name"] for item in listed]
    assert provider_id in names

    other = client.post(
        "/api/auth/register",
        json={"email": "custom-other@example.com", "password": "password123", "name": "Other"},
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    other_names = [item["name"] for item in client.get("/api/providers", headers=other_headers).json()]
    assert provider_id not in other_names
    assert client.delete(f"/api/providers/custom/{provider_id}", headers=other_headers).status_code == 404

    updated = client.patch(
        f"/api/providers/custom/{provider_id}",
        json={"enabled": False, "model": "another-free-model"},
        headers=auth,
    )
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False

    deleted = client.delete(f"/api/providers/custom/{provider_id}", headers=auth)
    assert deleted.status_code == 204


def test_custom_provider_requires_http_url(client, auth):
    response = client.post(
        "/api/providers/custom",
        json={
            "name": "bad",
            "base_url": "ftp://nope",
            "model": "m",
            "api_key": "secret-123456",
        },
        headers=auth,
    )
    assert response.status_code == 422


def test_router_includes_custom_provider(monkeypatch):
    class Row:
        id = "custom-1"
        name = "custom-free"
        display_name = "Custom Free"
        base_url = "https://llm.example.com/v1"
        model = "free-model"
        modality = "text"
        encrypted_key = ""
        enabled = True
        created_at = None

    class FakeQuery:
        def where(self, *_args, **_kwargs):
            return self

        def order_by(self, *_args, **_kwargs):
            return self

    class FakeDb:
        def scalars(self, statement, *_args, **_kwargs):
            class Result:
                def __iter__(self_inner):
                    if "user_providers" in str(statement):
                        return iter([Row()])
                    return iter([])

            return Result()

    router = ProviderRouter(db=FakeDb(), user_id="u1")
    custom = [adapter for adapter in router.text_adapters if adapter.name == "custom-1"]
    assert len(custom) == 1
    assert custom[0].base_url == "https://llm.example.com/v1"


def test_openai_compatible_adapter_uses_chat_completions():
    adapter = OpenAICompatibleAdapter(
        name="x", base_url="https://llm.example.com/v1/", model="m", api_key="k"
    )
    assert adapter.base_url == "https://llm.example.com/v1"
    assert adapter.configured is True
    assert adapter.name == "x"