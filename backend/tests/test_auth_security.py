from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.security import hash_password, verify_password


def test_password_hashing_is_salted_and_verifiable():
    first = hash_password("correct horse battery staple")
    second = hash_password("correct horse battery staple")
    assert first != second
    assert "correct horse" not in first
    assert verify_password("correct horse battery staple", first)
    assert not verify_password("wrong password", first)


def test_projects_require_authentication(client: TestClient):
    response = client.get("/api/projects")
    assert response.status_code == 401


def test_register_login_and_me(client: TestClient):
    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    register = client.post(
        "/api/auth/register",
        json={"email": email, "password": "super-secret-123", "name": "Test User"},
    )
    assert register.status_code == 201, register.text
    token = register.json()["access_token"]

    login = client.post("/api/auth/login", json={"email": email, "password": "super-secret-123"})
    assert login.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    duplicate = client.post(
        "/api/auth/register",
        json={"email": email, "password": "another-password-1"},
    )
    assert duplicate.status_code == 409
    assert token


def test_provider_registry_never_exposes_secrets(client: TestClient, auth):
    response = client.get("/api/providers", headers=auth)
    assert response.status_code == 200
    body = response.text.lower()
    assert "api_key" not in body
    assert "authorization" not in body
    providers = response.json()
    assert any(p["name"] == "gemini" for p in providers)
    assert all(p["free_tier_status"] == "verified_free" for p in providers)


def test_policy_endpoint_reports_paid_calls_blocked(client: TestClient, auth):
    response = client.get("/api/settings/policy", headers=auth)
    assert response.status_code == 200
    flags = response.json()["flags"]
    assert flags["FREE_ONLY_MODE"] is True
    assert flags["DEFAULT_BUDGET_USD"] == 0
    assert flags["SAMPLE_FREE_CALL"] is True
    assert flags["SAMPLE_PAID_CALL"] is False
    assert flags["SAMPLE_UNVERIFIED_CALL"] is False
