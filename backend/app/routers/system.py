"""Provider registry, quota dashboard, notifications and admin diagnostics."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..credential_store import (
    PROVIDER_KEYS,
    PROVIDER_LABELS,
    encrypt_secret,
    is_known_provider,
    mask_secret,
    normalize_provider,
)
from ..database import get_db
from ..deps import require_admin
from ..models import (
    AgentRun,
    ApiCredential,
    Approval,
    AuditLog,
    Notification,
    ProductionJob,
    Project,
    Provider,
    ProviderHealth,
    QuotaRecord,
    User,
    UserProvider,
)
from ..providers import ProviderRouter
from ..providers.adapters import OpenAICompatibleAdapter
from ..providers.detect import classify_model, detect_provider, pick_model, probe_openai_models
from ..credential_store import decrypt_secret
from ..schemas import (
    CredentialOut,
    CredentialTestOut,
    CredentialUpsert,
    NotificationOut,
    PolicyOut,
    PrimaryModelUpdate,
    ProviderDetectIn,
    ProviderDetectOut,
    ProviderEnabledUpdate,
    ProviderModelOut,
    ProviderOut,
    UserProviderCreate,
    UserProviderUpdate,
)
from ..security import get_current_user
from ..services import audit
from ..policy import check_provider_call

router = APIRouter(tags=["system"])


def _configured_names(user: User | None = None, db: Session | None = None) -> set[str]:
    probe = ProviderRouter(db, user.id if user else None)
    return set(probe.configured_names)


@router.get("/providers/custom", response_model=list[ProviderOut])
def list_custom_providers(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProviderOut]:
    """Built-in registry entries plus this user's custom providers."""
    configured = _configured_names(user, db)
    items: list[ProviderOut] = []
    for provider in db.scalars(select(Provider).order_by(Provider.category, Provider.name)):
        out = ProviderOut.model_validate(provider)
        out.configured = provider.name in configured
        items.append(out)
    for row in db.scalars(
        select(UserProvider)
        .where(UserProvider.user_id == user.id)
        .order_by(UserProvider.created_at)
    ):
        items.append(
            ProviderOut(
                id=row.id,
                name=row.id,
                display_name=row.display_name or row.name,
                category="custom",
                docs_url="",
                base_url=row.base_url,
                free_tier_status="user_declared_free",
                pricing_note="Foydalanuvchi e'lon qilgan bepul OpenAI-compatible provayder.",
                commercial_use="Foydalanuvchi javobgarligida",
                region_note=row.note or "Custom endpoint",
                last_verified_at=row.updated_at,
                enabled=row.enabled,
                configured=bool(row.encrypted_key),
                models=[
                    ProviderModelOut(
                        model_id=row.model,
                        modality=row.modality,
                        cost_class="free",
                        context_window=None,
                        notes="Foydalanuvchi tomonidan bepul deb belgilangan.",
                        enabled=True,
                    )
                ],
            )
        )
    return items


@router.get("/providers", response_model=list[ProviderOut])
def list_providers(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProviderOut]:
    configured = _configured_names(user, db)
    stored_models = _stored_credential_models(user, db)
    items: list[ProviderOut] = []
    for provider in db.scalars(select(Provider).order_by(Provider.category, Provider.name)):
        out = ProviderOut.model_validate(provider)
        out.configured = provider.name in configured
        extra = stored_models.get(provider.name)
        if extra:
            known = {model.model_id for model in out.models}
            for model_id in extra:
                if model_id in known:
                    continue
                out.models.append(
                    ProviderModelOut(
                        model_id=model_id,
                        modality=classify_model(model_id, provider.category),
                        cost_class="free",
                        context_window=None,
                        notes="Provayder /models ro'yxatidan avtomatik aniqlangan.",
                        enabled=True,
                    )
                )
        items.append(out)
    for row in db.scalars(
        select(UserProvider)
        .where(UserProvider.user_id == user.id)
        .order_by(UserProvider.created_at)
    ):
        out = _custom_provider_out(row)
        out.configured = bool(row.encrypted_key)
        items.append(out)
    return items


@router.get("/providers/health")
def provider_health(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[dict]:
    latest = {}
    for row in db.scalars(select(ProviderHealth).order_by(ProviderHealth.checked_at.desc()).limit(300)):
        latest.setdefault(row.provider_id, row)
    providers = {p.id: p for p in db.scalars(select(Provider))}
    return [
        {
            "provider": providers[pid].name if pid in providers else pid,
            "status": row.status,
            "detail": row.detail,
            "checked_at": row.checked_at,
        }
        for pid, row in latest.items()
    ]


@router.post("/providers/custom", response_model=ProviderOut, status_code=201)
def create_custom_provider(
    payload: UserProviderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProviderOut:
    base_url = payload.base_url.strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=422, detail="base_url http(s) bilan boshlanishi kerak")
    row = UserProvider(
        user_id=user.id,
        name=payload.name.strip(),
        display_name=payload.display_name.strip() or payload.name.strip(),
        base_url=base_url,
        model=payload.model.strip(),
        modality=payload.modality.strip() or "text",
        encrypted_key=encrypt_secret(payload.api_key.strip()) if payload.api_key.strip() else "",
        models_json="",
        enabled=True,
        note=payload.note[:500],
    )
    db.add(row)
    audit(
        db,
        user_id=user.id,
        action="provider.custom.create",
        target=row.name,
        detail={"model": row.model, "base_url": base_url},
    )
    db.commit()
    db.refresh(row)
    return _custom_provider_out(row)


@router.patch("/providers/custom/{provider_id}", response_model=ProviderOut)
def update_custom_provider(
    provider_id: str,
    payload: UserProviderUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProviderOut:
    row = db.get(UserProvider, provider_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Provayder topilmadi")
    if payload.base_url is not None:
        base_url = payload.base_url.strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise HTTPException(status_code=422, detail="base_url http(s) bilan boshlanishi kerak")
        row.base_url = base_url
    if payload.display_name is not None:
        row.display_name = payload.display_name[:160]
    if payload.model is not None:
        row.model = payload.model.strip()[:200]
        if payload.modality is None:
            row.modality = classify_model(row.model, row.modality or "text")
    if payload.modality is not None:
        row.modality = payload.modality.strip()[:32] or "text"
    if payload.note is not None:
        row.note = payload.note[:500]
    if payload.enabled is not None:
        row.enabled = payload.enabled
    if payload.api_key is not None:
        row.encrypted_key = encrypt_secret(payload.api_key.strip()) if payload.api_key.strip() else ""
    audit(
        db,
        user_id=user.id,
        action="provider.custom.update",
        target=row.name,
        detail={"enabled": row.enabled},
    )
    db.commit()
    db.refresh(row)
    return _custom_provider_out(row)


@router.post("/providers/custom/{provider_id}/refresh", response_model=ProviderOut)
async def refresh_custom_models(
    provider_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProviderOut:
    """Re-probe an existing custom endpoint and store its full model catalogue."""
    row = db.get(UserProvider, provider_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Provayder topilmadi")
    if not row.encrypted_key:
        raise HTTPException(status_code=400, detail="API kaliti kiritilmagan")
    try:
        api_key = decrypt_secret(row.encrypted_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Kalitni tiklab bo'lmadi") from exc
    models, status = await probe_openai_models(row.base_url, api_key)
    if status == "auth":
        raise HTTPException(status_code=400, detail="Kalit rad etildi (401/403)")
    if status != "ok" or not models:
        raise HTTPException(status_code=422, detail="Endpoint /models ro'yxatini qaytarmadi")
    row.models_json = json.dumps(models[:500])
    if row.model not in models:
        picked = pick_model(models, row.modality or "text") or models[0]
        row.model = picked
        row.modality = classify_model(picked, row.modality or "text")
    audit(
        db,
        user_id=user.id,
        action="provider.custom.refresh",
        target=row.name,
        detail={"models": len(models)},
    )
    db.commit()
    db.refresh(row)
    return _custom_provider_out(row)


@router.delete("/providers/custom/{provider_id}", status_code=204)
def delete_custom_provider(
    provider_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    row = db.get(UserProvider, provider_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Provayder topilmadi")
    name = row.name
    db.delete(row)
    audit(db, user_id=user.id, action="provider.custom.delete", target=name)
    db.commit()


@router.post("/providers/custom/{provider_id}/test", response_model=CredentialTestOut)
async def test_custom_provider(
    provider_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CredentialTestOut:
    row = db.get(UserProvider, provider_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Provayder topilmadi")
    if not row.encrypted_key:
        raise HTTPException(status_code=400, detail="API kaliti kiritilmagan")
    adapter = OpenAICompatibleAdapter(
        name=row.id,
        base_url=row.base_url,
        model=row.model,
        api_key=decrypt_secret(row.encrypted_key),
        display_name=row.display_name or row.name,
    )
    try:
        result = await adapter.test_connection()
    except Exception as exc:  # provider boundary
        return CredentialTestOut(provider=row.name, ok=False, detail=str(exc)[:300])
    return CredentialTestOut(
        provider=row.name,
        ok=True,
        detail=f"Ulanish muvaffaqiyatli. Javob: {result.get('sample', '')[:120]}",
    )


def _upsert_builtin_credential(
    db: Session,
    user: User,
    provider: str,
    key_name: str,
    value: str,
    note: str,
    models: list[str] | None = None,
) -> ApiCredential:
    row = db.scalar(
        select(ApiCredential).where(
            ApiCredential.user_id == user.id,
            ApiCredential.provider == provider,
            ApiCredential.key_name == key_name,
        )
    )
    if not row:
        row = ApiCredential(user_id=user.id, provider=provider, key_name=key_name)
        db.add(row)
    row.encrypted_value = encrypt_secret(value)
    row.masked_value = mask_secret(value)
    row.note = note[:500]
    if models is not None:
        row.models_json = json.dumps(models[:500])
    return row


def _upsert_custom_from_detect(
    db: Session, user: User, result: dict, api_key: str, note: str
) -> UserProvider:
    row = db.scalar(
        select(UserProvider).where(
            UserProvider.user_id == user.id,
            UserProvider.name == result["provider"],
        )
    )
    if not row:
        row = UserProvider(user_id=user.id, name=result["provider"])
        db.add(row)
    row.display_name = result["display_name"] or result["provider"]
    row.base_url = result["base_url"]
    row.model = result["model"]
    row.modality = result["modality"]
    row.encrypted_key = encrypt_secret(api_key)
    row.models_json = json.dumps(result.get("models", [])[:500])
    row.enabled = True
    row.note = note[:500]
    return row


@router.post("/providers/auto-connect", response_model=ProviderDetectOut)
async def auto_connect_provider(
    payload: ProviderDetectIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProviderDetectOut:
    """Detect the provider from a base URL + key and optionally persist it."""
    if not settings.user_credentials_enabled:
        raise HTTPException(status_code=403, detail="Foydalanuvchi kalitlari o'chirilgan")
    result = await detect_provider(payload.base_url, payload.api_key, payload.modality or "text")

    if not payload.save or not result["key_valid"]:
        if not result["detail"]:
            result["detail"] = "Kalitni tasdiqlab bo'lmadi."
        return ProviderDetectOut(**result)

    if result["kind"] == "builtin":
        provider = result["provider"]
        account_id = payload.account_id.strip() or result.get("account_id", "")
        if provider == "cloudflare" and not account_id:
            result["requires"] = ["account_id"]
            result["saved"] = False
            result["configured"] = False
            return ProviderDetectOut(**result)
        detected = [result["model"]] + [
            model for model in result.get("models", []) if model != result["model"]
        ]
        _upsert_builtin_credential(
            db,
            user,
            provider,
            "api_key",
            payload.api_key.strip(),
            "avtomatik aniqlandi",
            models=[model for model in detected if model],
        )
        if provider == "cloudflare":
            _upsert_builtin_credential(
                db, user, provider, "account_id", account_id, "avtomatik aniqlandi"
            )
        audit(
            db,
            user_id=user.id,
            action="provider.auto_connect",
            target=provider,
            detail={"kind": "builtin"},
        )
        db.commit()
        result.update(saved=True, configured=True)
        return ProviderDetectOut(**result)

    if result["kind"] == "custom" and result["model"]:
        _upsert_custom_from_detect(
            db, user, result, payload.api_key.strip(), "avtomatik aniqlandi"
        )
        audit(
            db,
            user_id=user.id,
            action="provider.auto_connect",
            target=result["provider"],
            detail={"kind": "custom", "model": result["model"]},
        )
        db.commit()
        result.update(saved=True, configured=True)
        return ProviderDetectOut(**result)

    result["saved"] = False
    result["configured"] = False
    return ProviderDetectOut(**result)


def _stored_credential_models(user: User, db: Session) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    rows = db.scalars(
        select(ApiCredential).where(
            ApiCredential.user_id == user.id, ApiCredential.key_name == "api_key"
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
            result[row.provider] = [str(item) for item in parsed if isinstance(item, str) and item]
    return result


def _custom_models(row: UserProvider) -> list[str]:
    models: list[str] = []
    if row.models_json:
        try:
            parsed = json.loads(row.models_json)
        except (TypeError, ValueError):
            parsed = []
        if isinstance(parsed, list):
            models = [str(item) for item in parsed if isinstance(item, str) and item]
    if row.model and row.model not in models:
        models.insert(0, row.model)
    return models


def _custom_provider_out(row: UserProvider) -> ProviderOut:
    models = _custom_models(row)
    return ProviderOut(
        id=row.id,
        name=row.id,
        display_name=row.display_name or row.name,
        category="custom",
        docs_url="",
        base_url=row.base_url,
        free_tier_status="user_declared_free",
        pricing_note="Foydalanuvchi e'lon qilgan bepul OpenAI-compatible provayder.",
        commercial_use="Foydalanuvchi javobgarligida",
        region_note=row.note or "Custom endpoint",
        last_verified_at=row.updated_at,
        enabled=row.enabled,
        configured=bool(row.encrypted_key),
        models=[
            ProviderModelOut(
                model_id=model_id,
                modality=classify_model(model_id, row.modality),
                cost_class="free",
                context_window=None,
                notes="Foydalanuvchi tomonidan bepul deb belgilangan.",
                enabled=True,
            )
            for model_id in models
        ],
    )


@router.patch("/providers/{name}/enabled")
def toggle_provider(
    name: str,
    payload: ProviderEnabledUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    enabled = payload.enabled
    custom = db.scalar(select(UserProvider).where(UserProvider.id == name))
    if custom:
        custom.enabled = enabled
        db.commit()
        return {"name": name, "enabled": enabled}
    provider = db.scalar(select(Provider).where(Provider.name == name))
    if not provider:
        raise HTTPException(status_code=404, detail="Provayder topilmadi")
    if provider.free_tier_status != "verified_free":
        raise HTTPException(
            status_code=409,
            detail="Tasdiqlanmagan provayder FREE_ONLY_MODE da yoqilmaydi",
        )
    provider.enabled = enabled
    audit(
        db,
        user_id=admin.id,
        action="provider.toggle",
        target=name,
        detail={"enabled": enabled},
    )
    db.commit()
    return {"name": name, "enabled": enabled}


@router.get("/usage/summary")
def usage_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = list(db.scalars(select(QuotaRecord)))
    providers = {p.id: p.name for p in db.scalars(select(Provider))}
    by_provider: dict[str, dict] = {}
    for row in rows:
        name = providers.get(row.provider_id or "", "offline")
        bucket = by_provider.setdefault(
            name, {"provider": name, "requests": 0, "failures": 0, "cost_usd": 0.0, "today_requests": 0}
        )
        bucket["requests"] += row.requests
        bucket["failures"] += row.failures
        bucket["cost_usd"] += row.estimated_cost_usd
        if row.day == today:
            bucket["today_requests"] += row.requests
    configured = _configured_names(user, db)
    return {
        "date": today,
        "providers": sorted(by_provider.values(), key=lambda item: item["requests"], reverse=True),
        "configured_providers": sorted(configured),
        "offline_template_active": not bool(configured) and settings.allow_offline_template,
        "policy": settings.policy_snapshot,
        "estimated_spend_usd": round(sum(row.estimated_cost_usd for row in rows), 4),
        "budget_usd": settings.default_budget_usd,
        "note": (
            "Barcha so'rovlar bepul tarif doirasida bo'lishi shart. "
            "Pullik provayderlar backend darajasida bloklangan."
        ),
    }


@router.get("/settings/policy", response_model=PolicyOut)
def policy_view(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> PolicyOut:
    decision = check_provider_call(
        provider_enabled=True,
        free_tier_status="verified_free",
        cost_class="free",
    )
    return PolicyOut(
        flags={
            **settings.policy_snapshot,
            "SAMPLE_FREE_CALL": decision.allowed,
            "SAMPLE_PAID_CALL": (
                check_provider_call(
                    provider_enabled=True,
                    free_tier_status="verified_free",
                    cost_class="paid",
                    estimated_cost_usd=1.0,
                    approved_amount_usd=0.0,
                ).allowed
            ),
            "SAMPLE_UNVERIFIED_CALL": (
                check_provider_call(
                    provider_enabled=True,
                    free_tier_status="unverified",
                    cost_class="unverified",
                ).allowed
            ),
        },
        note=(
            "Bu qiymatlar faqat server muhit o'zgaruvchilari orqali boshqariladi; "
            "brauzer ularni o'zgartira olmaydi. Sukut bo'yicha ruxsat etilgan xarajat: $0."
        ),
    )


@router.get("/notifications", response_model=list[NotificationOut])
def my_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
            .limit(100)
        )
    )


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Notification:
    note = db.get(Notification, notification_id)
    if not note or note.user_id != user.id:
        raise HTTPException(status_code=404, detail="Bildirishnoma topilmadi")
    note.read = True
    db.commit()
    db.refresh(note)
    return note


@router.get("/credentials", response_model=list[CredentialOut])
def list_credentials(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ApiCredential]:
    if not settings.user_credentials_enabled:
        raise HTTPException(status_code=403, detail="Foydalanuvchi kalitlari o'chirilgan")
    return list(
        db.scalars(
            select(ApiCredential)
            .where(ApiCredential.user_id == user.id)
            .order_by(ApiCredential.provider, ApiCredential.key_name)
        )
    )


@router.put("/credentials", response_model=CredentialOut)
def upsert_credential(
    payload: CredentialUpsert,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ApiCredential:
    if not settings.user_credentials_enabled:
        raise HTTPException(status_code=403, detail="Foydalanuvchi kalitlari o'chirilgan")
    provider = normalize_provider(payload.provider)
    if not is_known_provider(provider):
        raise HTTPException(status_code=400, detail="Bu provayder uchun kalit saqlanmaydi")
    key_name = payload.key_name.strip() or "api_key"
    if key_name not in PROVIDER_KEYS[provider]:
        raise HTTPException(status_code=422, detail="key_name noto'g'ri")
    value = payload.value.strip()
    if len(value) < 8:
        raise HTTPException(status_code=422, detail="Kalit juda qisqa")
    row = db.scalar(
        select(ApiCredential).where(
            ApiCredential.user_id == user.id,
            ApiCredential.provider == provider,
            ApiCredential.key_name == key_name,
        )
    )
    if not row:
        row = ApiCredential(
            user_id=user.id, provider=provider, key_name=key_name
        )
        db.add(row)
    row.encrypted_value = encrypt_secret(value)
    row.masked_value = mask_secret(value)
    row.note = payload.note[:500]
    audit(
        db,
        user_id=user.id,
        action="credential.save",
        target=provider,
        detail={"key_name": key_name},
    )
    db.commit()
    db.refresh(row)
    return row


@router.delete("/credentials/{credential_id}", status_code=204)
def delete_credential(
    credential_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    row = db.get(ApiCredential, credential_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Kalit topilmadi")
    provider = row.provider
    db.delete(row)
    audit(
        db,
        user_id=user.id,
        action="credential.delete",
        target=provider,
        detail={"key_name": row.key_name},
    )
    db.commit()


@router.post("/credentials/{provider}/test", response_model=CredentialTestOut)
async def test_credential(
    provider: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CredentialTestOut:
    normalized = normalize_provider(provider)
    if not is_known_provider(normalized):
        raise HTTPException(status_code=400, detail="Provayder topilmadi")
    router = ProviderRouter(db, user.id)
    adapter = next((item for item in router.text_adapters if item.name == normalized), None)
    if adapter is None or not adapter.configured:
        raise HTTPException(
            status_code=400,
            detail=f"{PROVIDER_LABELS.get(normalized, normalized)} kaliti to'liq sozlanmagan",
        )
    try:
        result = await adapter.test_connection()
    except Exception as exc:  # provider boundary
        return CredentialTestOut(provider=normalized, ok=False, detail=str(exc)[:300])
    return CredentialTestOut(
        provider=normalized,
        ok=True,
        detail=f"Ulanish muvaffaqiyatli. Javob: {result.get('sample', '')[:120]}",
    )


@router.patch("/credentials/{provider}/model")
def set_primary_model(
    provider: str,
    payload: PrimaryModelUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Pick the preferred model for a built-in provider from its detected list."""
    normalized = normalize_provider(provider)
    if not is_known_provider(normalized):
        raise HTTPException(status_code=400, detail="Provayder topilmadi")
    row = db.scalar(
        select(ApiCredential).where(
            ApiCredential.user_id == user.id,
            ApiCredential.provider == normalized,
            ApiCredential.key_name == "api_key",
        )
    )
    if not row or not row.models_json:
        raise HTTPException(status_code=404, detail="Bu provayder uchun model ro'yxati yo'q")
    try:
        parsed = json.loads(row.models_json)
    except (TypeError, ValueError):
        parsed = []
    models = [str(item) for item in parsed if isinstance(item, str) and item]
    if payload.model not in models:
        raise HTTPException(status_code=422, detail="Model ro'yxatda yo'q")
    reordered = [payload.model] + [model for model in models if model != payload.model]
    row.models_json = json.dumps(reordered[:500])
    audit(
        db,
        user_id=user.id,
        action="credential.primary_model",
        target=normalized,
        detail={"model": payload.model},
    )
    db.commit()
    return {"provider": normalized, "model": payload.model}


@router.get("/admin/overview")
def admin_overview(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    def count(model) -> int:
        return int(db.scalar(select(func.count()).select_from(model)) or 0)

    return {
        "users": count(User),
        "projects": count(Project),
        "jobs": count(ProductionJob),
        "agent_runs": count(AgentRun),
        "audit_logs": count(AuditLog),
        "pending_approvals": int(
            db.scalar(
                select(func.count()).select_from(Approval).where(Approval.status == "pending")
            )
            or 0
        ),
        "provider_errors": int(
            db.scalar(
                select(func.count()).select_from(ProviderHealth).where(ProviderHealth.status == "error")
            )
            or 0
        ),
        "environment": settings.environment,
        "policy": settings.policy_snapshot,
    }


@router.get("/admin/audit-logs")
def audit_logs(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
    limit: int = 100,
) -> list[dict]:
    rows = list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500))))
    return [
        {
            "id": row.id,
            "user_id": row.user_id,
            "action": row.action,
            "target": row.target,
            "detail": row.detail_json,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/admin/approvals")
def admin_approvals(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[dict]:
    rows = list(db.scalars(select(Approval).order_by(Approval.created_at.desc())))
    return [
        {
            "id": row.id,
            "project_id": row.project_id,
            "scope": row.scope,
            "amount_usd": row.amount_usd,
            "status": row.status,
            "note": row.note,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.post("/admin/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    status: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    if status not in {"approved", "rejected"}:
        raise HTTPException(status_code=422, detail="status approved yoki rejected bo'lishi kerak")
    approval = db.get(Approval, approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Tasdiq so'rovi topilmadi")
    approval.status = status
    approval.decided_at = datetime.now(timezone.utc)
    audit(
        db,
        user_id=admin.id,
        action="approval.decide",
        target=approval.id,
        detail={"status": status},
    )
    db.commit()
    return {
        "id": approval.id,
        "status": approval.status,
        "note": (
            "Tasdiq yozib olindi. Bu versiyada pullik bajarish adapteri ulanmagan, "
            "shuning uchun tasdiq avtomatik to'lovga olib kelmaydi."
        ),
    }


@router.get("/admin/health")
def admin_health(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    try:
        db.execute(select(1))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    running = int(
        db.scalar(
            select(func.count())
            .select_from(ProductionJob)
            .where(ProductionJob.status.in_(["queued", "running"]))
        )
        or 0
    )
    blocked = int(
        db.scalar(
            select(func.count())
            .select_from(ProductionJob)
            .where(ProductionJob.status == "waiting_for_free_quota")
        )
        or 0
    )
    return {
        "database": "ok" if db_ok else "error",
        "active_jobs": running,
        "blocked_jobs": blocked,
        "configured_providers": sorted(_configured_names(admin, db)),
        "policy": settings.policy_snapshot,
    }
