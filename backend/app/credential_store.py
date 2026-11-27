"""Encrypted per-user provider credential storage.

Credentials are encrypted at rest with a server-side key derived from
``SECRET_KEY`` (or an explicit ``CREDENTIAL_ENCRYPTION_KEY``). Plaintext keys are
never returned by the API, written to logs, or embedded in the frontend bundle.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from .config import settings

# Provider keys that may be stored per user. Cloudflare needs two values, so the
# account id is stored under a derived key.
PROVIDER_KEYS: dict[str, tuple[str, ...]] = {
    "groq": ("api_key",),
    "gemini": ("api_key",),
    "openrouter": ("api_key",),
    "cloudflare": ("api_key", "account_id"),
}

# Alias map for provider names accepted by the API.
_PROVIDER_ALIASES: dict[str, str] = {
    "cloudflare_image": "cloudflare",
    "cloudflare": "cloudflare",
    "groq": "groq",
    "gemini": "gemini",
    "google": "gemini",
    "openrouter": "openrouter",
}

PROVIDER_LABELS: dict[str, str] = {
    "groq": "Groq",
    "gemini": "Google Gemini",
    "openrouter": "OpenRouter",
    "cloudflare": "Cloudflare Workers AI",
}


def _fernet() -> Fernet:
    raw = settings.credential_encryption_key or settings.secret_key
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise ValueError("Kalitni tiklab bo'lmadi") from exc


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 4:
        return "*" * len(value)
    return f"{'*' * max(4, len(value) - 4)}{value[-4:]}"


def normalize_provider(value: str) -> str:
    provider = (value or "").strip().lower()
    return _PROVIDER_ALIASES.get(provider, provider)


def is_known_provider(provider: str) -> bool:
    return provider in PROVIDER_KEYS