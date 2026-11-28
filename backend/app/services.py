"""Small cross-cutting services: local media storage, audit and notifications."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from .config import settings
from .models import AuditLog, Notification

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(name: str) -> str:
    cleaned = _SAFE.sub("_", name).strip("._-")
    return cleaned[:120] or f"asset-{uuid.uuid4().hex[:8]}"


class LocalStorage:
    """Local object storage adapter used for development and single hosts."""

    backend = "local"

    def __init__(self, root: str | None = None) -> None:
        self.root = Path(root or settings.media_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    def save_bytes(self, project_id: str, filename: str, data: bytes) -> tuple[str, str]:
        folder = self.root / safe_filename(project_id)
        folder.mkdir(parents=True, exist_ok=True)
        final_name = safe_filename(filename)
        path = folder / final_name
        path.write_bytes(data)
        return f"/media/{safe_filename(project_id)}/{final_name}", str(path)

    def path_for(self, uri: str) -> Path:
        """Resolve a stored ``/media/...`` URI to an absolute local path."""
        relative = uri.removeprefix("/media/").lstrip("/")
        return self.root / relative


def audit(
    db: Session,
    *,
    user_id: str | None,
    action: str,
    target: str = "",
    detail: dict | None = None,
    ip: str = "",
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action[:120],
            target=target[:255],
            detail_json=json.dumps(detail or {}, ensure_ascii=False)[:4000],
            ip=ip[:64],
        )
    )


def notify(
    db: Session,
    *,
    user_id: str,
    message: str,
    level: str = "info",
    project_id: str | None = None,
) -> None:
    db.add(
        Notification(
            user_id=user_id,
            project_id=project_id,
            level=level,
            message=message[:2000],
        )
    )


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
