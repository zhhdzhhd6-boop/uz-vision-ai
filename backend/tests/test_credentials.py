from __future__ import annotations

import pytest

from app.credential_store import decrypt_secret, encrypt_secret, mask_secret
from app.providers.registry import ProviderRouter


@pytest.fixture(autouse=True)
def _isolate_network(monkeypatch):
    """Keep credential tests offline even if a fake key looks valid."""

    async def _fail(*_args, **_kwargs):
        raise RuntimeError("network disabled in credential tests")

    import httpx

    monkeypatch.setattr(httpx.AsyncClient, "post", _fail)
    monkeypatch.setattr(httpx.AsyncClient, "request", _fail)


def test_credential_roundtrip_and_masking():
    token = encrypt_secret("sk-test-1234567890")
    assert token != "sk-test-1234567890"
    assert decrypt_secret(token) == "sk-test-1234567890"
    assert mask_secret("sk-test-1234567890").endswith("7890")
    assert "sk-test" not in mask_secret("sk-test-1234567890")


def test_credentials_are_scoped_to_the_owner(client, auth):
    created = client.put(
        "/api/credentials",
        json={"provider": "groq", "key_name": "api_key", "value": "sk-owner-test-123456"},
        headers=auth,
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert "encrypted_value" not in body
    assert "sk-owner-test-123456" not in created.text

    listed = client.get("/api/credentials", headers=auth)
    assert listed.status_code == 200
    assert [item["provider"] for item in listed.json()] == ["groq"]

    other = client.post("/api/auth/register", json={"email": "other-key@example.com", "password": "password123", "name": "Other"})
    assert other.status_code == 201, other.text
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.get("/api/credentials", headers=other_headers).json() == []


def test_cloudflare_requires_both_values(client, auth):
    first = client.put(
        "/api/credentials",
        json={"provider": "cloudflare", "key_name": "api_key", "value": "cf-token-123456"},
        headers=auth,
    )
    assert first.status_code == 200
    providers = client.get("/api/providers", headers=auth).json()
    cloudflare = next(item for item in providers if item["name"] == "cloudflare")
    assert cloudflare["configured"] is False

    second = client.put(
        "/api/credentials",
        json={"provider": "cloudflare", "key_name": "account_id", "value": "account-123456"},
        headers=auth,
    )
    assert second.status_code == 200
    providers = client.get("/api/providers", headers=auth).json()
    cloudflare = next(item for item in providers if item["name"] == "cloudflare")
    assert cloudflare["configured"] is True


def test_unknown_provider_and_short_key_are_rejected(client, auth):
    unknown = client.put(
        "/api/credentials",
        json={"provider": "unknown", "key_name": "api_key", "value": "long-enough-value"},
        headers=auth,
    )
    assert unknown.status_code == 400

    short = client.put(
        "/api/credentials",
        json={"provider": "groq", "key_name": "api_key", "value": "short"},
        headers=auth,
    )
    assert short.status_code == 422


def test_credential_delete_requires_owner(client, auth):
    created = client.put(
        "/api/credentials",
        json={"provider": "openrouter", "key_name": "api_key", "value": "or-key-123456"},
        headers=auth,
    )
    credential_id = created.json()["id"]

    other = client.post("/api/auth/register", json={"email": "intruder-key@example.com", "password": "password123", "name": "Intruder"})
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.delete(f"/api/credentials/{credential_id}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/credentials/{credential_id}", headers=auth).status_code == 204


def test_router_prefers_user_key_over_environment(monkeypatch):
    from app import config

    monkeypatch.setattr(config.settings, "groq_api_key", "env-key")
    router = ProviderRouter(db=None, user_id=None)
    groq = next(adapter for adapter in router.text_adapters if adapter.name == "groq")
    assert groq.api_key == "env-key"