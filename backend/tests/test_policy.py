from __future__ import annotations

from app.policy import (
    check_provider_call,
    classify_provider_error,
    can_retry,
)


def test_free_verified_provider_is_allowed():
    decision = check_provider_call(
        provider_enabled=True,
        free_tier_status="verified_free",
        cost_class="free",
    )
    assert decision.allowed
    assert decision.code == "ALLOWED"


def test_paid_provider_blocked_without_approval():
    decision = check_provider_call(
        provider_enabled=True,
        free_tier_status="verified_free",
        cost_class="paid",
        estimated_cost_usd=0.5,
        approved_amount_usd=0.0,
    )
    assert not decision.allowed
    assert decision.code == "APPROVAL_REQUIRED"


def test_paid_provider_still_blocked_even_with_approval():
    decision = check_provider_call(
        provider_enabled=True,
        free_tier_status="verified_free",
        cost_class="paid",
        estimated_cost_usd=0.5,
        approved_amount_usd=10.0,
    )
    assert not decision.allowed
    assert decision.code == "APPROVAL_REQUIRED"


def test_unverified_pricing_is_blocked():
    decision = check_provider_call(
        provider_enabled=True,
        free_tier_status="unverified",
        cost_class="unverified",
    )
    assert not decision.allowed
    assert decision.code == "UNVERIFIED_PRICING"


def test_disabled_provider_is_blocked():
    decision = check_provider_call(
        provider_enabled=False,
        free_tier_status="verified_free",
        cost_class="free",
    )
    assert not decision.allowed
    assert decision.code == "PROVIDER_DISABLED"


def test_error_classification_and_retry_policy():
    assert classify_provider_error("429 Too Many Requests", 429) == "rate_limited"
    assert classify_provider_error("invalid api key", 401) == "auth_error"
    assert classify_provider_error("quota exceeded") == "quota_exhausted"
    assert classify_provider_error("upstream broke") == "provider_error"
    assert can_retry("timeout", attempt=1, max_attempts=2)
    assert not can_retry("quota_exhausted", attempt=1, max_attempts=3)
    assert not can_retry("timeout", attempt=3, max_attempts=3)
