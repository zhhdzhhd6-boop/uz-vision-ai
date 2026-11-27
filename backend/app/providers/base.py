"""Provider contracts shared by every adapter."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field


class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_class: str = "provider_error",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_class = error_class


class NoEligibleProvider(RuntimeError):
    """Raised when no verified, configured, free provider can handle a task."""

    def __init__(self, capability: str, reason: str) -> None:
        super().__init__(reason)
        self.capability = capability
        self.reason = reason


@dataclass
class GenerationResult:
    text: str
    provider: str
    model: str
    mode: str = "real_free_api"
    usage: dict = field(default_factory=dict)

    def as_json(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "mode": self.mode,
            "usage": self.usage,
        }


@dataclass
class ImageResult:
    data: bytes
    mime: str
    provider: str
    model: str
    mode: str = "real_free_api"


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def extract_json(text: str) -> dict | list:
    cleaned = _FENCE_RE.sub("", (text or "").strip()).strip()
    if not cleaned:
        raise ProviderError("Provayder bo'sh javob qaytardi", error_class="invalid_response")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = min((cleaned.find("{"), cleaned.find("[")) , key=lambda i: i if i >= 0 else 10**9)
        if start < 0 or start == 10**9:
            raise ProviderError(
                "Provayder JSON qaytarmadi", error_class="invalid_response"
            )
        closing = "}" if cleaned[start] == "{" else "]"
        end = cleaned.rfind(closing)
        if end <= start:
            raise ProviderError("JSON tugallanmagan", error_class="invalid_response")
        try:
            return json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ProviderError(
                f"JSON tahlil qilinmadi: {exc.msg}", error_class="invalid_response"
            ) from exc
