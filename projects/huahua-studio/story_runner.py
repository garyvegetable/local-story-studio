#!/usr/bin/env python3
"""Declarative JSON Storyboard Engine for HuaHua Studio (Phase 3).

Drives any multi-scene bedtime story from a single JSON storyboard:
  - 100% reusable procedural watercolor backgrounds (`WatercolorStage`: 4 themes + seeds)
  - Manifest-driven HuaHua Character Pack v1.0 (`StandingModularActor` + `WholePoseARAPActor`)
  - Exact Mandarin 8-viseme lip-sync (`align_visemes` from `timings.json`)
  - Safe-zone caption pills & clean midnight dip transitions (zero ghosting!)
  - `--preview <out.png>`: renders a full-story shot contact sheet in < 6 seconds
  - `--output <out.mp4> --workers N`: multi-core parallel shot rendering + ffmpeg concat & AAC mux!
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

STUDIO = Path(__file__).resolve().parent
sys.path.insert(0, str(STUDIO))

from engine import (
    StandingModularActor,
    WatercolorStage,
    WholePoseARAPActor,
    align_visemes,
    render_story_props,
)

DEFAULT_FONT = (
    "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/"
    "4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc"
)
FALLBACK_FONTS = [
    DEFAULT_FONT,
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]


def smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _find_font() -> str:
    for p in FALLBACK_FONTS:
        if Path(p).exists():
            return p
    raise FileNotFoundError("No Chinese system font found for captions.")


def make_caption_pill(text: str, font_size: int = 40) -> Image.Image:
    font = ImageFont.truetype(_find_font(), font_size)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw, ph = tw + 74, 70
    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(pill)
    d.rounded_rectangle(
        [0, 0, pw - 1, ph - 1],
        radius=ph // 2,
        fill=(18, 22, 46, 188),
        outline=(255, 228, 174, 138),
        width=3,
    )
    d.text(
        ((pw - tw) // 2 - bbox[0], (ph - th) // 2 - bbox[1] - 2),
        text,
        font=font,
        fill=(255, 248, 232, 255),
    )
    return pill


def _lookup_step(beats: list[dict[str, Any]], lt: float, key: str, default: str) -> str:
    val = default
    for b in beats:
        if lt >= float(b["t"]):
            val = str(b[key])
        else:
            break
    return val


def _resolve_path(base_dir: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (base_dir / p).resolve()


def _eval_standing_pose(action: str, lt: float, shot_dur: float, t_global: float) -> dict[str, float]:
    """Reusable library of anatomically verified standing HuaHua actions."""
    omega = 2.0 * math.pi / 3.2
    br = math.sin(omega * lt)
    if action == "wave_right":
        wR = smooth((lt - 0.25) / 0.65)
        osc = math.sin(t_global * 4.8)
        return {
            "armL_deg": 24.0 + 2.8 * math.sin(omega * (lt - 0.15)),
            "elbL_deg": 3.0 + 2.0 * math.sin(omega * (lt - 0.25)),
            "armR_deg": -24.0 - wR * (50.0 + 5.5 * math.sin(t_global * 4.8 + 0.3)),
            "elbR_deg": -4.0 - wR * (52.0 + 10.0 * osc),
            "armL_palm_blend": 0.0,
            "armR_palm_blend": smooth((wR - 0.16) / 0.34),
        }
    if action == "wave_both":
        w = smooth((lt - 0.25) / 0.65)
        osc = math.sin(t_global * 4.8)
        return {
            "armL_deg": 24.0 + w * (50.0 + 5.5 * math.sin(t_global * 4.8 + 0.8)),
            "elbL_deg": 3.0 + w * (52.0 + 10.0 * math.sin(t_global * 4.8 + 0.5)),
            "armR_deg": -24.0 - w * (50.0 + 5.5 * math.sin(t_global * 4.8 + 0.3)),
            "elbR_deg": -4.0 - w * (52.0 + 10.0 * osc),
            "armL_palm_blend": smooth((w - 0.16) / 0.34),
            "armR_palm_blend": smooth((w - 0.16) / 0.34),
        }
    if action == "wave_right_to_both":
        mid_t = max(1.2, shot_dur * 0.48)
        wR = smooth((lt - 0.25) / 0.65)
        wL = smooth((lt - mid_t) / 0.65)
        osc = math.sin(t_global * 4.8)
        return {
            "armL_deg": 24.0 + wL * (50.0 + 5.5 * math.sin(t_global * 4.8 + 0.8)),
            "elbL_deg": 3.0 + wL * (52.0 + 10.0 * math.sin(t_global * 4.8 + 0.5)),
            "armR_deg": -24.0 - wR * (50.0 + 5.5 * math.sin(t_global * 4.8 + 0.3)),
            "elbR_deg": -4.0 - wR * (52.0 + 10.0 * osc),
            "armL_palm_blend": smooth((wL - 0.16) / 0.34),
            "armR_palm_blend": smooth((wR - 0.16) / 0.34),
        }
    if action == "cradle_cozy":
        return {
            "armL_deg": 6.0 + 2.5 * br,
            "elbL_deg": -34.0 - 3.5 * br,
            "armR_deg": -6.0 - 2.5 * br,
            "elbR_deg": 34.0 + 3.5 * br,
            "armL_palm_blend": 0.0,
            "armR_palm_blend": 0.0,
        }
    # Default: calm `rest` breathing with cream back-of-paws
    return {
        "armL_deg": 24.0 + 2.8 * math.sin(omega * (lt - 0.15)),
        "elbL_deg": 3.0 + 2.0 * math.sin(omega * (lt - 0.25)),
        "armR_deg": -24.0 - 2.8 * math.sin(omega * (lt - 0.15)),
        "elbR_deg": -3.0 - 2.0 * math.sin(omega * (lt - 0.25)),
        "armL_palm_blend": 0.0,
        "armR_palm_blend": 0.0,
    }


def render_single_shot_frame(
    shot: dict[str, Any],
    stage: WatercolorStage,
    actors: dict[str, Any],
    t_global: float,
    vis_ch: str,
    caption_pills: list[tuple[float, float, Image.Image]],
    total_dur: float,
    transition_sec: float,
    is_first_shot: bool,
    is_last_shot: bool,
    dip_dark: Image.Image,
    apply_transitions: bool = True,
    dim_start_sec: float | None = None,
    dim_max: float = 0.0,
) -> Image.Image:
    """Render one complete 1080p frame for a declarative shot specification."""
    s_start = float(shot["start"])
    s_end = float(shot["end"])
    s_dur = max(0.05, s_end - s_start)
    lt = max(0.0, t_global - s_start)
    u = smooth(lt / s_dur)

    framing = shot.get("framing", {})
    size0 = float(framing.get("size0", 790))
    size1 = float(framing.get("size1", size0 * 1.05))
    size = int(round(size0 + (size1 - size0) * u))
    cx0 = float(framing.get("cx0", stage.w * 0.5))
    cx1 = float(framing.get("cx1", cx0))
    cx = cx0 + (cx1 - cx0) * u
    pan_x0 = float(framing.get("pan_x0", -16.0))
    pan_x1 = float(framing.get("pan_x1", 16.0))
    pan_x = pan_x0 + (pan_x1 - pan_x0) * u
    pan_y0 = float(framing.get("pan_y0", 0.0))
    pan_y1 = float(framing.get("pan_y1", 0.0))
    pan_y = pan_y0 + (pan_y1 - pan_y0) * u
    bg_zoom0 = float(framing.get("bg_zoom0", 1.0))
    bg_zoom1 = float(framing.get("bg_zoom1", bg_zoom0))
    bg_zoom = bg_zoom0 + (bg_zoom1 - bg_zoom0) * u
    zoom_anchor_y = float(framing.get("zoom_anchor_y", 0.36))

    actor_mode = str(shot.get("actor_mode", "standing"))
    action = str(shot.get("action", "rest"))
    eye_beats = shot.get("eye_beats", [{"t": 0.0, "eye": "open"}])
    head_turns = shot.get("head_turns", [{"t": 0.0, "view": "front"}])
    eye_key = _lookup_step(eye_beats, lt, "eye", "open")
    head_view = _lookup_step(head_turns, lt, "view", "front")

    cam = stage.render_background(t_global, pan_x=pan_x, pan_y=pan_y, bg_zoom=bg_zoom, zoom_anchor_y=zoom_anchor_y)
    props = shot.get("props", [])
    if props:
        render_story_props(cam, props, lt, s_dur, t_global, layer="back")
    draw_shadow = bool(framing.get("shadow", True))

    if actor_mode == "standing":
        pose = _eval_standing_pose(action, lt, s_dur, t_global)
        omega = 2.0 * math.pi / 3.2
        base_tilt = 2.4 if head_view == "34_L" else (-2.4 if head_view == "34_R" else 0.0)
        # Subtle anticipatory nod dip near head turns
        turn_dip = 0.0
        for hb in head_turns[1:]:
            dt = lt - float(hb["t"])
            if -0.14 <= dt <= 0.14:
                turn_dip = math.sin(math.pi * smooth((dt + 0.14) / 0.28))
        tilt = base_tilt + 2.2 * math.sin(0.5 * omega * (lt - 0.12)) - 2.4 * turn_dip
        char_im = actors["standing"].render(
            t_global,
            eye_key=eye_key,
            mouth_key=vis_ch,
            head_view=head_view,
            head_tilt=tilt,
            **pose,
        )
        foot_y = float(framing.get("foot_y", stage.lighting.ground_y))
        foot_frac = float(framing.get("foot_frac", 0.935))
        stage.composite_character(cam, char_im, cx, foot_y, size, foot_frac=foot_frac, draw_shadow=draw_shadow)

    elif actor_mode == "prone":
        omega = 2.0 * math.pi / 3.2
        br = math.sin(omega * lt)
        tw = math.sin(omega * (lt - 0.25))
        char_im = actors["prone"].render(
            {
                "ear_L": (-2.5 * br, -5.5 * br),
                "ear_R": (2.5 * br, -5.5 * br),
                "head": (1.5 * math.sin(0.5 * omega * lt), -5.0 * br),
                "chest": (1.0 * math.sin(0.5 * omega * lt), -5.0 * br),
                "back": (0.0, -10.0 * br),
                "tail_mid": (7.0 * tw, -8.5 * tw),
                "tail_tip": (11.0 * tw, -16.0 * tw - 4.0),
            },
            eye_key=eye_key,
            mouth_key=vis_ch,
            warm_start=True,
        )
        foot_y = float(framing.get("foot_y", stage.lighting.ground_y + 18.0))
        foot_frac = float(framing.get("foot_frac", 0.86))
        stage.composite_character(cam, char_im, cx, foot_y, size, foot_frac=foot_frac, draw_shadow=draw_shadow)

    elif actor_mode == "sleeping":
        omega = 2.0 * math.pi / 3.6
        br = math.sin(omega * lt)
        ear_t = 3.5 * math.exp(-((lt - min(1.5, s_dur * 0.45)) / 0.25) ** 2)
        char_im = actors["sleeping"].render(
            {
                "back_top": (0.0, -12.0 * br),
                "back_mid": (2.5 * br, -9.0 * br),
                "ear_top": (2.5 * br + ear_t, -4.5 * br - ear_t),
                "ear_right": (3.5 * br, -3.0 * br),
                "head": (1.5 * br, -3.5 * br),
                "tail_tip": (-5.5 * math.sin(omega * (lt - 0.3)), -6.0 * math.sin(omega * (lt - 0.3))),
            },
            warm_start=True,
        )
        foot_y = float(framing.get("foot_y", stage.lighting.ground_y + 22.0))
        foot_frac = float(framing.get("foot_frac", 0.82))
        stage.composite_character(cam, char_im, cx, foot_y, size, foot_frac=foot_frac, draw_shadow=draw_shadow)
    else:
        raise ValueError(f"Unknown actor_mode {actor_mode!r}")

    if props:
        render_story_props(cam, props, lt, s_dur, t_global, layer="front")

    # Progressive bedtime sleep-dimming in final stretch (gentle warm twilight darkening for sleepy eyes)
    if dim_start_sec is not None and dim_max > 0.0 and t_global > dim_start_sec:
        span_dim = max(1.0, total_dur - 1.5 - dim_start_sec)
        dim_amt = dim_max * smooth((t_global - dim_start_sec) / span_dim)
        if dim_amt > 0.004:
            cam = Image.blend(cam, dip_dark, min(0.65, dim_amt))

    # Clean midnight dip transitions (100% temporally independent across shots -> zero ghosting & parallel-safe!)
    if apply_transitions:
        half_tr = max(0.04, transition_sec * 0.5)
        dip = 0.0
        if not is_first_shot and lt < half_tr:
            dip = max(dip, 1.0 - smooth(lt / half_tr))
        rem = s_end - t_global
        if not is_last_shot and rem < half_tr:
            dip = max(dip, 1.0 - smooth(rem / half_tr))
        if is_first_shot and t_global < 0.40:
            dip = max(dip, 1.0 - smooth(t_global / 0.40))
        if is_last_shot and (total_dur - t_global) < 1.25:
            dip = max(dip, 1.0 - smooth((total_dur - t_global) / 1.25))
        if dip > 0.004:
            cam = Image.blend(cam, dip_dark, min(1.0, dip))

    # Safe-zone bedtime caption pill (rendered on top of scene dip so text stays legible & calm)
    for ca, cb, pill in caption_pills:
        if ca <= t_global <= cb:
            a_fade = smooth((t_global - ca) / 0.20) * (1.0 - smooth((t_global - (cb - 0.22)) / 0.22))
            if a_fade > 0.02:
                p_use = pill
                if a_fade < 0.99:
                    p_use = pill.copy()
                    p_use.putalpha(p_use.getchannel("A").point(lambda v: int(v * a_fade)))
                cam.alpha_composite(p_use, ((stage.w - pill.width) // 2, stage.h - 102))
            break

    return cam


def _render_shot_worker(job: dict[str, Any]) -> tuple[int, str, int, float]:
    """Worker process: renders one shot [fi_start, fi_end) to an H.264 segment MP4."""
    t0 = time.time()
    shot_idx = job["shot_idx"]
    shot = job["shot"]
    w, h, fps = job["w"], job["h"], job["fps"]
    fi_start, fi_end = job["fi_start"], job["fi_end"]
    char_dir = Path(job["char_dir"])
    visemes: list[str] = job["visemes"]
    out_seg = Path(job["out_seg"])

    # Load only the actor(s) needed by this shot
    mode = str(shot.get("actor_mode", "standing"))
    actors: dict[str, Any] = {}
    if mode == "standing":
        actors["standing"] = StandingModularActor(char_dir, canvas_size=768)
    elif mode == "prone":
        actors["prone"] = WholePoseARAPActor(char_dir, "prone", canvas_size=768)
    elif mode == "sleeping":
        actors["sleeping"] = WholePoseARAPActor(char_dir, "sleeping", canvas_size=768)

    scene_cfg = shot.get("scene", {})
    stage = WatercolorStage(
        theme=str(scene_cfg.get("theme", "cozy_bedroom")),
        seed=int(scene_cfg.get("seed", 42)),
        w=w,
        h=h,
        palette=scene_cfg.get("palette"),
    )
    dip_dark = Image.new("RGBA", (w, h), (14, 18, 38, 255))
    caption_pills = [
        (float(c["start"]), float(c["end"]), make_caption_pill(str(c["text"])))
        for c in job["captions"]
        if not c.get("noCaption")
    ]

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        str(out_seg),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    n_done = 0
    for fi in range(fi_start, fi_end):
        t_global = fi / fps
        vis_ch = visemes[fi] if fi < len(visemes) else "X"
        frame = render_single_shot_frame(
            shot=shot,
            stage=stage,
            actors=actors,
            t_global=t_global,
            vis_ch=vis_ch,
            caption_pills=caption_pills,
            total_dur=job["total_dur"],
            transition_sec=job["transition_sec"],
            is_first_shot=job["is_first_shot"],
            is_last_shot=job["is_last_shot"],
            dip_dark=dip_dark,
            apply_transitions=True,
            dim_start_sec=job.get("dim_start_sec"),
            dim_max=float(job.get("dim_max", 0.0)),
        )
        proc.stdin.write(frame.convert("RGB").tobytes())
        n_done += 1

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg worker failed for shot {shot_idx} with exit code {rc}")
    return shot_idx, str(out_seg), n_done, time.time() - t0


def render_preview(story: dict[str, Any], story_dir: Path, out_path: Path) -> float:
    """Render a fast 1-keyframe-per-shot contact sheet (<6s) to verify all scenes before full encode."""
    t0 = time.time()
    w, h, fps = int(story.get("width", 1920)), int(story.get("height", 1080)), int(story.get("fps", 30))
    shots: list[dict[str, Any]] = story["shots"]
    total_dur = max(float(s["end"]) for s in shots)
    char_dir = _resolve_path(story_dir, story.get("character_dir", "characters/huahua"))

    visemes = ["X"] * max(1, round(total_dur * fps))
    if story.get("timings_path"):
        tp = _resolve_path(story_dir, story["timings_path"])
        visemes = align_visemes(tp, float(story.get("audio_offset", 0.0)), total_dur, fps)

    actors: dict[str, Any] = {}
    stage_cache: dict[tuple[str, int], WatercolorStage] = {}
    dip_dark = Image.new("RGBA", (w, h), (14, 18, 38, 255))
    caption_pills = [
        (float(c["start"]), float(c["end"]), make_caption_pill(str(c["text"])))
        for c in story.get("captions", [])
        if not c.get("noCaption")
    ]
    dim_start_sec = story.get("dim_start_sec")
    dim_max = float(story.get("dim_max", 0.0))

    tiles: list[Image.Image] = []
    cols = 4 if len(shots) > 6 else (2 if len(shots) > 1 else 1)
    tw, th = (640, 360) if cols == 4 else (960, 540)
    for idx, shot in enumerate(shots):
        mode = str(shot.get("actor_mode", "standing"))
        if mode not in actors:
            actors[mode] = (
                StandingModularActor(char_dir, canvas_size=768)
                if mode == "standing"
                else WholePoseARAPActor(char_dir, mode, canvas_size=768)
            )
        sc = shot.get("scene", {})
        pal_key = json.dumps(sc.get("palette") or {}, sort_keys=True)
        skey = (str(sc.get("theme", "cozy_bedroom")), int(sc.get("seed", 42)), pal_key)
        if skey not in stage_cache:
            stage_cache[skey] = WatercolorStage(skey[0], skey[1], w=w, h=h, palette=sc.get("palette"))

        t_mid = 0.5 * (float(shot["start"]) + float(shot["end"]))
        fi = min(len(visemes) - 1, max(0, int(round(t_mid * fps))))
        # Pick an expressive viseme if midpoint happened to land on a brief pause
        vis_ch = visemes[fi]
        if vis_ch == "X" and mode != "sleeping":
            for off in range(1, 16):
                if fi + off < len(visemes) and visemes[fi + off] != "X":
                    vis_ch = visemes[fi + off]
                    break
        frame = render_single_shot_frame(
            shot=shot,
            stage=stage_cache[skey],
            actors=actors,
            t_global=t_mid,
            vis_ch=vis_ch,
            caption_pills=caption_pills,
            total_dur=total_dur,
            transition_sec=float(story.get("transition_sec", 0.24)),
            is_first_shot=(idx == 0),
            is_last_shot=(idx == len(shots) - 1),
            dip_dark=dip_dark,
            apply_transitions=False,
            dim_start_sec=dim_start_sec,
            dim_max=dim_max,
        )
        sm = frame.resize((tw, th), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(sm)
        bar_h = 30 if cols == 4 else 36
        d.rectangle([0, 0, tw, bar_h], fill=(14, 18, 36, 205))
        lbl = f"{shot.get('id', f'S{idx+1}')} [{shot['start']:.1f}-{shot['end']:.1f}s] {skey[0]}({skey[1]}) {mode}:{shot.get('action', 'rest')}"
        d.text((10, 7 if cols == 4 else 9), lbl, fill=(255, 244, 214, 255))
        tiles.append(sm.convert("RGB"))

    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * th), (14, 18, 36))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % cols) * tw, (i // cols) * th))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return time.time() - t0


def render_video(story: dict[str, Any], story_dir: Path, out_mp4: Path, workers: int = 4) -> dict[str, Any]:
    """Render full 1080p MP4 using 1..N parallel worker processes + ffmpeg concat & AAC mux."""
    t0 = time.time()
    w, h, fps = int(story.get("width", 1920)), int(story.get("height", 1080)), int(story.get("fps", 30))
    shots: list[dict[str, Any]] = story["shots"]
    total_dur = max(float(s["end"]) for s in shots)
    n_frames = round(total_dur * fps)
    char_dir = _resolve_path(story_dir, story.get("character_dir", "characters/huahua"))
    transition_sec = float(story.get("transition_sec", 0.24))

    visemes = ["X"] * n_frames
    if story.get("timings_path"):
        tp = _resolve_path(story_dir, story["timings_path"])
        visemes = align_visemes(tp, float(story.get("audio_offset", 0.0)), total_dur, fps)

    # Partition [0, n_frames) cleanly across shots with zero overlap and zero dropped frames
    frame_ranges: list[tuple[int, int]] = []
    cur = 0
    for i, s in enumerate(shots):
        nxt = n_frames if i == len(shots) - 1 else min(n_frames, max(cur + 1, round(float(s["end"]) * fps)))
        frame_ranges.append((cur, nxt))
        cur = nxt

    tmp_dir = Path(tempfile.mkdtemp(prefix="huahua_render_"))
    try:
        jobs = []
        for idx, (shot, (fi_a, fi_b)) in enumerate(zip(shots, frame_ranges)):
            jobs.append({
                "shot_idx": idx,
                "shot": shot,
                "w": w, "h": h, "fps": fps,
                "fi_start": fi_a, "fi_end": fi_b,
                "char_dir": str(char_dir),
                "visemes": visemes,
                "captions": story.get("captions", []),
                "total_dur": total_dur,
                "transition_sec": transition_sec,
                "is_first_shot": idx == 0,
                "is_last_shot": idx == len(shots) - 1,
                "dim_start_sec": story.get("dim_start_sec"),
                "dim_max": float(story.get("dim_max", 0.0)),
                "out_seg": str(tmp_dir / f"seg_{idx:03d}.mp4"),
            })

        eff_workers = max(1, min(workers, len(jobs), os.cpu_count() or 1))
        seg_results: list[tuple[int, str, int, float]] = []
        if eff_workers == 1:
            for job in jobs:
                seg_results.append(_render_shot_worker(job))
        else:
            with concurrent.futures.ProcessPoolExecutor(max_workers=eff_workers) as pool:
                seg_results = list(pool.map(_render_shot_worker, jobs))
        seg_results.sort(key=lambda r: r[0])

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text(
            "".join(f"file '{seg_path}'\n" for _, seg_path, _, _ in seg_results),
            encoding="utf-8",
        )
        silent_mp4 = tmp_dir / "silent.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(silent_mp4)],
            check=True,
        )

        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        audio_raw = story.get("audio_path")
        if audio_raw:
            audio_src = _resolve_path(story_dir, audio_raw)
            audio_off = float(story.get("audio_offset", 0.0))
            audio_wav = tmp_dir / "audio_slice.wav"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-ss", f"{audio_off:.3f}", "-t", f"{total_dur:.3f}",
                    "-i", str(audio_src), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                    str(audio_wav),
                ],
                check=True,
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-i", str(silent_mp4), "-i", str(audio_wav),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest",
                    str(out_mp4),
                ],
                check=True,
            )
        else:
            shutil.copy2(silent_mp4, out_mp4)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    elapsed = time.time() - t0
    return {
        "output": str(out_mp4),
        "workers": eff_workers,
        "frames": sum(r[2] for r in seg_results),
        "duration_sec": total_dur,
        "wall_sec": elapsed,
        "fps_effective": sum(r[2] for r in seg_results) / max(elapsed, 1e-4),
        "bytes": out_mp4.stat().st_size,
        "shot_times": [(r[0], r[2], round(r[3], 2)) for r in seg_results],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="HuaHua Studio Declarative Storyboard Runner")
    ap.add_argument("story", type=Path, help="Path to story.json")
    ap.add_argument("--preview", type=Path, default=None, help="Output path for fast shot contact sheet PNG")
    ap.add_argument("--output", type=Path, default=None, help="Output path for full 1080p MP4")
    ap.add_argument("--workers", type=int, default=4, help="Parallel worker processes (default: 4)")
    args = ap.parse_args()

    story_path = args.story.resolve()
    story = json.loads(story_path.read_text(encoding="utf-8"))

    if args.preview:
        dt = render_preview(story, story_path.parent, args.preview.resolve())
        print(f"PREVIEW DONE: {args.preview} ({len(story['shots'])} shots in {dt:.2f}s)")

    if args.output:
        stats = render_video(story, story_path.parent, args.output.resolve(), workers=args.workers)
        print(
            f"VIDEO DONE: {stats['output']} | workers={stats['workers']} | "
            f"frames={stats['frames']} ({stats['duration_sec']:.2f}s) | "
            f"wall={stats['wall_sec']:.2f}s ({stats['fps_effective']:.1f} fps) | "
            f"size={stats['bytes']:,} bytes"
        )
        print("  per-shot (idx, frames, sec):", stats["shot_times"])

    if not args.preview and not args.output:
        ap.error("Specify --preview <out.png> and/or --output <out.mp4>")


if __name__ == "__main__":
    main()
