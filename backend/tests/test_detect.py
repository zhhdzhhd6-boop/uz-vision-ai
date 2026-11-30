from __future__ import annotations

import httpx

from app.providers.detect import (
    classify_model,
    display_for_host,
    extract_cloudflare_account,
    group_models,
    host_of,
    normalize_base_url,
    pick_model,
    slug_for,
)


def test_normalize_strips_common_suffixes():
    assert normalize_base_url("https://api.example.com/v1/") == "https://api.example.com/v1"
    assert normalize_base_url("https://api.example.com/v1/chat/completions") == "https://api.example.com/v1"
    assert normalize_base_url("https://api.example.com/v1/models/") == "https://api.example.com/v1"
    assert normalize_base_url("  https://api.example.com/v1/embeddings  ") == "https://api.example.com/v1"


def test_host_of_handles_invalid():
    assert host_of("https://api.groq.com/openai/v1") == "api.groq.com"
    assert host_of("not a url") == ""


def test_extract_cloudflare_account():
    account = "0123456789abcdef0123456789abcdef"
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1"
    assert extract_cloudflare_account(url) == account
    assert extract_cloudflare_account("https://api.cloudflare.com/client/v4") == ""


def test_classify_model_modalities():
    assert classify_model("llama-3.1-8b-instruct") == "text"
    assert classify_model("@cf/black-forest-labs/flux-1-schnell") == "image"
    assert classify_model("whisper-large-v3") == "audio"


def test_pick_model_prefers_chat_and_free():
    models = [
        "text-embedding-3-small",
        "meta-llama/llama-3.3-70b-instruct",
        "llama-3.1-8b-instruct",
        "whisper-large-v3",
    ]
    picked = pick_model(models, "text")
    assert picked
    assert "embedding" not in picked
    assert "whisper" not in picked

    free_models = ["paid/model", "free/model:free"]
    assert pick_model(free_models, "text", prefer_free=True) == "free/model:free"


def test_group_models_splits_modalities():
    grouped = group_models(
        ["llama-3.1-8b", "flux-schnell", "whisper-large-v3", "gpt-image-1"]
    )
    assert grouped["text"] == ["llama-3.1-8b"]
    assert "flux-schnell" in grouped["image"]
    assert "gpt-image-1" in grouped["image"]
    assert grouped["audio"] == ["whisper-large-v3"]


def test_pick_model_empty_returns_blank():
    assert pick_model([], "text") == ""


def test_slug_and_display():
    slug = slug_for("https://api.deepseek.com/v1")
    assert slug.startswith("custom-api-deepseek-com-")
    assert len(slug) <= 80
    assert slug_for("https://api.deepseek.com/v1") == slug
    assert display_for_host("api.deepseek.com") == "DeepSeek"
    assert display_for_host("unknown.example.com") == "unknown.example.com"


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict:
        return self._payload


def _patch_models(monkeypatch, status_code: int, payload: dict) -> None:
    async def fake_get(_client, _url, **_kwargs):
        return _FakeResponse(status_code, payload)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)


def test_auto_connect_detects_builtin_and_saves(client, auth, monkeypatch):
    _patch_models(
        monkeypatch,
        200,
        {"data": [{"id": "whisper-large-v3"}, {"id": "openai/gpt-oss-120b"}]},
    )
    response = client.post(
        "/api/providers/auto-connect",
        json={
            "base_url": "https://api.groq.com/openai/v1/chat/completions",
            "api_key": "gsk_test_1234567890",
            "save": True,
        },
        headers=auth,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "builtin"
    assert body["provider"] == "groq"
    assert body["saved"] is True
    assert body["key_valid"] is True
    assert body["model"] == "openai/gpt-oss-120b"

    credentials = client.get("/api/credentials", headers=auth).json()
    assert any(item["provider"] == "groq" for item in credentials)
    assert "gsk_test_1234567890" not in response.text

    listed = client.get("/api/providers", headers=auth).json()
    groq = next(item for item in listed if item["name"] == "groq")
    assert groq["configured"] is True
    model_ids = [model["model_id"] for model in groq["models"]]
    assert "openai/gpt-oss-120b" in model_ids
    assert "whisper-large-v3" in model_ids

    switched = client.patch(
        "/api/credentials/groq/model",
        json={"model": "whisper-large-v3"},
        headers=auth,
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["model"] == "whisper-large-v3"

    rejected = client.patch(
        "/api/credentials/groq/model",
        json={"model": "not-in-list"},
        headers=auth,
    )
    assert rejected.status_code == 422


def test_auto_connect_creates_custom_provider(client, auth, monkeypatch):
    _patch_models(
        monkeypatch,
        200,
        {"data": [{"id": "text-embedding-3"}, {"id": "deepseek-chat"}]},
    )
    response = client.post(
        "/api/providers/auto-connect",
        json={
            "base_url": "https://api.deepseek.com/v1/",
            "api_key": "sk-test-1234567890",
            "save": True,
        },
        headers=auth,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "custom"
    assert body["saved"] is True
    assert body["display_name"] == "DeepSeek"
    assert body["model"] == "deepseek-chat"

    providers = client.get("/api/providers", headers=auth).json()
    custom = next(
        (item for item in providers if item["category"] == "custom" and item["base_url"] == "https://api.deepseek.com/v1"),
        None,
    )
    assert custom is not None
    model_ids = [model["model_id"] for model in custom["models"]]
    assert "deepseek-chat" in model_ids
    assert "text-embedding-3" in model_ids

    listed = client.get("/api/providers/custom", headers=auth)
    assert listed.status_code == 200, listed.text
    assert any(item["category"] == "custom" and item["base_url"] == "https://api.deepseek.com/v1" for item in listed.json())


def test_auto_connect_rejects_bad_key_without_saving(client, auth, monkeypatch):
    _patch_models(monkeypatch, 401, {"error": "invalid"})
    response = client.post(
        "/api/providers/auto-connect",
        json={
            "base_url": "https://badhost.example.com/v1",
            "api_key": "sk-bad-0000000000",
            "save": True,
        },
        headers=auth,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["key_valid"] is False
    assert body["saved"] is False

    providers = client.get("/api/providers", headers=auth).json()
    assert not any(item["category"] == "custom" and item["base_url"] == "https://badhost.example.com/v1" for item in providers)


def test_custom_refresh_reloads_models(client, auth, monkeypatch):
    _patch_models(monkeypatch, 200, {"data": [{"id": "deepseek-chat"}]})
    created = client.post(
        "/api/providers/auto-connect",
        json={"base_url": "https://api.deepseek.com/v1", "api_key": "sk-test-1234567890", "save": True},
        headers=auth,
    ).json()
    provider_id = next(
        item["id"]
        for item in client.get("/api/providers", headers=auth).json()
        if item["base_url"] == "https://api.deepseek.com/v1"
    )

    _patch_models(monkeypatch, 200, {"data": [{"id": "deepseek-chat"}, {"id": "deepseek-reasoner"}]})
    refreshed = client.post(f"/api/providers/custom/{provider_id}/refresh", headers=auth)
    assert refreshed.status_code == 200, refreshed.text
    model_ids = [model["model_id"] for model in refreshed.json()["models"]]
    assert "deepseek-reasoner" in model_ids
    assert created["saved"] is True


def test_auto_connect_cloudflare_requires_account_id(client, auth):
    response = client.post(
        "/api/providers/auto-connect",
        json={
            "base_url": "https://api.cloudflare.com/client/v4",
            "api_key": "cf-token-1234567890",
            "save": True,
        },
        headers=auth,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "builtin"
    assert body["provider"] == "cloudflare"
    assert body["saved"] is False
    assert "account_id" in body["requires"]
