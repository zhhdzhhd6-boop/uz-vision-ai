"""Shared route dependencies."""

from __future__ import annotations

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import Project, User
from .security import get_current_user


def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Loyiha topilmadi")
    if project.owner_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Bu loyihaga ruxsat yo'q")
    return project


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator huquqi talab qilinadi")
    return user
