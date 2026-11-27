"""MCP server exposing UZ Vision AI to external AI agents.

The server talks to the existing REST API over HTTP, so it never touches the
database directly and inherits all authentication and financial policy checks.

Run with: python -m mcp_server.server
Environment:
  UZVISION_API_URL   Base URL of the backend (default http://127.0.0.1:8001)
  UZVISION_TOKEN     Bearer token for the API (required)
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

API_URL = os.getenv("UZVISION_API_URL", "http://127.0.0.1:8001").rstrip("/")
TOKEN = os.getenv("UZVISION_TOKEN", "")
PORT = int(os.getenv("PORT", "8080"))

mcp = FastMCP("uz-vision-ai", host="0.0.0.0", port=PORT)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Any) -> Any:
    from starlette.responses import JSONResponse

    return JSONResponse({"status": "ok", "service": "uzvision-mcp"})


def _headers() -> dict[str, str]:
    if not TOKEN:
        raise RuntimeError("UZVISION_TOKEN sozlanmagan")
    return {"Authorization": f"Bearer {TOKEN}"}


async def _request(method: str, path: str, **kwargs: Any) -> Any:
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.request(
            method, f"{API_URL}{path}", headers=_headers(), **kwargs
        )
    if response.status_code >= 400:
        raise RuntimeError(f"{response.status_code}: {response.text[:300]}")
    if response.status_code == 204:
        return {"ok": True}
    return response.json()


@mcp.tool()
async def list_projects(limit: int = 20) -> list[dict]:
    """List the caller's film projects with job status."""
    return await _request("GET", f"/api/projects?limit={limit}")


@mcp.tool()
async def create_project(
    title: str,
    idea: str,
    language: str = "uz",
    content_type: str = "short_film",
    aspect_ratio: str = "16:9",
    target_duration_seconds: int = 60,
) -> dict:
    """Create a new film project (draft, not started)."""
    return await _request(
        "POST",
        "/api/projects",
        json={
            "title": title,
            "idea": idea,
            "language": language,
            "content_type": content_type,
            "aspect_ratio": aspect_ratio,
            "target_duration_seconds": target_duration_seconds,
        },
    )


@mcp.tool()
async def project_status(project_id: str) -> dict:
    """Get project status, job state and all stage results."""
    return await _request("GET", f"/api/projects/{project_id}")


@mcp.tool()
async def start_project(project_id: str, restart: bool = False) -> dict:
    """Start (or restart) the 11-stage production workflow."""
    return await _request(
        "POST", f"/api/projects/{project_id}/start?restart={str(restart).lower()}"
    )


@mcp.tool()
async def pause_project(project_id: str) -> dict:
    """Pause a running production job."""
    return await _request("POST", f"/api/projects/{project_id}/pause")


@mcp.tool()
async def resume_project(project_id: str) -> dict:
    """Resume a paused or blocked production job."""
    return await _request("POST", f"/api/projects/{project_id}/resume")


@mcp.tool()
async def cancel_project(project_id: str) -> dict:
    """Cancel a production job."""
    return await _request("POST", f"/api/projects/{project_id}/cancel")


@mcp.tool()
async def retry_stage(project_id: str, stage: str) -> dict:
    """Retry one stage, e.g. IMAGE_GENERATION."""
    return await _request("POST", f"/api/projects/{project_id}/steps/{stage}/retry")


@mcp.tool()
async def list_providers() -> list[dict]:
    """List configured free providers (no secret values)."""
    return await _request("GET", "/api/providers")


@mcp.tool()
async def usage_summary() -> dict:
    """Show quota usage and the enforced financial policy."""
    return await _request("GET", "/api/usage/summary")


@mcp.tool()
async def export_manifest(project_id: str) -> dict:
    """Download the truthful JSON manifest for a project."""
    return await _request("GET", f"/api/projects/{project_id}/export")


def main() -> None:
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()