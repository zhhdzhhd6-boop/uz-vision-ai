"""Automatic provider discovery from a base URL and API key.

The user pastes an endpoint (base URL) and a key; we figure out which known
provider it belongs to (or whether it is a generic OpenAI-compatible endpoint),
probe ``/models`` to validate the key and pick a usable model, and return a
normalized description the API can persist.

No key material is logged or echoed: only a boolean validity flag and the model
catalogue are returned.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import urlparse

import httpx

from ..config import settings

_STRIP_SUFFIXES = (
    "/chat/completions",
    "/completions",
    "/responses",
    "/embeddings",
    "/models",
)

# Host -> built-in provider metadata. Cloudflare additionally exposes the
# account id inside the path, which we extract separately.
KNOWN_HOSTS: dict[str, dict] = {
    "api.groq.com": {
        "provider": "groq",
        "display_name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "auth": "bearer",
        "modality": "text",
        "docs_url": "https://console.groq.com/docs/rate-limits",
    },
    "generativelanguage.googleapis.com": {
        "provider": "gemini",
        "display_name": "Google Gemini API",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "auth": "gemini",
        "modality": "text",
        "docs_url": "https://ai.google.dev/gemini-api/docs/pricing",
    },
    "openrouter.ai": {
        "provider": "openrouter",
        "display_name": "OpenRouter (free models)",
        "base_url": "https://openrouter.ai/api/v1",
        "auth": "bearer",
        "modality": "text",
        "docs_url": "https://openrouter.ai/docs/api-reference/overview",
    },
    "api.cloudflare.com": {
        "provider": "cloudflare",
        "display_name": "Cloudflare Workers AI",
        "base_url": "https://api.cloudflare.com/client/v4",
        "auth": "cloudflare",
        "modality": "text",
        "docs_url": "https://developers.cloudflare.com/workers-ai/platform/pricing/",
    },
}

# Friendly display names for well-known generic OpenAI-compatible hosts.
FRIENDLY_HOSTS: dict[str, str] = {
    "api.deepseek.com": "DeepSeek",
    "api.together.xyz": "Together AI",
    "api.together.ai": "Together AI",
    "api.mistral.ai": "Mistral AI",
    "api.fireworks.ai": "Fireworks AI",
    "api.cerebras.ai": "Cerebras",
    "api.x.ai": "xAI",
    "api.perplexity.ai": "Perplexity",
    "api.novita.ai": "Novita AI",
    "api.hyperbolic.xyz": "Hyperbolic",
    "openrouter.ai": "OpenRouter",
}

_IMAGE_HINTS = (
    "flux",
    "stable-diffusion",
    "sdxl",
    "dall-e",
    "imagen",
    "diffusion",
    "text-to-image",
    "imagegen",
    "gpt-image",
    "seedream",
    "recraft",
    "ideogram",
)
_AUDIO_HINTS = ("whisper", "tts", "speech", "audio-", "-audio", "voice")
_NON_CHAT_HINTS = (
    "embed",
    "rerank",
    "moderation",
    "guard",
    "whisper",
    "tts",
    "speech",
    "dall-e",
    "stable-diffusion",
    "sdxl",
    "imagen",
)

_CF_ACCOUNT_RE = re.compile(r"/accounts/([0-9a-fA-F]{32})(?:/|$)")


def normalize_base_url(raw: str) -> str:
    url = (raw or "").strip().rstrip("/")
    changed = True
    while changed:
        changed = False
        for suffix in _STRIP_SUFFIXES:
            if url.endswith(suffix):
                url = url[: -len(suffix)].rstrip("/")
                changed = True
    return url


def host_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def extract_cloudflare_account(url: str) -> str:
    match = _CF_ACCOUNT_RE.search(url or "")
    return match.group(1) if match else ""


def classify_model(model_id: str, modality_hint: str = "text") -> str:
    low = (model_id or "").lower()
    if any(hint in low for hint in _IMAGE_HINTS):
        return "image"
    if any(hint in low for hint in _AUDIO_HINTS):
        return "audio"
    if modality_hint in {"image", "audio"}:
        return modality_hint
    return "text"


def pick_model(models: list[str], modality: str = "text", prefer_free: bool = False) -> str:
    candidates = [model for model in models if classify_model(model, modality) == modality]
    if prefer_free:
        free = [model for model in candidates if ":free" in model.lower() or model.lower().endswith("-free")]
        if free:
            candidates = free
    if modality == "text":
        chat = [model for model in candidates if not any(hint in model.lower() for hint in _NON_CHAT_HINTS)]
        if chat:
            candidates = chat
        for preferred in ("flash", "8b", "7b", "instruct", "chat"):
            for model in candidates:
                if preferred in model.lower():
                    return model
    if not candidates:
        return ""
    return sorted(candidates)[0]


def slug_for(url: str) -> str:
    host = host_of(url)
    label = re.sub(r"[^a-z0-9]+", "-", host).strip("-") or "openai"
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:6]
    return f"custom-{label}"[:70] + f"-{digest}"


def group_models(models: list[str], modality_hint: str = "text") -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {"text": [], "image": [], "audio": []}
    for model in models:
        grouped.setdefault(classify_model(model, modality_hint), []).append(model)
    return {key: value for key, value in grouped.items() if value}


def display_for_host(host: str) -> str:
    if host in FRIENDLY_HOSTS:
        return FRIENDLY_HOSTS[host]
    return host or "Custom endpoint"


async def _probe_openai_models(base_url: str, api_key: str) -> tuple[list[str], str]:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        async with httpx.AsyncClient(timeout=min(settings.provider_timeout_seconds, 20.0)) as client:
            response = await client.get(f"{base_url}/models", headers=headers)
    except httpx.HTTPError:
        return [], "network"
    if response.status_code in (401, 403):
        return [], "auth"
    if response.status_code >= 400:
        return [], "error"
    try:
        data = response.json()
    except ValueError:
        return [], "error"
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return [], "error"
    models = [str(item.get("id")) for item in items if isinstance(item, dict) and item.get("id")]
    return models, "ok"


async def _probe_gemini_models(base_url: str, api_key: str) -> tuple[list[str], str]:
    try:
        async with httpx.AsyncClient(timeout=min(settings.provider_timeout_seconds, 20.0)) as client:
            response = await client.get(f"{base_url}/models", params={"key": api_key})
    except httpx.HTTPError:
        return [], "network"
    if response.status_code in (401, 403, 400):
        return [], "auth"
    if response.status_code >= 400:
        return [], "error"
    try:
        data = response.json()
    except ValueError:
        return [], "error"
    items = data.get("models") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return [], "error"
    models: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).removeprefix("models/")
        if not name:
            continue
        methods = item.get("supportedGenerationMethods") or []
        if methods and "generateContent" not in methods:
            continue
        models.append(name)
    return models, "ok"


async def probe_openai_models(base_url: str, api_key: str) -> tuple[list[str], str]:
    """Public wrapper used to refresh an existing endpoint's model catalogue."""
    return await _probe_openai_models(normalize_base_url(base_url), api_key)


async def detect_provider(
    base_url: str,
    api_key: str,
    modality_hint: str = "text",
) -> dict:
    """Inspect an endpoint and return a normalized, persistable description."""
    normalized = normalize_base_url(base_url)
    host = host_of(normalized)
    known = KNOWN_HOSTS.get(host)

    result: dict = {
        "known": bool(known),
        "models_by_modality": {},
        "provider": "",
        "display_name": "",
        "base_url": normalized,
        "model": "",
        "modality": modality_hint or "text",
        "models": [],
        "key_valid": False,
        "saved": False,
        "kind": "none",
        "configured": False,
        "requires": [],
        "account_id": "",
        "detail": "",
    }

    if not normalized.startswith(("http://", "https://")):
        result["detail"] = "Base URL http(s) bilan boshlanishi kerak."
        return result
    if not host:
        result["detail"] = "Base URL dan host aniqlanmadi."
        return result
    if not api_key or len(api_key) < 8:
        result["detail"] = "API kalitni kiriting (kamida 8 belgi)."
        return result

    if known:
        provider = known["provider"]
        result.update(
            provider=provider,
            display_name=known["display_name"],
            base_url=known["base_url"],
            kind="builtin",
            modality=known["modality"],
        )
        if provider == "cloudflare":
            account_id = extract_cloudflare_account(base_url)
            result["account_id"] = account_id
            result["key_valid"] = True
            result["model"] = "@cf/meta/llama-3.1-8b-instruct-fp8-fast"
            result["models"] = [result["model"]]
            result["models_by_modality"] = {"text": [result["model"]]}
            if not account_id:
                result["requires"] = ["account_id"]
                result["detail"] = (
                    "Cloudflare aniqlandi. Account ID kerak — uni /accounts/<id>/ai/v1 "
                    "manzilidan yoki qo'lda kiritishingiz mumkin."
                )
            else:
                result["detail"] = "Cloudflare account ID manzildan aniqlandi."
            return result

        if known["auth"] == "gemini":
            models, status = await _probe_gemini_models(known["base_url"], api_key)
            prefer_free = False
        else:
            models, status = await _probe_openai_models(known["base_url"], api_key)
            prefer_free = provider == "openrouter"

        if status == "network":
            result["detail"] = "Tarmoq xatosi: endpoint javob bermadi."
            return result
        if status == "auth":
            result["detail"] = "Kalit rad etildi (401/403). Kalitni tekshiring."
            return result

        result["key_valid"] = status == "ok"
        result["models"] = models
        result["models_by_modality"] = group_models(models, "text")
        result["model"] = pick_model(models, "text", prefer_free=prefer_free) or ""
        if not result["model"]:
            for modality in ("image", "audio"):
                candidates = result["models_by_modality"].get(modality)
                if candidates:
                    result["model"] = candidates[0]
                    result["modality"] = modality
                    break
        result["detail"] = (
            f"{known['display_name']} aniqlandi."
            if result["model"]
            else f"{known['display_name']} aniqlandi, lekin model ro'yxati bo'sh."
        )
        return result

    # Unknown host: treat as a generic OpenAI-compatible endpoint.
    result.update(
        provider=slug_for(normalized),
        display_name=display_for_host(host),
        base_url=normalized,
        kind="custom",
    )
    models, status = await _probe_openai_models(normalized, api_key)
    if status == "network":
        result["detail"] = "Tarmoq xatosi: endpoint /models manziliga javob bermadi."
        return result
    if status == "auth":
        result["detail"] = "Kalit rad etildi (401/403). Endpoint va kalitni tekshiring."
        return result
    if status == "error":
        result["detail"] = (
            "Endpoint OpenAI-mos /models ro'yxatini qaytarmadi. Provayderni qo'lda kiritishingiz mumkin."
        )
        return result

    result["key_valid"] = True
    result["models"] = models
    grouped = group_models(models, result["modality"])
    result["models_by_modality"] = grouped
    model = pick_model(models, result["modality"])
    if not model:
        for modality in ("text", "image", "audio"):
            candidates = grouped.get(modality)
            if candidates:
                result["modality"] = modality
                model = candidates[0]
                break
    if not model:
        result["detail"] = "Kalit to'g'ri, lekin mos model topilmadi. Modelni qo'lda kiriting."
        return result
    result["model"] = model
    result["modality"] = classify_model(model, result["modality"])
    result["detail"] = f"{result['display_name']} aniqlandi va model tanlandi: {model}."
    return result
