"""Financial safety policy.

This module is the single gate every provider call must pass through. The
default permitted spend is zero and nothing in the request payload can raise
that limit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .config import settings

CostClass = Literal["free", "paid", "unknown", "unverified"]

DENIAL_FREE_ONLY = "FREE_ONLY_MODE"
DENIAL_UNVERIFIED = "UNVERIFIED_PRICING"
DENIAL_APPROVAL = "APPROVAL_REQUIRED"
DENIAL_BUDGET = "BUDGET_EXCEEDED"
DENIAL_PROVIDER_DISABLED = "PROVIDER_DISABLED"
DENIAL_AUTO_FALLBACK = "AUTO_PAID_FALLBACK_BLOCKED"


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    code: str = "ALLOWED"
    message: str = "Ruxsat berildi"
    checks: list[str] = field(default_factory=list)

    @property
    def denied(self) -> bool:
        return not self.allowed


def check_provider_call(
    *,
    provider_enabled: bool,
    free_tier_status: str,
    cost_class: CostClass | str,
    estimated_cost_usd: float = 0.0,
    approved_amount_usd: float = 0.0,
    budget_usd: float | None = None,
) -> PolicyDecision:
    """Evaluate a single provider invocation against the safety policy."""
    checks: list[str] = []
    budget = settings.default_budget_usd if budget_usd is None else budget_usd

    checks.append("FINANCIAL_POLICY")
    if settings.free_only_mode and not settings.paid_api_requires_approval:
        return PolicyDecision(False, DENIAL_FREE_ONLY, "FREE_ONLY_MODE bilan ziddiyatli konfiguratsiya", checks)
    if not settings.no_unauthorized_billing:
        return PolicyDecision(False, DENIAL_FREE_ONLY, "NO_UNAUTHORIZED_BILLING o'chirilgan", checks)
    if settings.auto_paid_fallback:
        return PolicyDecision(False, DENIAL_AUTO_FALLBACK, "Avtomatik pullik fallback taqiqlangan", checks)

    checks.append("PROVIDER_ENABLED")
    if not provider_enabled:
        return PolicyDecision(False, DENIAL_PROVIDER_DISABLED, "Provayder o'chirilgan", checks)

    checks.append("FREE_TIER_VERIFICATION")
    if cost_class in ("unknown", "unverified") or free_tier_status == "unverified":
        return PolicyDecision(
            False,
            DENIAL_UNVERIFIED,
            "Narx yoki bepul tarif tasdiqlanmagan — FREE_ONLY_MODE da bloklandi",
            checks,
        )

    checks.append("BUDGET")
    if estimated_cost_usd > budget and cost_class == "free":
        return PolicyDecision(False, DENIAL_BUDGET, "Byudjetdan oshadi", checks)

    if cost_class == "paid":
        checks.append("PAID_APPROVAL")
        if not settings.paid_api_requires_approval:
            return PolicyDecision(False, DENIAL_FREE_ONLY, "Pullik API taqiqlangan", checks)
        if approved_amount_usd <= 0 or estimated_cost_usd > approved_amount_usd:
            return PolicyDecision(
                False,
                DENIAL_APPROVAL,
                "Pullik API uchun aniq hajmli tasdiq talab qilinadi",
                checks,
            )
        checks.append("PAID_NOT_IMPLEMENTED")
        return PolicyDecision(
            False,
            DENIAL_APPROVAL,
            "Pullik bajarish adapteri bu versiyada ulanmagan; faqat bepul provayderlar ishlaydi",
            checks,
        )

    checks.append("ALLOWED")
    return PolicyDecision(True, "ALLOWED", "Bepul provayder ruxsat etildi", checks)


ERROR_CLASSES = {
    "quota_exhausted": ("quota", "limit", "exhaust", "exceeded", "insufficient", "billing"),
    "rate_limited": ("rate limit", "too many requests", "429", "throttl"),
    "auth_error": ("unauthorized", "invalid api key", "401", "403", "permission"),
    "timeout": ("timeout", "timed out", "deadline"),
    "network_error": ("connection", "dns", "network", "unreachable"),
    "invalid_response": ("json", "parse", "invalid response", "empty response"),
}


def classify_provider_error(message: str, status_code: int | None = None) -> str:
    text = (message or "").lower()
    if status_code == 429:
        return "rate_limited"
    if status_code in (401, 403):
        return "auth_error"
    if status_code in (402,):
        return "quota_exhausted"
    for error_class, needles in ERROR_CLASSES.items():
        if any(needle in text for needle in needles):
            return error_class
    return "provider_error"


def can_retry(error_class: str, attempt: int, max_attempts: int) -> bool:
    if attempt >= max_attempts:
        return False
    return error_class in {"timeout", "network_error", "provider_error", "rate_limited"}
