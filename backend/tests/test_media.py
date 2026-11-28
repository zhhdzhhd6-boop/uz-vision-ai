from __future__ import annotations

import pytest

from app.media_tools import (
    ASPECT_SIZES,
    MediaError,
    build_motion_clip,
    concat_clips,
    ffmpeg_available,
    probe_duration,
    resolution_for,
)


def test_resolution_for_known_and_fallback():
    assert resolution_for("16:9") == ASPECT_SIZES["16:9"]
    assert resolution_for("9:16") == ASPECT_SIZES["9:16"]
    assert resolution_for("noma'lum") == ASPECT_SIZES["16:9"]
    assert resolution_for(None) == ASPECT_SIZES["16:9"]


def test_probe_missing_file_is_zero(tmp_path):
    assert probe_duration(tmp_path / "missing.mp4") == 0.0


def test_concat_requires_clips(tmp_path):
    with pytest.raises(MediaError):
        concat_clips([], tmp_path / "out.mp4")


def test_motion_clip_requires_existing_image(tmp_path):
    with pytest.raises(MediaError):
        build_motion_clip(tmp_path / "missing.jpg", tmp_path / "out.mp4", 2.0, 1280, 720)


_ONE_PX_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x00\x03\x00\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
def test_motion_clip_builds_when_ffmpeg_present(tmp_path):
    source = tmp_path / "frame.png"
    source.write_bytes(_ONE_PX_PNG)
    out = tmp_path / "clip.mp4"
    build_motion_clip(source, out, 1.5, 640, 360)
    assert out.exists() and out.stat().st_size > 0
