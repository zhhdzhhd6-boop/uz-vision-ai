from __future__ import annotations

from types import SimpleNamespace

from app.director import media_planner


def test_build_image_prompt_combines_shot_scene_style_and_characters():
    shot = {"description": "A boy runs across a dusty schoolyard", "shot_type": "wide", "camera": "tracking"}
    scene = {"description": "Early morning at a rural school"}
    brief = {"visual_style": "warm golden light", "tone": "hopeful"}
    characters = [{"name": "Aziz", "appearance": "9-year-old boy in a blue jacket"}]

    prompt = media_planner.build_image_prompt(shot, scene, brief, characters)

    assert "dusty schoolyard" in prompt
    assert "Early morning" in prompt
    assert "Aziz" in prompt
    assert "warm golden light" in prompt
    assert "no text" in prompt


def test_plan_image_prompts_creates_one_entry_per_shot():
    shots = [
        {"index": 0, "scene_index": 0, "description": "opening"},
        {"index": 1, "scene_index": 0, "description": "closing"},
    ]
    scenes = [{"description": "a classroom"}]

    plans = media_planner.plan_image_prompts(shots, scenes, {}, [])

    assert len(plans) == 2
    assert [plan["shot_index"] for plan in plans] == [0, 1]
    assert all(plan["prompt"] for plan in plans)


def test_plan_narration_uses_scene_narration_then_description():
    scenes = [
        {"narration": "First line.", "description": "desc1"},
        {"narration": "", "description": "Second scene description."},
    ]

    segments = media_planner.plan_narration(scenes, SimpleNamespace(idea="fallback idea"))

    assert [segment["text"] for segment in segments] == ["First line.", "Second scene description."]
    assert segments[0]["chars"] == len("First line.")


def test_plan_narration_falls_back_to_idea():
    project = SimpleNamespace(idea="A story about the sea.")
    segments = media_planner.plan_narration([], project)
    assert len(segments) == 1
    assert segments[0]["text"] == "A story about the sea."


def test_allocate_scene_durations_matches_total_and_weights_length():
    segments = [{"chars": 30}, {"chars": 90}]
    durations = media_planner.allocate_scene_durations(segments, 12.0)

    assert len(durations) == 2
    assert abs(sum(durations) - 12.0) < 0.01
    assert durations[1] > durations[0]


def test_allocate_scene_durations_empty_without_segments():
    assert media_planner.allocate_scene_durations([], 10.0) == []


def test_scenes_have_content_detects_empty_scripts():
    assert media_planner.scenes_have_content([{"description": "real"}]) is True
    assert media_planner.scenes_have_content([{"description": "  "}, {}]) is False
    assert media_planner.scenes_have_content([]) is False
