"""Deterministic offline planning templates.

These outputs are NEVER presented as AI generation. Every consumer receives
mode="offline_template" and the UI shows a clear warning badge. This keeps the
product demonstrable when no free provider key is configured, without
fabricating real media.
"""

from __future__ import annotations

from typing import Any

MAX_IDEA = 160


def _idea(project: Any) -> str:
    raw = " ".join((project.idea or "").split())
    return raw[:MAX_IDEA].rstrip(" .") + ("..." if len(raw) > MAX_IDEA else "")


def _title(project: Any) -> str:
    raw = " ".join((project.title or "").split())
    return raw[:80] or "Nomsiz loyiha"


def brief(project: Any) -> dict:
    return {
        "title": _title(project),
        "logline": f"{_idea(project)} — inson tanlovi va umid haqidagi kinematografik hikoya.",
        "synopsis": (
            f"Loyiha g'oyasi: {_idea(project)}. Hikoya qahramonning ichki sayohati, "
            "kutilmagan to'siq va hal qiluvchi qaror atrofida quriladi. Har bir sahna "
            "asosiy g'oyani kuchaytiruvchi vizual metafora bilan bog'lanadi."
        ),
        "tone": "dramatik, umidvor, kinematografik",
        "visual_style": "zamonaviy kino, tabiiy yorug'lik, chuqur fokus, iliq va sovuq rang kontrasti",
        "audience": "keng auditoriya, 12+",
        "language": project.language,
        "duration_seconds": project.target_duration_seconds,
        "note": "OFFLINE SHABLON: bu matn real AI provayder tomonidan yaratilmagan.",
    }


def script(project: Any, brief_json: dict) -> dict:
    duration = max(int(project.target_duration_seconds or 60), 20)
    per_scene = max(duration // 5, 5)
    idea = _idea(project)
    scenes = [
        {
            "title": "1-sahna. Ochilish",
            "description": f"Keng plan. {idea} mavzusini ochib beruvchi atmosfera. Sekin kamera harakati.",
            "narration": "Har bir katta yo'l kichik bir qadamdan boshlanadi.",
            "dialogue": "",
            "duration_seconds": per_scene,
        },
        {
            "title": "2-sahna. Qahramon",
            "description": "Qahramonning yuzi yaqin planda. Ko'zlarida qat'iyat va shubha.",
            "narration": "U bilardi: orqaga qaytish yo'li endi yo'q.",
            "dialogue": "",
            "duration_seconds": per_scene,
        },
        {
            "title": "3-sahna. To'siq",
            "description": "Harakatning eng yuqori nuqtasi. Tez montaj, dinamik kamera.",
            "narration": "Eng qorong'i payt tong otishidan oldin keladi.",
            "dialogue": "",
            "duration_seconds": per_scene,
        },
        {
            "title": "4-sahna. Qaror",
            "description": "Sokin lahza. Qahramon qaror qabul qiladi. Yorug'lik o'zgaradi.",
            "narration": "Jasorat — qo'rquv yo'qligi emas, qo'rquvga qaramay oldinga qadam tashlashdir.",
            "dialogue": "",
            "duration_seconds": per_scene,
        },
        {
            "title": "5-sahna. Yakun",
            "description": "Kengayib boruvchi plan. Ufq, yangi boshlanish.",
            "narration": "Va yo'l davom etadi.",
            "dialogue": "",
            "duration_seconds": per_scene,
        },
    ]
    return {
        "title": brief_json.get("title") or _title(project),
        "scenes": scenes,
        "note": "OFFLINE SHABLON: real AI provayder ishlatilmagan.",
    }


def storyboard(project: Any, scenes: list[dict]) -> dict:
    shots: list[dict] = []
    camera_cycle = [
        ("wide", "sekin push-in", "keng plan"),
        ("medium", "yon tomonga tracking", "o'rta plan"),
        ("close", "statik, sayoz fokus", "yaqin plan"),
        ("low_angle", "sekin tilt-up", "pastdan rakurs"),
    ]
    for scene_index, scene in enumerate(scenes):
        base = scene.get("description", "")
        for offset in range(2):
            shot_type, camera, framing = camera_cycle[(scene_index * 2 + offset) % len(camera_cycle)]
            shots.append(
                {
                    "scene_index": scene_index,
                    "description": f"{base} Qo'shimcha rakurs {offset + 1}.",
                    "shot_type": shot_type,
                    "camera": camera,
                    "framing": framing,
                    "duration_seconds": 3.5,
                }
            )
    return {
        "shots": shots,
        "note": "OFFLINE SHABLON: vizual kadrlar rejasi, real rasm emas.",
    }


def characters(project: Any, brief_json: dict) -> dict:
    return {
        "characters": [
            {
                "name": "Bosh qahramon",
                "description": "Hikoya markazidagi shaxs; kuchli motivatsiya va ichki ziddiyat.",
                "appearance": "35 yosh atrofida, ifodali ko'zlar, oddiy kiyim, tabiiy ko'rinish.",
                "continuity_notes": "Soch turi, kiyim rangi va yuz ifodasi barcha sahnalarda saqlanadi.",
            },
            {
                "name": "Hamroh",
                "description": "Qahramonning ishonchli hamrohi; hikoyaga hissiy qatlam qo'shadi.",
                "appearance": "28-32 yosh, iliq tabassum, yengil kiyim.",
                "continuity_notes": "Har sahnada bir xil aksessuar va rang palitrasi.",
            },
        ],
        "note": "OFFLINE SHABLON: personaj tavsiflari real AI tomonidan yaratilmagan.",
    }


def shot_plan(project: Any, scenes: list[dict], storyboard_shots: list[dict]) -> dict:
    target = max(int(project.target_duration_seconds or 60), 10)
    shots = []
    if storyboard_shots:
        per_shot = max(round(target / len(storyboard_shots), 2), 1.0)
        for index, shot in enumerate(storyboard_shots):
            shots.append(
                {
                    "index": index,
                    "scene_index": shot.get("scene_index", 0),
                    "description": shot.get("description", ""),
                    "camera": {
                        "shot_type": shot.get("shot_type", "medium"),
                        "movement": shot.get("camera", "statik"),
                        "framing": shot.get("framing", ""),
                    },
                    "duration_seconds": per_shot,
                }
            )
    return {
        "aspect_ratio": project.aspect_ratio,
        "target_duration_seconds": target,
        "shot_count": len(shots),
        "shots": shots,
        "total_duration_seconds": round(sum(s["duration_seconds"] for s in shots), 2),
        "note": "OFFLINE SHABLON: kadr rejasi deterministik tarzda hisoblandi.",
    }
