"""Deterministic media assembly with ffmpeg.

Nothing in this module is AI generation. It turns already-produced images into
honest, clearly-labelled motion clips (Ken Burns style), concatenates them and
muxes narration. Every caller must label the resulting asset as `deterministic`.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger("uzvision.media")

ASPECT_SIZES: dict[str, tuple[int, int]] = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
    "4:3": (1280, 960),
    "21:9": (1680, 720),
}

DEFAULT_FPS = 25
_FFMPEG_TIMEOUT = 240


class MediaError(RuntimeError):
    """Raised when a deterministic ffmpeg operation cannot be completed."""


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def ffprobe_available() -> bool:
    return shutil.which("ffprobe") is not None


def resolution_for(aspect_ratio: str | None) -> tuple[int, int]:
    return ASPECT_SIZES.get((aspect_ratio or "16:9").strip(), ASPECT_SIZES["16:9"])


def _ffmpeg() -> str:
    binary = shutil.which("ffmpeg")
    if not binary:
        raise MediaError("ffmpeg topilmadi. Serverda ffmpeg o'rnatilishi kerak.")
    return binary


def run_ffmpeg(args: list[str]) -> None:
    """Public helper so other modules can run ffmpeg with the shared error handling."""
    _run([_ffmpeg(), *args])


def _run(args: list[str]) -> None:
    try:
        subprocess.run(
            args,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=_FFMPEG_TIMEOUT,
        )
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or b"").decode("utf-8", "replace")[-600:]
        raise MediaError(f"ffmpeg xatosi: {detail}") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaError("ffmpeg vaqti tugadi") from exc


def probe_duration(path: str | Path) -> float:
    """Return media duration in seconds, or 0.0 when unknown."""
    binary = shutil.which("ffprobe")
    if not binary or not Path(path).exists():
        return 0.0
    try:
        result = subprocess.run(
            [
                binary,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(path),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        payload = json.loads(result.stdout.decode("utf-8", "replace") or "{}")
        return round(float(payload.get("format", {}).get("duration") or 0.0), 3)
    except (subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        return 0.0


def build_motion_clip(
    image_path: str | Path,
    out_path: str | Path,
    duration: float,
    width: int,
    height: int,
    *,
    fps: int = DEFAULT_FPS,
    zoom_in: bool = True,
) -> str:
    """Create a short Ken Burns clip from a still image (no AI involved)."""
    source = Path(image_path)
    if not source.exists():
        raise MediaError(f"Rasm topilmadi: {source}")
    duration = max(1.5, min(float(duration), 12.0))
    frames = max(int(round(duration * fps)), fps)

    if zoom_in:
        zoom = "min(zoom+0.0012,1.12)"
    else:
        zoom = "max(1.12-0.0012*on,1.0)"

    overscan_w, overscan_h = width * 2, height * 2
    filters = (
        f"scale={overscan_w}:{overscan_h}:force_original_aspect_ratio=increase,"
        f"crop={overscan_w}:{overscan_h},"
        f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s={width}x{height}:fps={fps},"
        "format=yuv420p,setsar=1"
    )
    _run(
        [
            _ffmpeg(),
            "-y",
            "-loop",
            "1",
            "-i",
            str(source),
            "-t",
            f"{duration:.3f}",
            "-vf",
            filters,
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
    )
    return str(out_path)


def concat_clips(clip_paths: list[str], out_path: str | Path) -> str:
    if not clip_paths:
        raise MediaError("Birlashtirish uchun klip yo'q")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as handle:
        for clip in clip_paths:
            escaped = Path(clip).resolve().as_posix().replace("'", "'\\''")
            handle.write(f"file '{escaped}'\n")
        manifest = handle.name
    try:
        _run(
            [
                _ffmpeg(),
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                manifest,
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )
    finally:
        Path(manifest).unlink(missing_ok=True)
    return str(out_path)


def make_silence(out_path: str | Path, duration: float) -> str:
    duration = max(float(duration), 1.0)
    _run(
        [
            _ffmpeg(),
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            f"{duration:.3f}",
            "-c:a",
            "libmp3lame",
            "-q:a",
            "9",
            str(out_path),
        ]
    )
    return str(out_path)


def mux_audio(video_path: str | Path, audio_path: str | Path, out_path: str | Path) -> str:
    _run(
        [
            _ffmpeg(),
            "-y",
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-af",
            "apad",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
    )
    return str(out_path)
