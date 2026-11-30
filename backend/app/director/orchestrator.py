"""Durable autonomous production workflow.

The Supreme Director is implemented as a persistent stage graph. Every stage is
independently restartable, stores its own output and never repeats a completed
expensive operation. Progress survives process restarts because state lives in
the database, not in memory.
"""

from __future__ import annotations

import asyncio
import json
import logging
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal
from ..media_tools import (
    build_motion_clip,
    concat_clips,
    ffmpeg_available,
    make_silence,
    mux_audio,
    probe_duration,
    resolution_for,
)
from ..models import (
    AgentRun,
    Asset,
    Character,
    Notification,
    ProductionJob,
    Project,
    ProjectVersion,
    Scene,
    Script,
    Shot,
    Storyboard,
    Timeline,
    WorkflowStep,
)
from ..policy import can_retry, classify_provider_error
from ..providers import ProviderError, ProviderRouter
from ..providers import offline
from ..providers.base import extract_json
from ..services import LocalStorage, iso, notify, utcnow
from . import media_planner
from .prompts import build_prompt

logger = logging.getLogger("uzvision.director")

STAGES: list[tuple[str, str]] = [
    ("BRIEF_ANALYSIS", "supreme_director"),
    ("SCRIPT_GENERATION", "script_writer"),
    ("STORYBOARD_GENERATION", "storyboard"),
    ("CHARACTER_DESIGN", "character"),
    ("SHOT_PLANNING", "camera"),
    ("IMAGE_GENERATION", "image_generation"),
    ("VIDEO_GENERATION", "video_generation"),
    ("AUDIO_GENERATION", "audio"),
    ("VIDEO_EDITING", "editor"),
    ("QUALITY_CONTROL", "quality_control"),
    ("FINAL_EXPORT", "editor"),
]

STAGE_LABELS = {
    "BRIEF_ANALYSIS": "Kreativ brif",
    "SCRIPT_GENERATION": "Ssenariy",
    "STORYBOARD_GENERATION": "Storyboard",
    "CHARACTER_DESIGN": "Personajlar",
    "SHOT_PLANNING": "Kadr rejasi",
    "IMAGE_GENERATION": "Rasm generatsiyasi",
    "VIDEO_GENERATION": "Video generatsiyasi",
    "AUDIO_GENERATION": "Audio",
    "VIDEO_EDITING": "Montaj",
    "QUALITY_CONTROL": "Sifat nazorati",
    "FINAL_EXPORT": "Yakuniy eksport",
}

_TTS_VOICES = {
    "uz": "uz-UZ-SardorNeural",
    "ru": "ru-RU-DmitryNeural",
    "en": "en-US-GuyNeural",
    "tr": "tr-TR-AhmetNeural",
    "kk": "kk-KZ-DauletNeural",
}


def _tts_voice(language: str | None) -> str:
    return _TTS_VOICES.get((language or "uz").lower(), "en-US-GuyNeural")


ACTIVE_STATUSES = {"queued", "running"}
TERMINAL_STATUSES = {"completed", "failed", "cancelled"}
AI_STAGES = {"BRIEF_ANALYSIS", "SCRIPT_GENERATION", "STORYBOARD_GENERATION", "CHARACTER_DESIGN"}

_tasks: dict[str, asyncio.Task] = {}


class ActiveJobError(RuntimeError):
    pass


class BlockedStage(Exception):
    def __init__(self, reason: str, status: str = "waiting_for_free_quota") -> None:
        super().__init__(reason)
        self.reason = reason
        self.status = status


@dataclass
class StageOutcome:
    output: dict
    mode: str
    provider: str | None
    model: str | None
    agent_key: str


def ensure_job(db: Session, project: Project) -> ProductionJob:
    job = db.scalar(select(ProductionJob).where(ProductionJob.project_id == project.id))
    if job:
        return job
    job = ProductionJob(project_id=project.id, status="idle")
    db.add(job)
    db.flush()
    for index, (stage, _agent) in enumerate(STAGES):
        db.add(
            WorkflowStep(
                job_id=job.id,
                project_id=project.id,
                stage=stage,
                order_index=index,
                status="pending",
            )
        )
    db.commit()
    db.refresh(job)
    return job


def _reset_workflow(db: Session, project: Project, job: ProductionJob) -> None:
    steps = list(db.scalars(select(WorkflowStep).where(WorkflowStep.job_id == job.id)))
    for step in steps:
        step.status = "pending"
        step.mode = None
        step.provider = None
        step.model = None
        step.output_json = None
        step.error = None
        step.attempts = 0
        step.started_at = None
        step.finished_at = None
    for model in (Scene, Shot, Character, Script, Storyboard, Timeline):
        db.execute(delete(model).where(model.project_id == project.id))


def start_project(db: Session, project: Project, *, restart: bool = False) -> ProductionJob:
    job = ensure_job(db, project)
    if job.status in ACTIVE_STATUSES:
        raise ActiveJobError("Loyiha allaqachon navbatda yoki ishlamoqda")
    if job.status == "completed" and not restart:
        return job
    if restart:
        _reset_workflow(db, project, job)
    job.status = "queued"
    job.current_stage = None
    job.error = None
    job.message = None
    job.cancel_requested = False
    project.status = "queued"
    db.commit()
    schedule_job(job.id)
    return job


def schedule_job(job_id: str) -> None:
    existing = _tasks.get(job_id)
    if existing and not existing.done():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.warning("schedule_job called without a running event loop")
        return
    task = loop.create_task(run_job(job_id))
    _tasks[job_id] = task
    task.add_done_callback(lambda _t: _tasks.pop(job_id, None))


def request_pause(db: Session, project: Project) -> ProductionJob:
    job = ensure_job(db, project)
    if job.status in ACTIVE_STATUSES:
        job.status = "paused"
        job.message = "Foydalanuvchi tomonidan to'xtatildi"
        project.status = "paused"
        db.commit()
    return job


def request_cancel(db: Session, project: Project) -> ProductionJob:
    job = ensure_job(db, project)
    if job.status not in TERMINAL_STATUSES:
        job.cancel_requested = True
        job.status = "cancelled"
        job.message = "Foydalanuvchi tomonidan bekor qilindi"
        project.status = "cancelled"
        db.commit()
    return job


def resume_job(db: Session, project: Project) -> ProductionJob:
    job = ensure_job(db, project)
    if job.status in ACTIVE_STATUSES:
        raise ActiveJobError("Loyiha allaqachon ishlamoqda")
    if job.status == "completed":
        return job
    steps = list(db.scalars(select(WorkflowStep).where(WorkflowStep.job_id == job.id)))
    for step in steps:
        if step.status in {"failed", "blocked", "running"}:
            step.status = "pending"
            step.error = None
    job.status = "queued"
    job.error = None
    job.message = None
    job.cancel_requested = False
    project.status = "queued"
    db.commit()
    schedule_job(job.id)
    return job


def recoverable_job_ids() -> list[str]:
    db = SessionLocal()
    try:
        jobs = list(
            db.scalars(select(ProductionJob).where(ProductionJob.status.in_(["queued", "running"])))
        )
        for job in jobs:
            for step in db.scalars(
                select(WorkflowStep).where(WorkflowStep.job_id == job.id, WorkflowStep.status == "running")
            ):
                step.status = "pending"
        db.commit()
        return [job.id for job in jobs]
    finally:
        db.close()


def _context(db: Session, job: ProductionJob) -> dict[str, Any]:
    steps = list(db.scalars(select(WorkflowStep).where(WorkflowStep.job_id == job.id)))
    context: dict[str, Any] = {}
    for step in sorted(steps, key=lambda s: s.order_index):
        if step.output_json and step.status == "completed":
            try:
                context[step.stage] = json.loads(step.output_json)
            except json.JSONDecodeError:
                continue
    return context


def _shot_camera(shot: Shot) -> dict:
    try:
        parsed = json.loads(shot.camera_json or "{}")
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _scene_index_for_shot(db: Session, shot: Shot, scenes: list[dict]) -> int:
    if shot.scene_id:
        scene = db.get(Scene, shot.scene_id)
        if scene is not None:
            return max(int(scene.index or 0), 0)
    if scenes:
        return min(int(shot.index), len(scenes) - 1)
    return 0


def _require(data: Any, keys: list[str]) -> dict:
    if not isinstance(data, dict):
        raise ProviderError("Agent JSON obyekt qaytarmadi", error_class="invalid_response")
    for key in keys:
        if key not in data:
            raise ProviderError(f"Agent javobida '{key}' maydoni yo'q", error_class="invalid_response")
    return data


def _ensure_script_complete(
    db: Session, project: Project, context: dict[str, Any]
) -> dict[str, Any]:
    """Guarantee later stages work from a real script, not an empty one.

    If the AI returned a script whose scenes lack descriptions, the honest,
    deterministic offline script is used instead so images/video still work.
    The substituted output is clearly labelled as offline.
    """
    scenes = list(context.get("SCRIPT_GENERATION", {}).get("scenes") or [])
    if scenes and media_planner.scenes_have_content(scenes):
        return context

    logger.warning("script missing scene content; using offline template for media stages")
    replacement = offline.script(project, context.get("BRIEF_ANALYSIS", {}))
    _persist_stage(db, project, "SCRIPT_GENERATION", replacement)
    db.commit()
    steps = []
    if project.job:
        steps = list(
            db.scalars(
                select(WorkflowStep).where(
                    WorkflowStep.job_id == project.job.id,
                    WorkflowStep.stage == "SCRIPT_GENERATION",
                )
            )
        )
    for step in steps:
        step.output_json = json.dumps(replacement, ensure_ascii=False)
        step.mode = "offline_template_fallback"
        step.provider = "offline"
        step.model = "template-v1"
    db.commit()
    context["SCRIPT_GENERATION"] = replacement
    return context


def _offline_for(stage: str, project: Project, context: dict[str, Any]) -> dict:
    if stage == "BRIEF_ANALYSIS":
        return offline.brief(project)
    if stage == "SCRIPT_GENERATION":
        return offline.script(project, context.get("BRIEF_ANALYSIS", {}))
    if stage == "STORYBOARD_GENERATION":
        scenes = context.get("SCRIPT_GENERATION", {}).get("scenes", [])
        return offline.storyboard(project, scenes)
    if stage == "CHARACTER_DESIGN":
        return offline.characters(project, context.get("BRIEF_ANALYSIS", {}))
    if stage == "SHOT_PLANNING":
        scenes = context.get("SCRIPT_GENERATION", {}).get("scenes", [])
        shots = context.get("STORYBOARD_GENERATION", {}).get("shots", [])
        return offline.shot_plan(project, scenes, shots)
    raise ProviderError(f"{stage} uchun offline shablon yo'q", error_class="invalid_response")


async def _execute_stage(db: Session, project: Project, stage: str) -> StageOutcome:
    agent_key = dict(STAGES)[stage]
    context = _context(db, project.job) if project.job else {}

    if stage in AI_STAGES:
        system, prompt = build_prompt(stage, project, context)
        router = ProviderRouter(db, project.owner_id)
        result = await router.generate_text(prompt, project_id=project.id, system=system)
        if result is None:
            return StageOutcome(
                _offline_for(stage, project, context), "offline_template", "offline", "template-v1", agent_key
            )
        try:
            data = _require(extract_json(result.text), list(_required_keys(stage)))
            return StageOutcome(data, result.mode, result.provider, result.model, agent_key)
        except ProviderError as exc:
            logger.warning("invalid structured output from %s: %s", result.provider, exc)
            payload = _offline_for(stage, project, context)
            payload["note"] = (
                f"OGOHLANTIRISH: {result.provider} JSON javobi yaroqsiz bo'lgani uchun "
                "offline shablon ishlatildi. Bu real AI natijasi emas."
            )
            return StageOutcome(
                payload, "offline_template_fallback", "offline", "template-v1", agent_key
            )

    if stage == "SHOT_PLANNING":
        payload = _offline_for(stage, project, context)
        return StageOutcome(payload, "deterministic", "internal", "scheduler-v1", agent_key)

    if stage == "IMAGE_GENERATION":
        router = ProviderRouter(db, project.owner_id)
        if not router.configured_image_providers:
            raise BlockedStage(
                "Bepul rasm provayderi sozlanmagan. Rasm generatsiyasi uchun "
                "Cloudflare API token va account ID ni kiritish yoki "
                "CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID ni sozlash kerak. "
                "Hech qanday pullik xizmat avtomatik ishga tushirilmaydi."
            )
        shots = list(
            db.scalars(select(Shot).where(Shot.project_id == project.id).order_by(Shot.index))
        )
        if not shots:
            raise BlockedStage("Kadr rejasi topilmadi, rasm generatsiyasini boshlab bo'lmaydi.")

        context = _ensure_script_complete(db, project, context)
        brief = context.get("BRIEF_ANALYSIS", {})
        scenes = list(context.get("SCRIPT_GENERATION", {}).get("scenes") or [])
        characters = list(context.get("CHARACTER_DESIGN", {}).get("characters") or [])
        storyboard_shots = []
        for shot in shots:
            camera = _shot_camera(shot)
            storyboard_shots.append(
                {
                    "index": shot.index,
                    "scene_index": _scene_index_for_shot(db, shot, scenes),
                    "description": shot.description,
                    "shot_type": camera.get("shot_type"),
                    "camera": camera.get("movement"),
                }
            )
        plans = media_planner.plan_image_prompts(storyboard_shots, scenes, brief, characters)
        if not plans:
            plans = [
                {"shot_index": shot.index, "scene_index": 0, "prompt": shot.description}
                for shot in shots
            ]
        if len(plans) > settings.max_images_per_project:
            logger.info(
                "capping images at %s of %s storyboard shots",
                settings.max_images_per_project,
                len(plans),
            )
            plans = plans[: settings.max_images_per_project]

        db.execute(delete(Asset).where(Asset.project_id == project.id, Asset.kind == "image"))
        for shot in shots:
            shot.status = "planned"
        db.flush()

        storage = LocalStorage()
        output_assets: list[dict] = []
        last_provider: str | None = None
        last_model: str | None = None
        used_images: list[int] = []
        for plan in plans:
            shot_index = plan["shot_index"]
            result = await router.generate_image(plan["prompt"], project_id=project.id)
            if result is None:
                if not output_assets:
                    raise BlockedStage(
                        "Bepul rasm provayderi javob bermadi (kvota yoki vaqtinchalik xatolik). "
                        "Vazifa to'xtatildi, progress saqlandi."
                    )
                logger.warning("image generation stopped early at shot %s", shot_index)
                break
            last_provider, last_model = result.provider, result.model
            uri, _path = storage.save_bytes(
                project.id, f"shot-{shot_index:03d}.jpg", result.data
            )
            asset = Asset(
                project_id=project.id,
                kind="image",
                name=f"shot-{shot_index:03d}.jpg",
                uri=uri,
                mime=result.mime,
                size_bytes=len(result.data),
                status="ready",
                mode=result.mode,
                meta_json=json.dumps(
                    {
                        "shot_index": shot_index,
                        "scene_index": plan.get("scene_index"),
                        "provider": result.provider,
                        "prompt": plan["prompt"],
                    },
                    ensure_ascii=False,
                ),
            )
            db.add(asset)
            db.flush()
            for shot in shots:
                if shot.index == shot_index:
                    shot.status = "image_ready"
            used_images.append(shot_index)
            output_assets.append(
                {
                    "shot_index": shot_index,
                    "scene_index": plan.get("scene_index"),
                    "asset_id": asset.id,
                    "uri": uri,
                    "mode": result.mode,
                }
            )
        db.commit()
        return StageOutcome(
            {
                "assets": output_assets,
                "shot_indexes": used_images,
                "planned_shots": len(plans),
                "storyboard_shots": len(shots),
                "provider": last_provider,
                "model": last_model,
            },
            "real_free_api",
            last_provider,
            last_model,
            agent_key,
        )

    if stage == "VIDEO_GENERATION":
        storage = LocalStorage()
        shots = list(
            db.scalars(select(Shot).where(Shot.project_id == project.id).order_by(Shot.index))
        )
        if not shots:
            raise BlockedStage("Kadr rejasi yo'q, video yig'ib bo'lmaydi.")
        images = list(
            db.scalars(
                select(Asset)
                .where(
                    Asset.project_id == project.id,
                    Asset.kind == "image",
                    Asset.status == "ready",
                )
                .order_by(Asset.created_at)
            )
        )
        if not images:
            raise BlockedStage(
                "Hozircha tayyor rasm yo'q. UZ Vision AI soxta video yaratmaydi; "
                "rasm generatsiyasi yakunlangach rasmlardan deterministik video yig'iladi."
            )
        if not ffmpeg_available():
            raise BlockedStage(
                "Serverda ffmpeg topilmadi. Deterministik video yig'ish uchun ffmpeg kerak."
            )
        width, height = resolution_for(project.aspect_ratio)

        by_shot: dict[int, Asset] = {}
        for image in images:
            try:
                meta = json.loads(image.meta_json or "{}")
            except json.JSONDecodeError:
                meta = {}
            index = meta.get("shot_index")
            if isinstance(index, int):
                by_shot.setdefault(index, image)
        ordered_images = [
            by_shot[shot.index] for shot in shots if shot.index in by_shot
        ] or list(images)

        audio_meta: dict = {}
        audio = db.scalar(
            select(Asset)
            .where(Asset.project_id == project.id, Asset.kind == "audio")
            .order_by(Asset.created_at.desc())
        )
        if audio:
            try:
                audio_meta = json.loads(audio.meta_json or "{}")
            except json.JSONDecodeError:
                audio_meta = {}
        segment_durations = list(audio_meta.get("segments") or [])

        if len(segment_durations) == len(ordered_images):
            durations = [max(float(value), 1.0) for value in segment_durations]
            source = "audio"
        else:
            per_image = max(float(project.target_duration_seconds or 30) / len(ordered_images), 1.5)
            per_image = min(per_image, 9.0)
            durations = [per_image] * len(ordered_images)
            source = "target"

        with tempfile.TemporaryDirectory(prefix="uzvision-video-") as tmp:
            workdir = Path(tmp)
            clip_paths = media_planner.build_scene_clips(
                [storage.path_for(image.uri) for image in ordered_images],
                durations,
                workdir,
                width,
                height,
            )
            silent_path = workdir / "motion-cut.mp4"
            duration_total = media_planner.crossfade_concat(clip_paths, silent_path)
            data = silent_path.read_bytes()

        uri, _path = storage.save_bytes(project.id, "motion-cut.mp4", data)
        asset = Asset(
            project_id=project.id,
            kind="video",
            name="motion-cut.mp4",
            uri=uri,
            mime="video/mp4",
            size_bytes=len(data),
            status="ready",
            mode="deterministic",
            meta_json=json.dumps(
                {
                    "stage": "VIDEO_GENERATION",
                    "provider": "internal_ffmpeg",
                    "model": "kenburns-v1",
                    "ai_video": False,
                    "duration_seconds": duration_total,
                    "duration_source": source,
                    "scene_durations": [round(value, 2) for value in durations],
                    "note": "AI video emas: mavjud AI rasmlardan deterministik harakatli video.",
                },
                ensure_ascii=False,
            ),
        )
        db.add(asset)
        db.commit()
        return StageOutcome(
            {
                "asset_id": asset.id,
                "uri": uri,
                "duration_seconds": duration_total,
                "shots": len(clip_paths),
                "duration_source": source,
                "provider": "internal_ffmpeg",
                "model": "kenburns-v1",
                "note": "AI video generatsiyasi emas: rasmlardan deterministik Ken Burns video.",
            },
            "deterministic",
            "internal_ffmpeg",
            "kenburns-v1",
            agent_key,
        )

    if stage == "AUDIO_GENERATION":
        storage = LocalStorage()
        context = _ensure_script_complete(db, project, context)
        scenes = list(
            db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.index))
        )
        scene_dicts = [
            {
                "narration": scene.narration or "",
                "description": scene.description or "",
            }
            for scene in scenes
        ]
        segments = media_planner.plan_narration(scene_dicts, project)
        narration = media_planner.join_narration(segments)
        if not narration:
            narration = f"{project.title}. {project.idea}".strip()[:1200]
            segments = [{"scene_index": 0, "text": narration, "chars": len(narration)}]

        shots = list(
            db.scalars(select(Shot).where(Shot.project_id == project.id).order_by(Shot.index))
        )
        total = sum(max(1.5, min(float(shot.duration_seconds or 3.0), 8.0)) for shot in shots)
        if total <= 0:
            total = float(project.target_duration_seconds or 30)
        voice = _tts_voice(project.language)
        mode, provider, model = "deterministic", "internal_ffmpeg", "silence"
        with tempfile.TemporaryDirectory(prefix="uzvision-audio-") as tmp:
            audio_path = Path(tmp) / "narration.mp3"
            produced = False
            try:
                import edge_tts

                communicate = edge_tts.Communicate(narration[:4000], voice)
                await asyncio.wait_for(
                    communicate.save(str(audio_path)),
                    timeout=max(settings.provider_timeout_seconds * 2, 60.0),
                )
                produced = audio_path.exists() and audio_path.stat().st_size > 1200
                if produced:
                    mode, provider, model = "free_tts", "edge_tts", voice
            except Exception as exc:  # noqa: BLE001 - optional free TTS
                logger.warning("edge-tts failed (%s), falling back to silence", exc)
            if not produced:
                if not ffmpeg_available():
                    raise BlockedStage(
                        "Ovoz sintezi muvaffaqiyatsiz va serverda ffmpeg yo'q. "
                        "Audio bosqichi to'xtatildi."
                    )
                make_silence(audio_path, total)
            data = audio_path.read_bytes()
            duration = probe_duration(audio_path)

        segment_plan = media_planner.allocate_scene_durations(segments, duration or total)
        uri, _path = storage.save_bytes(project.id, "narration.mp3", data)
        asset = Asset(
            project_id=project.id,
            kind="audio",
            name="narration.mp3",
            uri=uri,
            mime="audio/mpeg",
            size_bytes=len(data),
            status="ready",
            mode=mode,
            meta_json=json.dumps(
                {
                    "stage": "AUDIO_GENERATION",
                    "provider": provider,
                    "model": model,
                    "duration_seconds": duration,
                    "voice": voice,
                    "segments": segment_plan,
                    "narration_chars": len(narration),
                    "note": (
                        "Bepul edge-tts ovoz sintezi."
                        if mode == "free_tts"
                        else "Narratsiya matni saqlandi; audio jim (deterministik)."
                    ),
                },
                ensure_ascii=False,
            ),
        )
        db.add(asset)
        db.commit()
        return StageOutcome(
            {
                "asset_id": asset.id,
                "uri": uri,
                "duration_seconds": duration,
                "provider": provider,
                "model": model,
                "narration_chars": len(narration),
                "segments": segment_plan,
            },
            mode,
            provider,
            model,
            agent_key,
        )

    if stage == "VIDEO_EDITING":
        storage = LocalStorage()
        video = db.scalar(
            select(Asset)
            .where(
                Asset.project_id == project.id,
                Asset.kind == "video",
                Asset.status == "ready",
            )
            .order_by(Asset.created_at.desc())
        )
        if not video:
            raise BlockedStage("Montaj uchun tayyor video topilmadi.")
        audio = db.scalar(
            select(Asset)
            .where(
                Asset.project_id == project.id,
                Asset.kind == "audio",
                Asset.status == "ready",
            )
            .order_by(Asset.created_at.desc())
        )
        if not ffmpeg_available():
            raise BlockedStage("Montaj uchun serverda ffmpeg kerak.")
        with tempfile.TemporaryDirectory(prefix="uzvision-edit-") as tmp:
            final_path = Path(tmp) / "final.mp4"
            video_path = storage.path_for(video.uri)
            audio_path = storage.path_for(audio.uri) if audio else None
            if audio_path and audio_path.exists():
                duration = media_planner.fit_video_to_audio(video_path, audio_path, final_path)
            else:
                final_path.write_bytes(video_path.read_bytes())
                duration = probe_duration(final_path)
            data = final_path.read_bytes()

        uri, _path = storage.save_bytes(project.id, "final.mp4", data)
        asset = Asset(
            project_id=project.id,
            kind="video",
            name="final.mp4",
            uri=uri,
            mime="video/mp4",
            size_bytes=len(data),
            status="ready",
            mode="deterministic",
            meta_json=json.dumps(
                {
                    "stage": "VIDEO_EDITING",
                    "provider": "internal_ffmpeg",
                    "model": "mux-v1",
                    "duration_seconds": duration,
                    "video_source": video.uri,
                    "audio_source": audio.uri if audio else None,
                    "ai_video": False,
                },
                ensure_ascii=False,
            ),
        )
        db.add(asset)
        db.commit()
        return StageOutcome(
            {
                "asset_id": asset.id,
                "uri": uri,
                "duration_seconds": duration,
                "video_source": video.uri,
                "audio_source": audio.uri if audio else None,
                "note": "Yakuniy fayl deterministik montaj natijasi, AI video emas.",
            },
            "deterministic",
            "internal_ffmpeg",
            "mux-v1",
            agent_key,
        )

    if stage == "QUALITY_CONTROL":
        storage = LocalStorage()
        video = db.scalar(
            select(Asset)
            .where(
                Asset.project_id == project.id,
                Asset.kind == "video",
                Asset.status == "ready",
            )
            .order_by(Asset.created_at.desc())
        )
        if not video:
            raise BlockedStage("Sifat nazorati uchun yakuniy video topilmadi.")
        duration = probe_duration(storage.path_for(video.uri))
        if duration <= 0.5:
            raise ProviderError(
                "Yakuniy video davomiyligi nolga teng yoki fayl buzilgan.",
                error_class="invalid_response",
            )
        checks = {
            "asset_exists": storage.path_for(video.uri).exists(),
            "size_bytes": video.size_bytes,
            "duration_seconds": duration,
            "has_video": True,
        }
        return StageOutcome(
            {"passed": True, "checks": checks, "asset_id": video.id, "uri": video.uri},
            "deterministic",
            "internal_ffmpeg",
            "qc-v1",
            agent_key,
        )

    if stage == "FINAL_EXPORT":
        storage = LocalStorage()
        video = db.scalar(
            select(Asset)
            .where(
                Asset.project_id == project.id,
                Asset.kind == "video",
                Asset.status == "ready",
            )
            .order_by(Asset.created_at.desc())
        )
        if not video:
            raise BlockedStage("Eksport uchun yakuniy video topilmadi.")
        manifest = {
            "format": "uzvision.final.v1",
            "project_id": project.id,
            "title": project.title,
            "language": project.language,
            "aspect_ratio": project.aspect_ratio,
            "video_uri": video.uri,
            "video_mode": video.mode,
            "note": "Bu deterministik montaj natijasi; AI video generatsiyasi emas.",
        }
        data = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
        manifest_uri, _path = storage.save_bytes(project.id, "final-manifest.json", data)
        return StageOutcome(
            {
                "video_uri": video.uri,
                "video_asset_id": video.id,
                "manifest_uri": manifest_uri,
                "format": "uzvision.final.v1",
                "note": manifest["note"],
            },
            "deterministic",
            "internal_export",
            "manifest-v1",
            agent_key,
        )

    raise BlockedStage(
        f"{STAGE_LABELS.get(stage, stage)} bosqichi uchun tasdiqlangan bepul provayder yo'q. "
        "Vazifa to'xtatildi va progress saqlandi."
    )


def _required_keys(stage: str) -> set[str]:
    if stage == "BRIEF_ANALYSIS":
        return {"title", "logline", "visual_style"}
    if stage == "SCRIPT_GENERATION":
        return {"scenes"}
    if stage == "STORYBOARD_GENERATION":
        return {"shots"}
    if stage == "CHARACTER_DESIGN":
        return {"characters"}
    return set()


def _persist_stage(db: Session, project: Project, stage: str, output: dict) -> None:
    if stage == "SCRIPT_GENERATION":
        db.execute(delete(Shot).where(Shot.project_id == project.id))
        db.execute(delete(Scene).where(Scene.project_id == project.id))
        scenes = output.get("scenes") or []
        for index, scene in enumerate(scenes):
            db.add(
                Scene(
                    project_id=project.id,
                    index=index,
                    title=str(scene.get("title") or f"{index + 1}-sahna")[:255],
                    description=str(scene.get("description") or ""),
                    narration=str(scene.get("narration") or ""),
                    dialogue=str(scene.get("dialogue") or ""),
                    duration_seconds=int(float(scene.get("duration_seconds") or 8)),
                )
            )
        version = (db.scalar(select(func.max(Script.version)).where(Script.project_id == project.id)) or 0) + 1
        db.add(Script(project_id=project.id, version=version, content_json=json.dumps(output, ensure_ascii=False)))

    elif stage == "STORYBOARD_GENERATION":
        db.execute(delete(Shot).where(Shot.project_id == project.id))
        scenes = list(db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.index)))
        for index, shot in enumerate(output.get("shots") or []):
            scene_index = int(shot.get("scene_index") or 0)
            scene_ref = scenes[scene_index].id if 0 <= scene_index < len(scenes) else None
            db.add(
                Shot(
                    project_id=project.id,
                    scene_id=scene_ref,
                    index=index,
                    description=str(shot.get("description") or ""),
                    camera_json=json.dumps(
                        {
                            "shot_type": shot.get("shot_type"),
                            "movement": shot.get("camera"),
                            "framing": shot.get("framing"),
                        },
                        ensure_ascii=False,
                    ),
                    duration_seconds=float(shot.get("duration_seconds") or 3.0),
                    status="planned",
                )
            )
        version = (
            db.scalar(select(func.max(Storyboard.version)).where(Storyboard.project_id == project.id)) or 0
        ) + 1
        db.add(
            Storyboard(project_id=project.id, version=version, content_json=json.dumps(output, ensure_ascii=False))
        )

    elif stage == "CHARACTER_DESIGN":
        db.execute(delete(Character).where(Character.project_id == project.id))
        for item in output.get("characters") or []:
            db.add(
                Character(
                    project_id=project.id,
                    name=str(item.get("name") or "Personaj")[:160],
                    description=str(item.get("description") or ""),
                    appearance=str(item.get("appearance") or ""),
                    continuity_notes=str(item.get("continuity_notes") or ""),
                )
            )

    elif stage == "SHOT_PLANNING":
        shots = list(db.scalars(select(Shot).where(Shot.project_id == project.id).order_by(Shot.index)))
        planned = output.get("shots") or []
        for index, shot in enumerate(shots):
            if index < len(planned):
                shot.camera_json = json.dumps(planned[index].get("camera") or {}, ensure_ascii=False)
                shot.duration_seconds = float(planned[index].get("duration_seconds") or shot.duration_seconds)
        version = (
            db.scalar(select(func.max(Timeline.version)).where(Timeline.project_id == project.id)) or 0
        ) + 1
        db.add(
            Timeline(
                project_id=project.id,
                version=version,
                content_json=json.dumps(
                    {
                        "aspect_ratio": project.aspect_ratio,
                        "clips": [
                            {
                                "shot_index": shot.index,
                                "duration_seconds": shot.duration_seconds,
                                "scene_id": shot.scene_id,
                            }
                            for shot in shots
                        ],
                        "note": "Faqat reja. Video fayllar hali generatsiya qilinmagan.",
                    },
                    ensure_ascii=False,
                ),
            )
        )

    elif stage == "BRIEF_ANALYSIS":
        # Keep the user's title authoritative, store brief as a project version below.
        pass

    db.flush()
    version_no = (
        db.scalar(select(func.max(ProjectVersion.version)).where(ProjectVersion.project_id == project.id)) or 0
    ) + 1
    db.add(
        ProjectVersion(
            project_id=project.id,
            version=version_no,
            snapshot_json=json.dumps(
                {"stage": stage, "output": output, "status": project.status}, ensure_ascii=False
            )[:60000],
        )
    )


def _notify_user(db: Session, project: Project, message: str, level: str = "info") -> None:
    notify(db, user_id=project.owner_id, project_id=project.id, message=message, level=level)


async def run_job(job_id: str) -> None:
    """Execute a job until completion, pause, block, failure or cancellation."""
    db = SessionLocal()
    try:
        job = db.get(ProductionJob, job_id)
        if not job or job.status in TERMINAL_STATUSES:
            return
        job.status = "running"
        job.error = None
        project = db.get(Project, job.project_id)
        if project:
            project.status = "running"
        db.commit()

        while True:
            db.expire_all()
            job = db.get(ProductionJob, job_id)
            if not job:
                return
            project = db.get(Project, job.project_id)
            if project is None:
                return

            if job.cancel_requested or job.status == "cancelled":
                job.status = "cancelled"
                job.message = "Bekor qilindi"
                project.status = "cancelled"
                db.commit()
                return
            if job.status == "paused":
                project.status = "paused"
                db.commit()
                return

            steps = list(
                db.scalars(
                    select(WorkflowStep)
                    .where(WorkflowStep.job_id == job.id)
                    .order_by(WorkflowStep.order_index)
                )
            )
            pending = next((s for s in steps if s.status != "completed"), None)
            if pending is None:
                job.status = "completed"
                job.current_stage = None
                job.message = "Barcha bosqichlar yakunlandi"
                project.status = "completed"
                _notify_user(db, project, "Barcha bosqichlar yakunlandi.", "success")
                db.commit()
                return
            if pending.status == "blocked":
                job.status = "waiting_for_free_quota"
                job.current_stage = pending.stage
                job.message = pending.error or "Bepul provayder kutilmoqda"
                project.status = "waiting_for_free_quota"
                db.commit()
                return

            step = pending
            blocked = False
            while True:
                step.status = "running"
                step.attempts += 1
                step.started_at = utcnow()
                job.current_stage = step.stage
                db.commit()

                run = AgentRun(
                    project_id=project.id,
                    job_id=job.id,
                    agent_key=dict(STAGES)[step.stage],
                    stage=step.stage,
                    status="running",
                    input_json=json.dumps({"idea": project.idea[:1000]}, ensure_ascii=False),
                )
                db.add(run)
                db.commit()
                started = time.monotonic()

                try:
                    outcome = await _execute_stage(db, project, step.stage)
                    elapsed = int((time.monotonic() - started) * 1000)
                    _persist_stage(db, project, step.stage, outcome.output)
                    step.status = "completed"
                    step.mode = outcome.mode
                    step.provider = outcome.provider
                    step.model = outcome.model
                    step.output_json = json.dumps(outcome.output, ensure_ascii=False)
                    step.error = None
                    step.finished_at = utcnow()
                    run.status = "completed"
                    run.mode = outcome.mode
                    run.provider = outcome.provider
                    run.model = outcome.model
                    run.output_json = json.dumps(outcome.output, ensure_ascii=False)[:20000]
                    run.latency_ms = elapsed
                    job.message = f"{STAGE_LABELS[step.stage]} yakunlandi ({outcome.mode})"
                    db.commit()
                    break
                except BlockedStage as exc:
                    elapsed = int((time.monotonic() - started) * 1000)
                    step.status = "blocked"
                    step.error = exc.reason
                    step.finished_at = utcnow()
                    job.status = exc.status
                    job.current_stage = step.stage
                    job.message = exc.reason
                    job.error = exc.reason
                    project.status = exc.status
                    run.status = "blocked"
                    run.error = exc.reason
                    run.latency_ms = elapsed
                    _notify_user(db, project, exc.reason, "warning")
                    db.commit()
                    blocked = True
                    break
                except Exception as exc:  # noqa: BLE001 - provider boundary
                    elapsed = int((time.monotonic() - started) * 1000)
                    error_class = classify_provider_error(str(exc))
                    step.error = f"{error_class}: {exc}"[:2000]
                    run.status = "failed"
                    run.error = step.error
                    run.latency_ms = elapsed
                    db.commit()
                    if can_retry(error_class, step.attempts, settings.job_max_attempts):
                        logger.warning("retrying %s (%s) attempt %s", step.stage, error_class, step.attempts)
                        await asyncio.sleep(0.4)
                        continue
                    step.status = "failed"
                    job.status = "failed"
                    job.current_stage = step.stage
                    job.error = step.error
                    job.message = "Bosqich bajarilmadi"
                    project.status = "failed"
                    _notify_user(db, project, f"{STAGE_LABELS[step.stage]} bajarilmadi: {step.error}", "error")
                    db.commit()
                    return

            if blocked:
                return
    except Exception:  # noqa: BLE001 - background boundary
        logger.exception("job %s crashed", job_id)
        try:
            job = db.get(ProductionJob, job_id)
            if job:
                job.status = "failed"
                job.error = "Ichki kutilmagan xatolik"
                db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
    finally:
        db.close()


def build_workflow(db: Session, project: Project) -> dict:
    job = db.scalar(select(ProductionJob).where(ProductionJob.project_id == project.id))
    steps = []
    notifications: list[str] = []
    if job:
        steps = list(
            db.scalars(
                select(WorkflowStep)
                .where(WorkflowStep.job_id == job.id)
                .order_by(WorkflowStep.order_index)
            )
        )
        notes = db.scalars(
            select(Notification)
            .where(Notification.project_id == project.id)
            .order_by(Notification.created_at.desc())
            .limit(5)
        )
        notifications = [note.message for note in notes]
    return {
        "project": project,
        "job": job,
        "steps": steps,
        "notifications": notifications,
        "stages": [{"key": key, "label": STAGE_LABELS[key]} for key, _ in STAGES],
        "server_time": iso(utcnow()),
    }
