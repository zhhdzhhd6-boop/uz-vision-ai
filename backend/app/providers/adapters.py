"""Real cloud provider adapters.

Only documented free-tier endpoints are registered. Every adapter requires a
server-side credential; keys are never logged or returned to clients.
"""

from __future__ import annotations

import base64

import httpx

from ..config import settings
from .base import ImageResult, ProviderError, extract_json

TEXT_SYSTEM = (
    "You are a film production planning agent inside UZ Vision AI. "
    "Return ONLY valid JSON that matches the requested schema. "
    "Never include markdown fences. Write narrative content in the requested language code."
)


class HttpAdapter:
    name = "base"
    display_name = "Base"
    category = "text"
    docs_url = ""
    base_url = ""
    model = ""
    modality = "text"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    async def generate_json(self, prompt: str, system: str = TEXT_SYSTEM) -> tuple[str, dict]:
        raise NotImplementedError

    async def generate_image(self, prompt: str, steps: int = 4) -> ImageResult:
        raise NotImplementedError

    async def test_connection(self) -> dict:
        """Cheap credential probe used by the key manager."""
        text, usage = await self.generate_json("Reply with JSON {\"ok\": true}.", system="You are a connectivity probe. Return only JSON.")
        return {"ok": True, "sample": text[:120], "usage": usage}

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=settings.provider_timeout_seconds)


class GroqAdapter(HttpAdapter):
    name = "groq"
    display_name = "Groq"
    category = "text"
    docs_url = "https://console.groq.com/docs/rate-limits"
    base_url = "https://api.groq.com/openai/v1"
    model = "openai/gpt-oss-120b"
    modality = "text"

    async def generate_json(self, prompt: str, system: str = TEXT_SYSTEM) -> tuple[str, dict]:
        if not self.api_key:
            raise ProviderError("GROQ_API_KEY sozlanmagan", error_class="auth_error")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
            "response_format": {"type": "json_object"},
        }
        async with self._client() as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
        if resp.status_code >= 400:
            raise ProviderError(resp.text[:400], status_code=resp.status_code)
        data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Groq javobi kutilgan shaklda emas", error_class="invalid_response") from exc
        return text, data.get("usage", {})


class GeminiAdapter(HttpAdapter):
    name = "gemini"
    display_name = "Google Gemini API"
    category = "text"
    docs_url = "https://ai.google.dev/gemini-api/docs/pricing"
    base_url = "https://generativelanguage.googleapis.com/v1beta"
    model = "gemini-3.8-flash"
    modality = "text"

    async def generate_json(self, prompt: str, system: str = TEXT_SYSTEM) -> tuple[str, dict]:
        if not self.api_key:
            raise ProviderError("GEMINI_API_KEY sozlanmagan", error_class="auth_error")
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"},
        }
        async with self._client() as client:
            resp = await client.post(
                f"{self.base_url}/models/{self.model}:generateContent",
                params={"key": self.api_key},
                json=payload,
            )
        if resp.status_code >= 400:
            raise ProviderError(resp.text[:400], status_code=resp.status_code)
        data = resp.json()
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Gemini javobi kutilgan shaklda emas", error_class="invalid_response") from exc
        return text, data.get("usageMetadata", {})


class OpenRouterAdapter(HttpAdapter):
    name = "openrouter"
    display_name = "OpenRouter (free models)"
    category = "text"
    docs_url = "https://openrouter.ai/docs/api-reference/overview"
    base_url = "https://openrouter.ai/api/v1"
    model = "meta-llama/llama-3.3-70b-instruct:free"
    modality = "text"

    async def generate_json(self, prompt: str, system: str = TEXT_SYSTEM) -> tuple[str, dict]:
        if not self.api_key:
            raise ProviderError("OPENROUTER_API_KEY sozlanmagan", error_class="auth_error")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://uzvision.local",
            "X-Title": "UZ Vision AI",
        }
        async with self._client() as client:
            resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
        if resp.status_code >= 400:
            raise ProviderError(resp.text[:400], status_code=resp.status_code)
        data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("OpenRouter javobi kutilgan shaklda emas", error_class="invalid_response") from exc
        return text, data.get("usage", {})


class CloudflareAdapter(HttpAdapter):
    name = "cloudflare"
    display_name = "Cloudflare Workers AI"
    category = "text"
    docs_url = "https://developers.cloudflare.com/workers-ai/platform/pricing/"
    base_url = "https://api.cloudflare.com/client/v4"
    model = "@cf/meta/llama-3.1-8b-instruct-fp8-fast"
    modality = "text"

    def __init__(self, api_key: str | None = None, account_id: str | None = None) -> None:
        super().__init__(api_key)
        self.account_id = account_id

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.account_id)

    async def _run(self, model: str, body: dict) -> dict:
        if not self.configured:
            raise ProviderError(
                "CLOUDFLARE_API_TOKEN yoki CLOUDFLARE_ACCOUNT_ID sozlanmagan",
                error_class="auth_error",
            )
        async with self._client() as client:
            resp = await client.post(
                f"{self.base_url}/accounts/{self.account_id}/ai/run/{model}",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=body,
            )
        if resp.status_code >= 400:
            raise ProviderError(resp.text[:400], status_code=resp.status_code)
        data = resp.json()
        if not data.get("success", True):
            raise ProviderError(str(data.get("errors"))[:400])
        return data.get("result", {})

    async def generate_json(self, prompt: str, system: str = TEXT_SYSTEM) -> tuple[str, dict]:
        result = await self._run(
            self.model,
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ]
            },
        )
        text = result.get("response", "")
        if not text:
            raise ProviderError("Cloudflare bo'sh javob qaytardi", error_class="invalid_response")
        return text, {}


class CloudflareImageAdapter(CloudflareAdapter):
    name = "cloudflare_image"
    display_name = "Cloudflare FLUX.1 schnell"
    category = "image"
    model = "@cf/black-forest-labs/flux-1-schnell"
    modality = "image"

    async def generate_image(self, prompt: str, steps: int = 4) -> ImageResult:
        result = await self._run(self.model, {"prompt": prompt, "steps": steps})
        raw = result.get("image")
        if not raw:
            raise ProviderError("Cloudflare rasm qaytarmadi", error_class="invalid_response")
        try:
            if isinstance(raw, str) and raw.startswith("data:"):
                raw = raw.split(",", 1)[1]
            data = base64.b64decode(raw)
        except (ValueError, TypeError) as exc:
            raise ProviderError("Rasmni dekodlab bo'lmadi", error_class="invalid_response") from exc
        return ImageResult(data=data, mime="image/jpeg", provider=self.name, model=self.model)

    async def test_connection(self) -> dict:
        result = await self._run(self.model, {"prompt": "A small red cube on a table", "steps": 1})
        if not result.get("image"):
            raise ProviderError("Cloudflare rasm qaytarmadi", error_class="invalid_response")
        return {"ok": True, "sample": "image returned"}


def build_adapters() -> list[HttpAdapter]:
    """Backward-compatible helper using only server environment credentials."""
    return [
        GeminiAdapter(settings.gemini_api_key),
        GroqAdapter(settings.groq_api_key),
        OpenRouterAdapter(settings.openrouter_api_key),
        CloudflareAdapter(settings.cloudflare_api_token, settings.cloudflare_account_id),
    ]


def build_image_adapters() -> list[HttpAdapter]:
    return [CloudflareImageAdapter(settings.cloudflare_api_token, settings.cloudflare_account_id)]


class OpenAICompatibleAdapter(HttpAdapter):
    """Adapter for any user-defined OpenAI-compatible /chat/completions endpoint."""

    category = "text"
    modality = "text"

    def __init__(
        self,
        name: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
        display_name: str | None = None,
    ) -> None:
        super().__init__(api_key)
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.display_name = display_name or name

    async def generate_json(self, prompt: str, system: str = TEXT_SYSTEM) -> tuple[str, dict]:
        if not self.api_key:
            raise ProviderError(f"{self.name} API kaliti sozlanmagan", error_class="auth_error")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with self._client() as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", headers=headers, json=payload
            )
        if resp.status_code >= 400:
            raise ProviderError(resp.text[:400], status_code=resp.status_code)
        try:
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError(
                f"{self.name} javobi kutilgan shaklda emas", error_class="invalid_response"
            ) from exc
        return text, data.get("usage", {})


def parse_result_json(text: str) -> dict | list:
    return extract_json(text)
