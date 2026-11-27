from __future__ import annotations

import time

from fastapi.testclient import TestClient


def _create_project(client: TestClient, auth: dict) -> dict:
    response = client.post(
        "/api/projects",
        headers=auth,
        json={
            "title": "Marsga sayohat",
            "idea": "Marsga birinchi inson sayohati haqida kinematografik qisqa metrajli film.",
            "language": "uz",
            "content_type": "short_film",
            "aspect_ratio": "16:9",
            "target_duration_seconds": 60,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _wait_for_status(client: TestClient, auth: dict, project_id: str, statuses: set[str], timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        response = client.get(f"/api/projects/{project_id}", headers=auth)
        assert response.status_code == 200, response.text
        last = response.json()
        if (last.get("job") or {}).get("status") in statuses:
            return last
        time.sleep(0.3)
    raise AssertionError(f"workflow did not reach {statuses}; last={last}")


def test_offline_vertical_slice_stops_honestly_at_image_stage(client: TestClient, auth):
    project = _create_project(client, auth)
    start = client.post(f"/api/projects/{project['id']}/start", headers=auth)
    assert start.status_code == 200, start.text

    workflow = _wait_for_status(client, auth, project["id"], {"waiting_for_free_quota"})
    steps = {step["stage"]: step for step in workflow["steps"]}
    for stage in (
        "BRIEF_ANALYSIS",
        "SCRIPT_GENERATION",
        "STORYBOARD_GENERATION",
        "CHARACTER_DESIGN",
    ):
        assert steps[stage]["status"] == "completed"
        assert steps[stage]["mode"] == "offline_template"
    assert steps["SHOT_PLANNING"]["status"] == "completed"
    assert steps["IMAGE_GENERATION"]["status"] == "blocked"
    assert "soxta" in (workflow["job"]["message"] or "").lower() or "bepul" in (
        workflow["job"]["message"] or ""
    ).lower()

    artifacts = client.get(f"/api/projects/{project['id']}/artifacts", headers=auth).json()
    assert len(artifacts["scenes"]) >= 3
    assert len(artifacts["shots"]) >= len(artifacts["scenes"])
    assert len(artifacts["characters"]) >= 1
    assert artifacts["timeline"]["clips"]
    assert artifacts["script"]["note"].startswith("OFFLINE SHABLON")

    blocked = client.get(f"/api/projects/{project['id']}/steps/IMAGE_GENERATION", headers=auth).json()
    assert blocked["status"] == "blocked"
    assert blocked["output"] is None


def test_workflow_survives_resume_without_duplicating_data(client: TestClient, auth):
    project = _create_project(client, auth)
    client.post(f"/api/projects/{project['id']}/start", headers=auth)
    _wait_for_status(client, auth, project["id"], {"waiting_for_free_quota"})

    before = client.get(f"/api/projects/{project['id']}/artifacts", headers=auth).json()
    resume = client.post(f"/api/projects/{project['id']}/resume", headers=auth)
    assert resume.status_code == 200, resume.text
    _wait_for_status(client, auth, project["id"], {"waiting_for_free_quota"})
    after = client.get(f"/api/projects/{project['id']}/artifacts", headers=auth).json()

    assert len(after["scenes"]) == len(before["scenes"])
    assert len(after["shots"]) == len(before["shots"])

    workflow = client.get(f"/api/projects/{project['id']}", headers=auth).json()
    completed = [s for s in workflow["steps"] if s["status"] == "completed"]
    assert len(completed) == 5
    assert len(workflow["notifications"]) >= 1


def test_project_cannot_start_twice_while_running(client: TestClient, auth):
    project = _create_project(client, auth)
    first = client.post(f"/api/projects/{project['id']}/start", headers=auth)
    assert first.status_code == 200
    second = client.post(f"/api/projects/{project['id']}/start", headers=auth)
    assert second.status_code in (200, 409)


def test_pause_and_cancel_endpoints(client: TestClient, auth):
    project = _create_project(client, auth)
    client.post(f"/api/projects/{project['id']}/start", headers=auth)
    _wait_for_status(client, auth, project["id"], {"waiting_for_free_quota"})
    pause = client.post(f"/api/projects/{project['id']}/pause", headers=auth)
    assert pause.status_code == 200
    cancel = client.post(f"/api/projects/{project['id']}/cancel", headers=auth)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"


def test_approval_request_never_enables_paid_calls(client: TestClient, auth):
    project = _create_project(client, auth)
    response = client.post(
        f"/api/projects/{project['id']}/approvals",
        headers=auth,
        json={"scope": "video provider overage", "amount_usd": 5, "note": "test"},
    )
    assert response.status_code == 201, response.text
    approval = response.json()
    assert approval["status"] == "pending"

    decide = client.post(
        f"/api/admin/approvals/{approval['id']}/decide?status=approved",
        headers=auth,
    )
    assert decide.status_code == 200
    assert "avtomatik to'lovga olib kelmaydi" in decide.json()["note"]

    policy = client.get("/api/settings/policy", headers=auth).json()
    assert policy["flags"]["SAMPLE_PAID_CALL"] is False
