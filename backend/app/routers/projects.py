"""Project management, workflow control and live progress."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..deps import get_project
from ..director import (
    STAGES,
    STAGE_LABELS,
    build_workflow,
    ensure_job,
    request_cancel,
    request_pause,
    resume_job,
    start_project,
)
from ..director.orchestrator import ActiveJobError
from ..models import (
    Approval,
    Asset,
    Character,
    Notification,
    ProductionJob,
    Project,
    ProjectVersion,
    RenderJob,
    Scene,
    Script,
    Shot,
    Storyboard,
    Timeline,
    User,
    WorkflowStep,
)
from ..schemas import (
    ApprovalCreate,
    ApprovalOut,
    JobOut,
    NotificationOut,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    StepOut,
    WorkflowOut,
)
from ..security import get_current_user
from ..services import LocalStorage, audit, iso, notify, safe_filename, utcnow

router = APIRouter(prefix="/projects", tags=["projects"])

TERMINAL = {"completed", "failed", "cancelled"}

UPLOAD_MIME = {
    "image": {"image/png", "image/jpeg", "image/webp"},
    "video": {"video/mp4", "video/webm", "video/quicktime"},
    "audio": {"audio/mpeg", "audio/wav", "audio/x-wav", "audio/ogg", "audio/webm"},
}


class TimelineClipIn(BaseModel):
    shot_index: int = Field(ge=0, le=10000)
    duration_seconds: float = Field(gt=0, le=120)
    scene_id: str | None = None


class TimelineUpdateIn(BaseModel):
    clips: list[TimelineClipIn] = Field(min_length=1, max_length=200)
    aspect_ratio: str | None = None
    note: str | None = Field(default=None, max_length=500)


def _signature_ok(mime: str, head: bytes) -> bool:
    """Best-effort content sniffing so a renamed executable is not stored as media."""
    if mime == "image/png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if mime == "image/jpeg":
        return head.startswith(b"\xff\xd8\xff")
    if mime == "image/webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if mime in {"video/mp4", "video/quicktime"}:
        return len(head) >= 12 and head[4:8] == b"ftyp"
    if mime == "video/webm":
        return head.startswith(b"\x1aE\xdf\xa3")
    if mime == "audio/mpeg":
        return head.startswith(b"ID3") or head[:2] in {b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"}
    if mime in {"audio/wav", "audio/x-wav"}:
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if mime == "audio/ogg":
        return head.startswith(b"OggS")
    if mime == "audio/webm":
        return head.startswith(b"\x1aE\xdf\xa3")
    return False



def _job_summary(db: Session, project: Project) -> dict:
    job = db.scalar(select(ProductionJob).where(ProductionJob.project_id == project.id))
    steps = []
    if job:
        steps = list(
            db.scalars(
                select(WorkflowStep)
                .where(WorkflowStep.job_id == job.id)
                .order_by(WorkflowStep.order_index)
            )
        )
    completed = len([s for s in steps if s.status == "completed"])
    return {
        "id": project.id,
        "title": project.title,
        "idea": project.idea[:220],
        "status": project.status,
        "language": project.language,
        "content_type": project.content_type,
        "aspect_ratio": project.aspect_ratio,
        "target_duration_seconds": project.target_duration_seconds,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "job_status": job.status if job else None,
        "current_stage": job.current_stage if job else None,
        "stages_completed": completed,
        "stages_total": len(STAGES),
    }


@router.get("")
def list_projects(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    stmt = select(Project)
    if user.role != "admin":
        stmt = stmt.where(Project.owner_id == user.id)
    projects = list(
        db.scalars(stmt.order_by(Project.updated_at.desc()).limit(limit).offset(offset))
    )
    return [_job_summary(db, project) for project in projects]


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Project:
    if payload.aspect_ratio not in {"16:9", "9:16", "1:1"}:
        raise HTTPException(status_code=422, detail="aspect_ratio 16:9, 9:16 yoki 1:1 bo'lishi kerak")
    project = Project(
        owner_id=user.id,
        title=payload.title.strip(),
        idea=payload.idea.strip(),
        language=payload.language,
        content_type=payload.content_type,
        aspect_ratio=payload.aspect_ratio,
        target_duration_seconds=payload.target_duration_seconds,
        status="draft",
    )
    db.add(project)
    db.flush()
    ensure_job(db, project)
    audit(db, user_id=user.id, action="project.create", target=project.id, detail={"title": project.title})
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=WorkflowOut)
def get_project_workflow(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> dict:
    return build_workflow(db, project)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Project:
    data = payload.model_dump(exclude_none=True)
    if "aspect_ratio" in data and data["aspect_ratio"] not in {"16:9", "9:16", "1:1"}:
        raise HTTPException(status_code=422, detail="Noto'g'ri aspect_ratio")
    for key, value in data.items():
        setattr(project, key, value.strip() if isinstance(value, str) else value)
    audit(db, user_id=user.id, action="project.update", target=project.id, detail={"fields": list(data)})
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    job = db.scalar(select(ProductionJob).where(ProductionJob.project_id == project.id))
    if job:
        db.execute(delete(WorkflowStep).where(WorkflowStep.job_id == job.id))
        db.execute(delete(ProductionJob).where(ProductionJob.id == job.id))
    for model in (
        Scene,
        Shot,
        Character,
        Script,
        Storyboard,
        Timeline,
        Asset,
        RenderJob,
        Approval,
        Notification,
        ProjectVersion,
    ):
        db.execute(delete(model).where(model.project_id == project.id))
    audit(db, user_id=user.id, action="project.delete", target=project.id, detail={"title": project.title})
    db.delete(project)
    db.commit()


@router.post("/{project_id}/start", response_model=JobOut)
async def start(
    restart: bool = Query(default=False),
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductionJob:
    try:
        job = start_project(db, project, restart=restart)
    except ActiveJobError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    audit(db, user_id=user.id, action="workflow.start", target=project.id, detail={"restart": restart})
    db.commit()
    return job


@router.post("/{project_id}/pause", response_model=JobOut)
def pause(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductionJob:
    job = request_pause(db, project)
    audit(db, user_id=user.id, action="workflow.pause", target=project.id)
    db.commit()
    return job


@router.post("/{project_id}/resume", response_model=JobOut)
async def resume(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductionJob:
    try:
        job = resume_job(db, project)
    except ActiveJobError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    audit(db, user_id=user.id, action="workflow.resume", target=project.id)
    db.commit()
    return job


@router.post("/{project_id}/cancel", response_model=JobOut)
def cancel(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductionJob:
    job = request_cancel(db, project)
    audit(db, user_id=user.id, action="workflow.cancel", target=project.id)
    db.commit()
    return job


@router.post("/{project_id}/steps/{stage}/retry", response_model=WorkflowOut)
async def retry_stage(
    stage: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    keys = [key for key, _ in STAGES]
    if stage not in keys:
        raise HTTPException(status_code=404, detail="Bosqich topilmadi")
    job = db.scalar(select(ProductionJob).where(ProductionJob.project_id == project.id))
    if not job:
        raise HTTPException(status_code=409, detail="Ish oqimi hali yaratilmagan")
    if job.status in {"running", "queued"}:
        raise HTTPException(status_code=409, detail="Avval ish oqimini to'xtating")
    from_index = keys.index(stage)
    steps = list(db.scalars(select(WorkflowStep).where(WorkflowStep.job_id == job.id)))
    for step in steps:
        if step.order_index >= from_index:
            step.status = "pending"
            step.error = None
            step.output_json = None
            step.mode = None
            step.provider = None
            step.model = None
            step.started_at = None
            step.finished_at = None
    job.status = "queued"
    job.message = None
    job.error = None
    project.status = "queued"
    notify(
        db,
        user_id=user.id,
        project_id=project.id,
        message=f"{STAGE_LABELS[stage]} va undan keyingi bosqichlar qayta navbatga qo'yildi.",
        level="info",
    )
    audit(db, user_id=user.id, action="workflow.retry", target=project.id, detail={"stage": stage})
    db.commit()
    resume_job(db, project)
    return build_workflow(db, project)


@router.get("/{project_id}/artifacts")
def artifacts(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> dict:
    scenes = list(db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.index)))
    shots = list(db.scalars(select(Shot).where(Shot.project_id == project.id).order_by(Shot.index)))
    characters = list(db.scalars(select(Character).where(Character.project_id == project.id)))
    script = db.scalar(
        select(Script).where(Script.project_id == project.id).order_by(Script.version.desc())
    )
    storyboard = db.scalar(
        select(Storyboard).where(Storyboard.project_id == project.id).order_by(Storyboard.version.desc())
    )
    timeline = db.scalar(
        select(Timeline).where(Timeline.project_id == project.id).order_by(Timeline.version.desc())
    )
    assets = list(
        db.scalars(select(Asset).where(Asset.project_id == project.id).order_by(Asset.created_at.desc()))
    )

    def loads(value: str | None) -> dict | None:
        if not value:
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None

    return {
        "scenes": [
            {
                "id": s.id,
                "index": s.index,
                "title": s.title,
                "description": s.description,
                "narration": s.narration,
                "dialogue": s.dialogue,
                "duration_seconds": s.duration_seconds,
            }
            for s in scenes
        ],
        "shots": [
            {
                "id": s.id,
                "index": s.index,
                "scene_id": s.scene_id,
                "description": s.description,
                "camera": loads(s.camera_json) or {},
                "duration_seconds": s.duration_seconds,
                "status": s.status,
            }
            for s in shots
        ],
        "characters": [
            {
                "id": c.id,
                "name": c.name,
                "description": c.description,
                "appearance": c.appearance,
                "continuity_notes": c.continuity_notes,
            }
            for c in characters
        ],
        "script": loads(script.content_json) if script else None,
        "storyboard": loads(storyboard.content_json) if storyboard else None,
        "timeline": loads(timeline.content_json) if timeline else None,
        "assets": [
            {
                "id": a.id,
                "kind": a.kind,
                "name": a.name,
                "uri": a.uri,
                "mime": a.mime,
                "size_bytes": a.size_bytes,
                "mode": a.mode,
                "status": a.status,
            }
            for a in assets
        ],
    }


@router.get("/{project_id}/steps/{stage}")
def stage_output(
    stage: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> dict:
    job = db.scalar(select(ProductionJob).where(ProductionJob.project_id == project.id))
    if not job:
        raise HTTPException(status_code=404, detail="Ish oqimi topilmadi")
    step = db.scalar(
        select(WorkflowStep).where(WorkflowStep.job_id == job.id, WorkflowStep.stage == stage)
    )
    if not step:
        raise HTTPException(status_code=404, detail="Bosqich topilmadi")
    output = None
    if step.output_json:
        try:
            output = json.loads(step.output_json)
        except json.JSONDecodeError:
            output = None
    return {
        "stage": step.stage,
        "label": STAGE_LABELS.get(step.stage, step.stage),
        "status": step.status,
        "mode": step.mode,
        "provider": step.provider,
        "model": step.model,
        "attempts": step.attempts,
        "error": step.error,
        "output": output,
    }


@router.post("/{project_id}/assets", status_code=201)
async def upload_asset(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    kind: str = Form(...),
    file: UploadFile = File(...),
) -> dict:
    """Store a user-provided media file after size, MIME and signature validation."""
    if kind not in UPLOAD_MIME:
        raise HTTPException(status_code=422, detail="kind image, video yoki audio bo'lishi kerak")
    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in UPLOAD_MIME[kind]:
        allowed = ", ".join(sorted(UPLOAD_MIME[kind]))
        raise HTTPException(status_code=415, detail=f"Bu turdagi fayl qabul qilinmaydi. Ruxsat: {allowed}")

    data = await file.read(settings.max_upload_bytes + 1)
    if not data:
        raise HTTPException(status_code=422, detail="Bo'sh fayl yuklab bo'lmaydi")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Fayl hajmi {settings.max_upload_bytes // (1024 * 1024)} MB dan oshmasligi kerak",
        )
    if not _signature_ok(mime, data[:16]):
        raise HTTPException(status_code=415, detail="Fayl tarkibi uning MIME turiga mos emas")

    original = safe_filename(file.filename or f"{kind}-upload")
    storage = LocalStorage()
    uri, _path = storage.save_bytes(
        project.id, f"upload-{uuid.uuid4().hex[:8]}-{original}", data
    )
    asset = Asset(
        project_id=project.id,
        kind=kind,
        name=original,
        uri=uri,
        mime=mime,
        size_bytes=len(data),
        status="ready",
        mode="user_upload",
        meta_json=json.dumps({"original_name": file.filename or original}),
    )
    db.add(asset)
    db.flush()
    audit(
        db,
        user_id=user.id,
        action="asset.upload",
        target=asset.id,
        detail={"project_id": project.id, "kind": kind, "size": len(data)},
    )
    notify(
        db,
        user_id=user.id,
        project_id=project.id,
        message=f"Yangi {kind} fayl yuklandi: {original}",
        level="info",
    )
    db.commit()
    db.refresh(asset)
    return {
        "id": asset.id,
        "kind": asset.kind,
        "name": asset.name,
        "uri": asset.uri,
        "mime": asset.mime,
        "size_bytes": asset.size_bytes,
        "mode": asset.mode,
        "status": asset.status,
    }


@router.patch("/{project_id}/timeline")
def update_timeline(
    payload: TimelineUpdateIn,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Persist a manually edited clip order and durations as a new timeline version."""
    aspect = payload.aspect_ratio or project.aspect_ratio
    if aspect not in {"16:9", "9:16", "1:1"}:
        raise HTTPException(status_code=422, detail="aspect_ratio 16:9, 9:16 yoki 1:1 bo'lishi kerak")

    shots = {
        shot.index: shot
        for shot in db.scalars(select(Shot).where(Shot.project_id == project.id))
    }
    seen: set[int] = set()
    clips: list[dict] = []
    for clip in payload.clips:
        if clip.shot_index in seen:
            raise HTTPException(status_code=422, detail="Bir kadr timeline'da faqat bir marta bo'lishi mumkin")
        seen.add(clip.shot_index)
        shot = shots.get(clip.shot_index)
        if shot is None:
            raise HTTPException(status_code=422, detail=f"Kadr topilmadi: {clip.shot_index}")
        shot.duration_seconds = round(clip.duration_seconds, 2)
        clips.append(
            {
                "shot_index": clip.shot_index,
                "duration_seconds": round(clip.duration_seconds, 2),
                "scene_id": clip.scene_id or shot.scene_id,
            }
        )

    version = (
        db.scalar(select(func.max(Timeline.version)).where(Timeline.project_id == project.id)) or 0
    ) + 1
    content = {
        "aspect_ratio": aspect,
        "clips": clips,
        "manual": True,
        "updated_at": iso(utcnow()),
        "note": payload.note
        or "Qo'lda tahrirlangan timeline rejasi. Video fayllar hali generatsiya qilinmagan.",
    }
    db.add(
        Timeline(
            project_id=project.id,
            version=version,
            content_json=json.dumps(content, ensure_ascii=False),
        )
    )
    audit(
        db,
        user_id=user.id,
        action="timeline.update",
        target=project.id,
        detail={"version": version, "clips": len(clips)},
    )
    notify(
        db,
        user_id=user.id,
        project_id=project.id,
        message=f"Timeline v{version} qo'lda yangilandi ({len(clips)} klip).",
        level="info",
    )
    db.commit()
    return content


@router.get("/{project_id}/export")
def export_manifest(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Download a truthful JSON production manifest. It never claims a rendered video."""
    workflow = build_workflow(db, project)
    artifacts_payload = artifacts(project=project, db=db)
    video_ready = [
        asset
        for asset in artifacts_payload["assets"]
        if asset["kind"] == "video" and asset["status"] == "ready"
    ]
    final_step = next(
        (step for step in workflow["steps"] if step.stage == "FINAL_EXPORT"), None
    )
    final_done = bool(final_step and final_step.status == "completed")
    payload = {
        "format": "uzvision.project_manifest.v1",
        "exported_at": iso(utcnow()),
        "project": {
            "id": project.id,
            "title": project.title,
            "idea": project.idea,
            "language": project.language,
            "content_type": project.content_type,
            "aspect_ratio": project.aspect_ratio,
            "target_duration_seconds": project.target_duration_seconds,
            "status": project.status,
            "created_at": iso(project.created_at),
            "updated_at": iso(project.updated_at),
        },
        "workflow": [
            {
                "stage": step.stage,
                "status": step.status,
                "mode": step.mode,
                "provider": step.provider,
                "model": step.model,
                "attempts": step.attempts,
                "error": step.error,
            }
            for step in workflow["steps"]
        ],
        "artifacts": artifacts_payload,
        "render_ready": bool(video_ready),
        "final_export_completed": final_done,
        "policy": settings.policy_snapshot,
        "note": (
            "Yakuniy deterministik montaj tayyor (final.mp4). Bu AI video generatsiyasi emas; "
            "manifest faqat metama'lumot va media havolalarini saqlaydi."
            if final_done and video_ready
            else "Bu fayl loyiha manifesti, tayyor video emas. render_ready=true bo'lsa ham "
            "video eksport bosqichi alohida bajarilishi kerak."
        ),
    }
    filename = f"{safe_filename(project.title)}-manifest.json"
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )



@router.get("/{project_id}/versions")
def versions(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = list(
        db.scalars(
            select(ProjectVersion)
            .where(ProjectVersion.project_id == project.id)
            .order_by(ProjectVersion.version.desc())
            .limit(50)
        )
    )
    return [
        {
            "version": row.version,
            "created_at": row.created_at,
            "snapshot": json.loads(row.snapshot_json) if row.snapshot_json else None,
        }
        for row in rows
    ]


@router.get("/{project_id}/approvals", response_model=list[ApprovalOut])
def list_approvals(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> list[Approval]:
    return list(
        db.scalars(
            select(Approval).where(Approval.project_id == project.id).order_by(Approval.created_at.desc())
        )
    )


@router.post("/{project_id}/approvals", response_model=ApprovalOut, status_code=201)
def create_approval(
    payload: ApprovalCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Approval:
    approval = Approval(
        project_id=project.id,
        requested_by=user.id,
        scope=payload.scope,
        amount_usd=payload.amount_usd,
        note=payload.note,
        status="pending",
    )
    db.add(approval)
    notify(
        db,
        user_id=user.id,
        project_id=project.id,
        message=(
            "Pullik xizmat uchun tasdiq so'rovi yaratildi. Bu avtomatik ruxsat emas; "
            "administrator tasdig'isiz hech qanday pullik API chaqirilmaydi."
        ),
        level="warning",
    )
    audit(
        db,
        user_id=user.id,
        action="approval.request",
        target=project.id,
        detail={"scope": payload.scope, "amount_usd": payload.amount_usd},
    )
    db.commit()
    db.refresh(approval)
    return approval


@router.get("/{project_id}/events")
async def project_events(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    project_id = project.id

    async def stream() -> AsyncIterator[str]:
        started = time.monotonic()
        while time.monotonic() - started < 900:
            session = SessionLocal()
            try:
                fresh = session.get(Project, project_id)
                if not fresh:
                    yield 'event: error\ndata: {"detail":"Loyiha o\'chirilgan"}\n\n'
                    return
                job = session.scalar(
                    select(ProductionJob).where(ProductionJob.project_id == project_id)
                )
                steps = []
                if job:
                    steps = list(
                        session.scalars(
                            select(WorkflowStep)
                            .where(WorkflowStep.job_id == job.id)
                            .order_by(WorkflowStep.order_index)
                        )
                    )
                payload = {
                    "project_status": fresh.status,
                    "job_status": job.status if job else None,
                    "current_stage": job.current_stage if job else None,
                    "message": job.message if job else None,
                    "error": job.error if job else None,
                    "server_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "steps": [
                        {
                            "stage": s.stage,
                            "status": s.status,
                            "mode": s.mode,
                            "provider": s.provider,
                            "model": s.model,
                            "attempts": s.attempts,
                            "error": s.error,
                        }
                        for s in steps
                    ],
                }
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if job and job.status in TERMINAL:
                    return
            finally:
                session.close()
            yield ": heartbeat\n\n"
            await asyncio.sleep(1.5)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{project_id}/notifications", response_model=list[NotificationOut])
def project_notifications(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.project_id == project.id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        )
    )
