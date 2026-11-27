from __future__ import annotations

import time
import uuid

from fastapi.testclient import TestClient

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _create_project(client: TestClient, auth: dict) -> dict:
    response = client.post(
        "/api/projects",
        headers=auth,
        json={
            "title": f"Asset test {uuid.uuid4().hex[:6]}",
            "idea": "Kadrlar va aktivlar validatsiyasini tekshirish uchun qisqa film g'oyasi.",
            "language": "uz",
            "content_type": "short_film",
            "aspect_ratio": "16:9",
            "target_duration_seconds": 30,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _wait_blocked(client: TestClient, auth: dict, project_id: str, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = client.get(f"/api/projects/{project_id}", headers=auth)
        assert response.status_code == 200, response.text
        workflow = response.json()
        if (workflow.get("job") or {}).get("status") == "waiting_for_free_quota":
            return workflow
        time.sleep(0.25)
    raise AssertionError("workflow did not block honestly")


def test_asset_upload_validates_mime_and_signature(client: TestClient, auth):
    project = _create_project(client, auth)

    wrong_mime = client.post(
        f"/api/projects/{project['id']}/assets",
        headers=auth,
        data={"kind": "image"},
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert wrong_mime.status_code == 415

    fake_png = client.post(
        f"/api/projects/{project['id']}/assets",
        headers=auth,
        data={"kind": "image"},
        files={"file": ("fake.png", b"not really a png", "image/png")},
    )
    assert fake_png.status_code == 415

    ok = client.post(
        f"/api/projects/{project['id']}/assets",
        headers=auth,
        data={"kind": "image"},
        files={"file": ("../../evil name.PNG", PNG_BYTES, "image/png")},
    )
    assert ok.status_code == 201, ok.text
    asset = ok.json()
    assert asset["mode"] == "user_upload"
    assert asset["status"] == "ready"
    assert asset["uri"].startswith("/media/")
    assert "evil name" not in asset["uri"].split("/")[-1]
    assert "/" not in asset["uri"].rsplit("/", 1)[-1]

    artifacts = client.get(f"/api/projects/{project['id']}/artifacts", headers=auth).json()
    assert any(item["id"] == asset["id"] for item in artifacts["assets"])


def test_asset_upload_rejects_oversized_file(client: TestClient, auth, monkeypatch):
    from app import config

    project = _create_project(client, auth)
    monkeypatch.setattr(config.settings, "max_upload_bytes", 8)
    response = client.post(
        f"/api/projects/{project['id']}/assets",
        headers=auth,
        data={"kind": "image"},
        files={"file": ("big.png", PNG_BYTES, "image/png")},
    )
    assert response.status_code == 413


def test_timeline_can_be_manually_reordered_and_trimmed(client: TestClient, auth):
    project = _create_project(client, auth)
    client.post(f"/api/projects/{project['id']}/start", headers=auth)
    _wait_blocked(client, auth, project["id"])

    artifacts = client.get(f"/api/projects/{project['id']}/artifacts", headers=auth).json()
    clips = artifacts["timeline"]["clips"]
    assert len(clips) >= 2

    reordered = list(reversed(clips))
    payload = {
        "clips": [
            {"shot_index": clip["shot_index"], "duration_seconds": 1.5 + index}
            for index, clip in enumerate(reordered)
        ],
        "note": "Qo'lda tekshirilgan tartib",
    }
    response = client.patch(f"/api/projects/{project['id']}/timeline", headers=auth, json=payload)
    assert response.status_code == 200, response.text
    content = response.json()
    assert content["manual"] is True
    assert [clip["shot_index"] for clip in content["clips"]] == [
        clip["shot_index"] for clip in reordered
    ]
    assert content["clips"][0]["duration_seconds"] == 1.5

    updated = client.get(f"/api/projects/{project['id']}/artifacts", headers=auth).json()
    assert [clip["shot_index"] for clip in updated["timeline"]["clips"]] == [
        clip["shot_index"] for clip in reordered
    ]


def test_export_manifest_is_honest_and_downloadable(client: TestClient, auth):
    project = _create_project(client, auth)
    client.post(f"/api/projects/{project['id']}/start", headers=auth)
    _wait_blocked(client, auth, project["id"])

    response = client.get(f"/api/projects/{project['id']}/export", headers=auth)
    assert response.status_code == 200, response.text
    assert "attachment" in response.headers.get("content-disposition", "")
    body = response.json()
    assert body["format"] == "uzvision.project_manifest.v1"
    assert body["render_ready"] is False
    assert body["artifacts"]["timeline"]["clips"]
    assert "video emas" in body["note"]
    assert body["policy"]["FREE_ONLY_MODE"] is True


def test_project_access_is_limited_to_owner_or_admin(client: TestClient, auth):
    project = _create_project(client, auth)
    email = f"other-{uuid.uuid4().hex[:8]}@example.com"
    register = client.post(
        "/api/auth/register",
        json={"email": email, "password": "another-secret-123", "name": "Other User"},
    )
    assert register.status_code == 201, register.text
    other = {"Authorization": f"Bearer {register.json()['access_token']}"}

    assert client.get(f"/api/projects/{project['id']}", headers=other).status_code == 403
    assert client.get(f"/api/projects/{project['id']}/artifacts", headers=other).status_code == 403
    assert (
        client.post(
            f"/api/projects/{project['id']}/assets",
            headers=other,
            data={"kind": "image"},
            files={"file": ("x.png", PNG_BYTES, "image/png")},
        ).status_code
        == 403
    )
