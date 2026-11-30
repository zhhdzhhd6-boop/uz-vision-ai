"""Media planning helpers: cinematic image prompts, narration segmentation and
duration-aware editing.

The orchestration stage keeps its honesty contract: nothing here claims to be
real AI video. Image prompts are enriched from the script/storyboard, narration
is synthesized per scene, and the editor fits the video length to the real audio
length so the final film is not cut short.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from ..media_tools import (
    MediaError,
    build_motion_clip,
    concat_clips,
    ffmpeg_available,
    mux_audio,
    probe_duration,
    run_ffmpeg,
)

logger = logging.getLogger("uzvision.media_planner")

MAX_SCENES_PER_IMAGE = 1
CINEMATIC_SUFFIX = (
    "cinematic film still, professional color grading, natural lighting, "
    "35mm lens, high detail, no text, no watermark, no logo"
)
CONTINUITY = "consistent character identity, same clothing and color palette across shots"


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split()).strip()


def character_block(characters: list[dict]) -> str:
    parts: list[str] = []
    for character in characters[:4]:
        name = _clean(character.get("name"))
        appearance = _clean(character.get("appearance")) or _clean(character.get("description"))
        if name and appearance:
            parts.append(f"{name}: {appearance}")
        elif name:
            parts.append(name)
    if not parts:
        return ""
    return "Characters — " + "; ".join(parts) + "."


def build_image_prompt(
    shot: dict,
    scene: dict | None,
    brief: dict,
    characters: list[dict],
    fallback: str = "",
) -> str:
    """Compose one rich image prompt combining shot, scene, style and characters."""
    description = _clean(shot.get("description")) or _clean(fallback)
    scene_text = _clean((scene or {}).get("description"))
    style = _clean(brief.get("visual_style")) or "cinematic, natural lighting"
    tone = _clean(brief.get("tone"))
    camera = _clean(shot.get("camera") or (shot.get("camera") or {}).get("movement"))
    shot_type = _clean(shot.get("shot_type") or (shot.get("camera") or {}).get("shot_type"))

    pieces: list[str] = []
    if description:
        pieces.append(description)
    if scene_text and scene_text != description:
        pieces.append(f"Scene context: {scene_text}")
    if shot_type:
        pieces.append(f"{shot_type} shot")
    if camera:
        pieces.append(f"camera {camera}")
    characters_text = character_block(characters)
    if characters_text:
        pieces.append(characters_text)
    pieces.append(f"Visual style: {style}" + (f", tone: {tone}" if tone else ""))
    pieces.append(CONTINUITY)
    pieces.append(CINEMATIC_SUFFIX)
    return ". ".join(piece.rstrip(".") for piece in pieces if piece)


def plan_image_prompts(
    shots: list[dict],
    scenes: list[dict],
    brief: dict,
    characters: list[dict],
) -> list[dict]:
    """Return one prompt plan entry per storyboard shot (no artificial cap)."""
    plans: list[dict] = []
    for index, shot in enumerate(shots):
        scene_index = int(shot.get("scene_index") or 0)
        scene = scenes[scene_index] if 0 <= scene_index < len(scenes) else None
        prompt = build_image_prompt(shot, scene, brief, characters)
        if not prompt:
            prompt = CINEMATIC_SUFFIX
        plans.append(
            {
                "shot_index": int(shot.get("index", index)),
                "scene_index": scene_index,
                "prompt": prompt,
            }
        )
    return plans


def scenes_have_content(scenes: list[dict]) -> bool:
    return any(_clean(scene.get("description")) for scene in scenes)


def plan_narration(scenes: list[dict], project: Any) -> list[dict]:
    """One narration segment per scene, falling back to scene description."""
    segments: list[dict] = []
    for index, scene in enumerate(scenes):
        text = _clean(scene.get("narration")) or _clean(scene.get("description"))
        if not text:
            continue
        segments.append({"scene_index": index, "text": text, "chars": len(text)})
    if not segments:
        fallback = _clean(getattr(project, "idea", ""))
        if fallback:
            segments.append({"scene_index": 0, "text": fallback[:800], "chars": min(len(fallback), 800)})
    return segments


def join_narration(segments: list[dict]) -> str:
    return " ".join(segment["text"].strip() for segment in segments if segment.get("text")).strip()


def allocate_scene_durations(segments: list[dict], total_seconds: float) -> list[float]:
    """Distribute total audio length across scenes proportional to narration length."""
    if not segments:
        return []
    total_seconds = max(float(total_seconds), 1.0)
    weights = [max(int(segment.get("chars", 0)), 1) for segment in segments]
    weight_sum = sum(weights)
    durations = [max(total_seconds * weight / weight_sum, 1.5) for weight in weights]
    # Normalize back so the sum matches the audio length exactly.
    scale = total_seconds / sum(durations)
    return [round(duration * scale, 3) for duration in durations]


def build_scene_clips(
    image_paths: list[Path],
    durations: list[float],
    workdir: Path,
    width: int,
    height: int,
) -> list[Path]:
    """Create one Ken Burns clip per scene image using allocated durations."""
    if not ffmpeg_available():
        raise MediaError("ffmpeg mavjud emas")
    clips: list[Path] = []
    for index, (image, duration) in enumerate(zip(image_paths, durations)):
        clip = workdir / f"scene-{index:03d}.mp4"
        build_motion_clip(image, clip, max(duration, 1.0), width, height, zoom_in=index % 2 == 0)
        clips.append(clip)
    return clips


def crossfade_concat(clips: list[Path], output: Path, fade: float = 0.6) -> float:
    """Concatenate clips with crossfades; fall back to hard cuts when too short."""
    if not clips:
        raise MediaError("Kliplar yo'q")
    if len(clips) == 1:
        output.write_bytes(clips[0].read_bytes())
        return probe_duration(output)

    durations = [probe_duration(clip) for clip in clips]
    if any(duration <= fade * 2 for duration in durations):
        concat_clips([str(clip) for clip in clips], output)
        return probe_duration(output)

    args: list[str] = []
    for clip in clips:
        args += ["-i", str(clip)]
    filters: list[str] = []
    prev = "0:v"
    offset = 0.0
    for index in range(1, len(clips)):
        offset += durations[index - 1] - fade
        label = f"v{index}"
        filters.append(
            f"[{prev}][{index}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}[{label}]"
        )
        prev = label
    try:
        run_ffmpeg([*args, "-filter_complex", ";".join(filters), "-map", f"[{prev}]", "-y", str(output)])
    except MediaError:
        logger.warning("crossfade concat failed, falling back to hard cuts")
        concat_clips([str(clip) for clip in clips], output)
    return probe_duration(output)


def fit_video_to_audio(video: Path, audio: Path, output: Path) -> float:
    """Make the video span the real narration length, then mux the audio."""
    audio_duration = probe_duration(audio)
    video_duration = probe_duration(video)
    if audio_duration <= 0:
        mux_audio(video, audio, output)
        return probe_duration(output)

    temp = output.with_name(output.stem + "-fit.mp4")
    if video_duration <= 0:
        mux_audio(video, audio, output)
        return probe_duration(output)

    if video_duration >= audio_duration:
        run_ffmpeg(["-i", str(video), "-t", f"{audio_duration:.3f}", "-c", "copy", "-y", str(temp)])
        mux_audio(temp, audio, output)
    elif video_duration * 3 >= audio_duration:
        factor = audio_duration / video_duration
        run_ffmpeg(
            [
                "-i",
                str(video),
                "-filter:v",
                f"setpts={factor:.5f}*PTS",
                "-an",
                "-y",
                str(temp),
            ]
        )
        mux_audio(temp, audio, output)
    else:
        run_ffmpeg(
            [
                "-stream_loop",
                "-1",
                "-i",
                str(video),
                "-t",
                f"{audio_duration:.3f}",
                "-c",
                "copy",
                "-y",
                str(temp),
            ]
        )
        mux_audio(temp, audio, output)
    return probe_duration(output)
