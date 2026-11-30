from __future__ import annotations

import asyncio

from app.providers.base import ProviderError, extract_json
from app.providers.registry import ProviderRouter


class FakeAdapter:
    def __init__(self, name: str, mode: str = "ok") -> None:
        self.name = name
        self.model = f"{name}-model"
        self.mode = mode
        self.configured = True

    async def generate_json(self, prompt: str, system: str | None = None):
        if self.mode == "quota":
            raise ProviderError("quota exceeded", status_code=402, error_class="quota_exhausted")
        return '{"scenes": [{"title": "ok"}]}', {"tokens": 1}


class ExplodingAdapter(FakeAdapter):
    async def generate_json(self, prompt: str, system: str | None = None):
        raise RuntimeError("socket disconnected")


def test_router_falls_back_to_second_real_provider():
    router = ProviderRouter(db=None)
    router.text_adapters = [FakeAdapter("first", "quota"), FakeAdapter("second")]
    result = asyncio.run(router.generate_text("hello"))
    assert result is not None
    assert result.provider == "second"
    assert result.mode == "real_free_api"


def test_router_falls_back_after_network_exception():
    router = ProviderRouter(db=None)
    router.text_adapters = [ExplodingAdapter("broken"), FakeAdapter("healthy")]
    result = asyncio.run(router.generate_text("hello"))
    assert result is not None
    assert result.provider == "healthy"


def test_router_returns_none_when_only_offline_template_allowed():
    router = ProviderRouter(db=None)
    router.text_adapters = [FakeAdapter("quota-only", "quota")]
    result = asyncio.run(router.generate_text("hello"))
    assert result is None


def test_router_reports_no_eligible_provider_when_offline_disabled(monkeypatch):
    from app import config

    monkeypatch.setattr(config.settings, "allow_offline_template", False)
    router = ProviderRouter(db=None)
    router.text_adapters = [FakeAdapter("quota-only", "quota")]
    try:
        asyncio.run(router.generate_text("hello"))
    except Exception as exc:  # NoEligibleProvider
        assert "Bepul matn provayderi mavjud emas" in str(exc)
    else:
        raise AssertionError("expected NoEligibleProvider")


def test_extract_json_handles_markdown_fences():
    payload = extract_json('```json\n{"title": "Mars", "scenes": []}\n```')
    assert payload["title"] == "Mars"


class ModelSwitchingAdapter(FakeAdapter):
    def __init__(self, name: str, failing_models: set[str]) -> None:
        super().__init__(name)
        self.failing_models = failing_models
        self.model = "primary-model"
        self.tried: list[str] = []

    async def generate_json(self, prompt: str, system: str | None = None):
        self.tried.append(self.model)
        if self.model in self.failing_models:
            raise ProviderError("model unavailable", status_code=404, error_class="provider_error")
        return '{"scenes": [{"title": "ok"}]}', {"tokens": 1}


def test_router_tries_other_models_within_same_provider():
    adapter = ModelSwitchingAdapter("groq", {"primary-model"})
    router = ProviderRouter(db=None)
    router.text_adapters = [adapter]
    router.model_options = {"groq": ["primary-model", "backup-model"]}
    result = asyncio.run(router.generate_text("hello"))
    assert result is not None
    assert result.provider == "groq"
    assert result.model == "backup-model"
    assert adapter.tried == ["primary-model", "backup-model"]
    assert adapter.model == "primary-model"
