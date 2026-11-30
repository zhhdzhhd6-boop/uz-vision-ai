"""Provider registry, free API routing and quota bookkeeping."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..credential_store import decrypt_secret, normalize_provider
from ..models import (
    Agent,
    ApiCredential,
    Model,
    Provider,
    ProviderHealth,
    QuotaRecord,
    UserProvider,
)
from ..policy import classify_provider_error, check_provider_call
from .adapters import (
    CloudflareAdapter,
    CloudflareImageAdapter,
    GeminiAdapter,
    GroqAdapter,
    HttpAdapter,
    OpenAICompatibleAdapter,
    OpenRouterAdapter,
    build_adapters,
    build_image_adapters,
)
from .base import GenerationResult, ImageResult, NoEligibleProvider, ProviderError

logger = logging.getLogger("uzvision.providers")

VERIFIED_AT = datetime(2026, 11, 27, tzinfo=timezone.utc)

# Environment credential names mapped to the key_name used in api_credentials.
_ENV_KEYS: dict[str, dict[str, str]] = {
    "groq": {"api_key": "groq_api_key"},
    "gemini": {"api_key": "gemini_api_key"},
    "openrouter": {"api_key": "openrouter_api_key"},
    "cloudflare": {"api_key": "cloudflare_api_token", "account_id": "cloudflare_account_id"},
}


def seed_registry(db: Session) -> None:
    """Idempotently seed provider/model metadata and agent definitions."""
    providers = [
        {
            "name": "gemini",
            "display_name": "Google Gemini API",
            "category": "text",
            "docs_url": "https://ai.google.dev/gemini-api/docs/pricing",
            "base_url": "https://generativelanguage.googleapis.com/v1beta",
            "free_tier_status": "verified_free",
            "pricing_note": "Free tier mavjud (cheklangan RPM/RPD). Pullik tier avtomatik ishlatilmaydi.",
            "commercial_use": "Free tier shartlariga bog'liq",
            "region_note": "Ba'zi davlatlarda cheklangan bo'lishi mumkin",
            "models": [
                ("gemini-3.8-flash", "text", "free", "Free tier mavjud; narxlar rasmiy hujjatda."),
            ],
        },
        {
            "name": "groq",
            "display_name": "Groq",
            "category": "text",
            "docs_url": "https://console.groq.com/docs/rate-limits",
            "base_url": "https://api.groq.com/openai/v1",
            "free_tier_status": "verified_free",
            "pricing_note": "Free plan: RPM/RPD/TPM limitlari. Limit tugasa 429 qaytadi.",
            "commercial_use": "Free plan shartlariga bog'liq",
            "region_note": "Ro'yxatdan o'tish talab qilinadi",
            "models": [
                ("openai/gpt-oss-120b", "text", "free", "Free plan limitlari rasmiy hujjatda."),
            ],
        },
        {
            "name": "openrouter",
            "display_name": "OpenRouter (free models)",
            "category": "text",
            "docs_url": "https://openrouter.ai/docs/api-reference/overview",
            "base_url": "https://openrouter.ai/api/v1",
            "free_tier_status": "verified_free",
            "pricing_note": "Faqat ':free' model identifikatorlari ishlatiladi.",
            "commercial_use": "Model litsenziyasiga bog'liq",
            "region_note": "Hisob talab qilinadi",
            "models": [
                (
                    "meta-llama/llama-3.3-70b-instruct:free",
                    "text",
                    "free",
                    "Bepul model; limitlar OpenRouter tomonidan boshqariladi.",
                ),
            ],
        },
        {
            "name": "cloudflare",
            "display_name": "Cloudflare Workers AI",
            "category": "text",
            "docs_url": "https://developers.cloudflare.com/workers-ai/platform/pricing/",
            "base_url": "https://api.cloudflare.com/client/v4",
            "free_tier_status": "verified_free",
            "pricing_note": "Kuniga 10 000 Neuron bepul; undan keyin to'lov talab qiladi.",
            "commercial_use": "Workers shartlariga bog'liq",
            "region_note": "Account ID talab qilinadi",
            "models": [
                (
                    "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
                    "text",
                    "free",
                    "Bepul kunlik Neuron limiti ichida.",
                ),
            ],
        },
        {
            "name": "cloudflare_image",
            "display_name": "Cloudflare FLUX.1 schnell",
            "category": "image",
            "docs_url": "https://developers.cloudflare.com/workers-ai/platform/pricing/",
            "base_url": "https://api.cloudflare.com/client/v4",
            "free_tier_status": "verified_free",
            "pricing_note": "Rasm generatsiyasi kunlik bepul Neuron limitidan sarflanadi.",
            "commercial_use": "Workers shartlariga bog'liq",
            "region_note": "Account ID talab qilinadi",
            "models": [
                (
                    "@cf/black-forest-labs/flux-1-schnell",
                    "image",
                    "free",
                    "Kunlik bepul Neuron limiti ichida.",
                ),
            ],
        },
    ]

    for item in providers:
        provider = db.scalar(select(Provider).where(Provider.name == item["name"]))
        if not provider:
            provider = Provider(name=item["name"])
            db.add(provider)
        provider.display_name = item["display_name"]
        provider.category = item["category"]
        provider.docs_url = item["docs_url"]
        provider.base_url = item["base_url"]
        provider.free_tier_status = item["free_tier_status"]
        provider.pricing_note = item["pricing_note"]
        provider.commercial_use = item["commercial_use"]
        provider.region_note = item["region_note"]
        provider.last_verified_at = VERIFIED_AT
        provider.enabled = True
        db.flush()

        for model_id, modality, cost_class, notes in item["models"]:
            model = db.scalar(
                select(Model).where(Model.provider_id == provider.id, Model.model_id == model_id)
            )
            if not model:
                model = Model(provider_id=provider.id, model_id=model_id, modality=modality)
                db.add(model)
            model.cost_class = cost_class
            model.notes = notes
            model.enabled = True

    agents = [
        ("supreme_director", "UZ VISION SUPREME DIRECTOR", "Barcha ishlab chiqarish vazifalarini rejalashtiradi va muvofiqlashtiradi."),
        ("script_writer", "Script Writer Agent", "G'oyadan ssenariy va sahnalar yaratadi."),
        ("storyboard", "Storyboard Agent", "Ssenariyni kadrlar rejasiga aylantiradi."),
        ("film_director", "Film Director Agent", "Vizual uslub, ritm va atmosferani belgilaydi."),
        ("camera", "Camera Agent", "Kamera harakati, plan va kompozitsiyani rejalashtiradi."),
        ("character", "Character Agent", "Personajlar va ularning davomiyligini boshqaradi."),
        ("image_generation", "Image Generation Agent", "Bepul rasm provayderlari orqali vizual generatsiya qiladi."),
        ("video_generation", "Video Generation Agent", "Bepul video provayderlarini boshqaradi (ulanmagan bo'lsa ochiq xabar beradi)."),
        ("audio", "Audio Agent", "Ovoz va narratsiya provayderlarini boshqaradi."),
        ("editor", "Editor Agent", "Tayyor materiallardan timeline va eksport tayyorlaydi."),
        ("quality_control", "Quality Control Agent", "Natijalarni tekshiradi va qayta generatsiyani so'raydi."),
        ("research", "Research and Model Discovery Agent", "Rasmiy hujjatlar asosida bepul provayderlarni tekshiradi."),
    ]
    for key, name, description in agents:
        agent = db.scalar(select(Agent).where(Agent.key == key))
        if not agent:
            db.add(Agent(key=key, name=name, description=description, enabled=True))
    db.commit()


def _env_credentials() -> dict[str, dict[str, str]]:
    values: dict[str, dict[str, str]] = {}
    for provider, mapping in _ENV_KEYS.items():
        for key_name, env_name in mapping.items():
            value = getattr(settings, env_name, None)
            if value:
                values.setdefault(provider, {})[key_name] = value
    return values


def load_user_credentials(db: Session, user_id: str | None) -> dict[str, dict[str, str]]:
    """Return decrypted per-user credentials grouped by provider and key name."""
    if not user_id:
        return {}
    rows = db.scalars(select(ApiCredential).where(ApiCredential.user_id == user_id))
    values: dict[str, dict[str, str]] = {}
    for row in rows:
        try:
            value = decrypt_secret(row.encrypted_value)
        except ValueError:
            logger.warning("credential %s could not be decrypted", row.id)
            continue
        provider = normalize_provider(row.provider)
        values.setdefault(provider, {})[row.key_name or "api_key"] = value
    return values


def load_user_model_options(db: Session | None, user_id: str | None) -> dict[str, list[str]]:
    """Return every detected model per provider so failed models can be retried."""
    if not db or not user_id:
        return {}
    options: dict[str, list[str]] = {}
    rows = db.scalars(
        select(ApiCredential).where(
            ApiCredential.user_id == user_id, ApiCredential.key_name == "api_key"
        )
    )
    for row in rows:
        if not row.models_json:
            continue
        try:
            parsed = json.loads(row.models_json)
        except (TypeError, ValueError):
            continue
        if not isinstance(parsed, list):
            continue
        models = [item for item in parsed if isinstance(item, str) and item]
        if models:
            options[row.provider] = models
    return options


def load_user_selected_models(db: Session | None, user_id: str | None) -> dict[str, str]:
    """Return the first (auto-detected) model per built-in provider credential."""
    if not db or not user_id:
        return {}
    selected: dict[str, str] = {}
    rows = db.scalars(
        select(ApiCredential).where(
            ApiCredential.user_id == user_id, ApiCredential.key_name == "api_key"
        )
    )
    for row in rows:
        if not row.models_json:
            continue
        try:
            parsed = json.loads(row.models_json)
        except (TypeError, ValueError):
            continue
        if isinstance(parsed, list):
            picked = next((item for item in parsed if isinstance(item, str) and item), None)
            if picked:
                selected[row.provider] = picked
    return selected


def load_user_providers(db: Session | None, user_id: str | None) -> list[dict]:
    """Return enabled custom providers for a user with decrypted keys."""
    if not db or not user_id:
        return []
    rows = db.scalars(
        select(UserProvider)
        .where(UserProvider.user_id == user_id, UserProvider.enabled.is_(True))
        .order_by(UserProvider.created_at)
    )
    result: list[dict] = []
    for row in rows:
        api_key = ""
        if row.encrypted_key:
            try:
                api_key = decrypt_secret(row.encrypted_key)
            except ValueError:
                logger.warning("custom provider %s key could not be decrypted", row.id)
        result.append(
            {
                "id": row.id,
                "display_name": row.display_name or row.name,
                "base_url": row.base_url,
                "model": row.model,
                "api_key": api_key,
            }
        )
    return result


def _merge_credentials(
    base: dict[str, dict[str, str]], override: dict[str, dict[str, str]]
) -> dict[str, dict[str, str]]:
    merged = {provider: dict(values) for provider, values in base.items()}
    for provider, values in override.items():
        merged.setdefault(provider, {}).update(values)
    return merged


def _adapter_kwargs(provider: str, credentials: dict[str, dict[str, str]]) -> dict[str, str]:
    values = credentials.get(provider, {})
    if provider == "cloudflare":
        return {
            "api_key": values.get("api_key"),
            "account_id": values.get("account_id"),
        }
    return {"api_key": values.get("api_key")}


class ProviderRouter:
    """Routes a capability request across configured free providers."""

    def __init__(self, db: Session | None = None, user_id: str | None = None) -> None:
        self.db = db
        self.user_id = user_id
        credentials = _merge_credentials(_env_credentials(), load_user_credentials(db, user_id))
        self.credentials = credentials
        self.text_adapters: list[HttpAdapter] = [
            GeminiAdapter(_adapter_kwargs("gemini", credentials).get("api_key")),
            GroqAdapter(_adapter_kwargs("groq", credentials).get("api_key")),
            OpenRouterAdapter(_adapter_kwargs("openrouter", credentials).get("api_key")),
            CloudflareAdapter(
                _adapter_kwargs("cloudflare", credentials).get("api_key"),
                _adapter_kwargs("cloudflare", credentials).get("account_id"),
            ),
        ]
        self.image_adapters: list[HttpAdapter] = [
            CloudflareImageAdapter(
                _adapter_kwargs("cloudflare", credentials).get("api_key"),
                _adapter_kwargs("cloudflare", credentials).get("account_id"),
            )
        ]
        selected_models = load_user_selected_models(db, user_id)
        self.model_options = load_user_model_options(db, user_id)
        for adapter in self.text_adapters:
            chosen = selected_models.get(adapter.name)
            if chosen:
                adapter.model = chosen
        for provider in load_user_providers(db, user_id):
            self.text_adapters.append(
                OpenAICompatibleAdapter(
                    name=provider["id"],
                    base_url=provider["base_url"],
                    model=provider["model"],
                    api_key=provider["api_key"],
                    display_name=provider["display_name"],
                )
            )

    @property
    def configured_text_providers(self) -> list[str]:
        return [a.name for a in self.text_adapters if a.configured]

    @property
    def configured_image_providers(self) -> list[str]:
        return [a.name for a in self.image_adapters if a.configured]

    @property
    def configured_names(self) -> list[str]:
        return sorted(set(self.configured_text_providers) | set(self.configured_image_providers))

    def _record(self, adapter: HttpAdapter, status: str, detail: str = "", project_id: str | None = None) -> None:
        if not self.db:
            return
        provider = self.db.scalar(select(Provider).where(Provider.name == adapter.name))
        if provider:
            self.db.add(ProviderHealth(provider_id=provider.id, status=status, detail=detail[:500]))
            day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            record = self.db.scalar(
                select(QuotaRecord).where(
                    QuotaRecord.provider_id == provider.id,
                    QuotaRecord.day == day,
                    QuotaRecord.project_id == project_id,
                )
            )
            if not record:
                record = QuotaRecord(provider_id=provider.id, day=day, project_id=project_id)
                self.db.add(record)
            record.requests = (record.requests or 0) + 1
            if status != "ok":
                record.failures = (record.failures or 0) + 1
                record.note = detail[:300]
        self.db.commit()

    async def generate_text(
        self,
        prompt: str,
        *,
        project_id: str | None = None,
        system: str | None = None,
    ) -> GenerationResult | None:
        errors: list[str] = []
        for adapter in self.text_adapters:
            if not adapter.configured:
                continue
            decision = check_provider_call(
                provider_enabled=True,
                free_tier_status="verified_free",
                cost_class="free",
                estimated_cost_usd=0.0,
            )
            if decision.denied:
                errors.append(f"{adapter.name}: {decision.code}")
                continue
            for model in self._model_candidates(adapter):
                original_model = adapter.model
                adapter.model = model
                try:
                    kwargs = {"system": system} if system else {}
                    text, usage = await adapter.generate_json(prompt, **kwargs)
                    self._record(adapter, "ok", project_id=project_id)
                    return GenerationResult(
                        text=text,
                        provider=adapter.name,
                        model=adapter.model,
                        mode="real_free_api",
                        usage=usage,
                    )
                except ProviderError as exc:
                    error_class = exc.error_class or classify_provider_error(
                        str(exc), exc.status_code
                    )
                    logger.warning(
                        "provider %s model %s failed: %s (%s)",
                        adapter.name,
                        model,
                        exc,
                        error_class,
                    )
                    errors.append(f"{adapter.name}/{model}: {error_class}")
                    self._record(adapter, "error", f"{error_class}: {exc}", project_id=project_id)
                except Exception as exc:  # network safety net
                    error_class = classify_provider_error(str(exc))
                    logger.warning("provider %s model %s exception: %s", adapter.name, model, exc)
                    errors.append(f"{adapter.name}/{model}: {error_class}")
                    self._record(adapter, "error", str(exc), project_id=project_id)
                finally:
                    adapter.model = original_model

        if not settings.allow_offline_template:
            raise NoEligibleProvider(
                "text",
                "Bepul matn provayderi mavjud emas"
                + (f" ({'; '.join(errors)})" if errors else " — API kalitlari sozlanmagan"),
            )
        return None

    def _model_candidates(self, adapter: HttpAdapter) -> list[str]:
        """Primary model first, then the provider's other detected models (bounded)."""
        candidates: list[str] = []
        if adapter.model:
            candidates.append(adapter.model)
        for model in self.model_options.get(adapter.name, []):
            if model and model not in candidates:
                candidates.append(model)
        return candidates[:4]

    async def generate_image(self, prompt: str, *, project_id: str | None = None) -> ImageResult | None:
        for adapter in self.image_adapters:
            if not adapter.configured:
                continue
            decision = check_provider_call(
                provider_enabled=True,
                free_tier_status="verified_free",
                cost_class="free",
            )
            if decision.denied:
                continue
            try:
                result = await adapter.generate_image(prompt)
                self._record(adapter, "ok", project_id=project_id)
                return result
            except ProviderError as exc:
                self._record(adapter, "error", str(exc), project_id=project_id)
                continue
        return None
