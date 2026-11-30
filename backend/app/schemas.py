"""Pydantic request/response contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=200)
    name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    name: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    idea: str = Field(min_length=10, max_length=8000)
    language: str = Field(default="uz", max_length=16)
    content_type: str = Field(default="short_film", max_length=40)
    aspect_ratio: str = Field(default="16:9", max_length=12)
    target_duration_seconds: int = Field(default=60, ge=5, le=1800)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    idea: str | None = Field(default=None, max_length=8000)
    language: str | None = Field(default=None, max_length=16)
    content_type: str | None = Field(default=None, max_length=40)
    aspect_ratio: str | None = Field(default=None, max_length=12)
    target_duration_seconds: int | None = Field(default=None, ge=5, le=1800)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    idea: str
    language: str
    content_type: str
    aspect_ratio: str
    target_duration_seconds: int
    status: str
    created_at: datetime
    updated_at: datetime


class StepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    stage: str
    order_index: int
    status: str
    mode: str | None
    provider: str | None
    model: str | None
    error: str | None
    attempts: int
    started_at: datetime | None
    finished_at: datetime | None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    status: str
    current_stage: str | None
    error: str | None
    message: str | None


class WorkflowOut(BaseModel):
    project: ProjectOut
    job: JobOut | None
    steps: list[StepOut]
    notifications: list[str] = []


class ProviderModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    model_id: str
    modality: str
    cost_class: str
    context_window: int | None
    notes: str
    enabled: bool


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    display_name: str
    category: str
    docs_url: str
    base_url: str
    free_tier_status: str
    pricing_note: str
    commercial_use: str
    region_note: str
    last_verified_at: datetime | None
    enabled: bool
    configured: bool
    models: list[ProviderModelOut] = []


class ApprovalCreate(BaseModel):
    scope: str = Field(min_length=3, max_length=255)
    amount_usd: float = Field(gt=0, le=1000)
    note: str = Field(default="", max_length=2000)


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    scope: str
    amount_usd: float
    status: str
    note: str
    created_at: datetime


class PolicyOut(BaseModel):
    flags: dict[str, object]
    note: str


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    level: str
    message: str
    read: bool
    created_at: datetime
    project_id: str | None


class CredentialUpsert(BaseModel):
    provider: str = Field(min_length=2, max_length=80)
    key_name: str = Field(default="api_key", max_length=32)
    value: str = Field(min_length=6, max_length=400)
    note: str = Field(default="", max_length=500)


class CredentialOut(BaseModel):
    id: str
    provider: str
    key_name: str
    masked_value: str
    note: str
    created_at: datetime
    updated_at: datetime


class CredentialTestOut(BaseModel):
    provider: str
    ok: bool
    detail: str


class ProviderEnabledUpdate(BaseModel):
    enabled: bool


class UserProviderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    display_name: str = Field(default="", max_length=160)
    base_url: str = Field(min_length=8, max_length=500)
    model: str = Field(min_length=2, max_length=200)
    modality: str = Field(default="text", max_length=32)
    api_key: str = Field(default="", max_length=400)
    note: str = Field(default="", max_length=500)


class UserProviderUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=160)
    base_url: str | None = Field(default=None, min_length=8, max_length=500)
    model: str | None = Field(default=None, min_length=2, max_length=200)
    modality: str | None = Field(default=None, max_length=32)
    api_key: str | None = Field(default=None, max_length=400)
    note: str | None = Field(default=None, max_length=500)
    enabled: bool | None = None


class PrimaryModelUpdate(BaseModel):
    model: str = Field(min_length=1, max_length=200)


class ProviderDetectIn(BaseModel):
    base_url: str = Field(min_length=8, max_length=500)
    api_key: str = Field(default="", max_length=400)
    account_id: str = Field(default="", max_length=80)
    modality: str = Field(default="text", max_length=32)
    save: bool = True


class ProviderDetectOut(BaseModel):
    known: bool
    provider: str
    display_name: str
    base_url: str
    model: str
    modality: str
    models: list[str] = []
    models_by_modality: dict[str, list[str]] = {}
    key_valid: bool
    saved: bool
    kind: str
    configured: bool
    requires: list[str] = []
    account_id: str = ""
    detail: str = ""
