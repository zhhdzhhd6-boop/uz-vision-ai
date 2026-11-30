"""Application configuration.

Every value can be overridden through environment variables or the root .env
file. Financial safety flags are intentionally environment/server driven so a
browser client can never enable paid usage.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "UZ Vision AI"
    environment: str = "development"
    api_prefix: str = "/api"

    database_url: str = f"sqlite:///{BACKEND_DIR / 'data' / 'uzvision.db'}"
    secret_key: str = "dev-only-secret-change-before-deploy"
    token_ttl_minutes: int = 60 * 24 * 7
    dev_auth_enabled: bool = True

    # Financial safety policy. These are enforced server-side.
    free_only_mode: bool = True
    paid_api_requires_approval: bool = True
    auto_paid_fallback: bool = False
    no_unauthorized_billing: bool = True
    default_budget_usd: float = 0.0
    # Offline template content is labelled as such everywhere. It is never
    # presented as a real AI generation.
    allow_offline_template: bool = True

    media_dir: str = str(BACKEND_DIR / "data" / "media")
    max_upload_bytes: int = 20 * 1024 * 1024
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000"

    # Optional provider credentials. Never exposed through the API.
    groq_api_key: str | None = None
    gemini_api_key: str | None = None
    openrouter_api_key: str | None = None
    cloudflare_api_token: str | None = None
    cloudflare_account_id: str | None = None

    # Per-user provider credentials stored encrypted in the database. The key is
    # derived from SECRET_KEY unless an explicit value is provided.
    user_credentials_enabled: bool = True
    credential_encryption_key: str | None = None

    # Optional S3 compatible object storage (not required for local run).
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_region: str = "auto"

    provider_timeout_seconds: float = 60.0
    job_max_attempts: int = 2
    # Upper bound on storyboard images per project (free-tier safety). One image
    # per shot is generated otherwise.
    max_images_per_project: int = 24

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def policy_snapshot(self) -> dict[str, object]:
        return {
            "FREE_ONLY_MODE": self.free_only_mode,
            "PAID_API_REQUIRES_APPROVAL": self.paid_api_requires_approval,
            "AUTO_PAID_FALLBACK": self.auto_paid_fallback,
            "NO_UNAUTHORIZED_BILLING": self.no_unauthorized_billing,
            "DEFAULT_BUDGET_USD": self.default_budget_usd,
            "ALLOW_OFFLINE_TEMPLATE": self.allow_offline_template,
            "ENVIRONMENT": self.environment,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
