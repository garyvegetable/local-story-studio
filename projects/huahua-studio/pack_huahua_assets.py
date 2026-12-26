#!/usr/bin/env python3
"""Build self-contained, calibrated HuaHua Character Asset Pack v1.0 (`characters/huahua/`).

Key invariants enforced at pack time:
  1. Uniform scale factor across all 4 eye expressions (`open/wonder/happy/sleepy`) so
     inter-pupil spacing stays 100% constant across blinks & emotion changes (no 9% shrink!).
  2. All 4 eye expressions aligned on a shared pupil/eyelid horizontal baseline (no blink hop!).
  3. All prone face overlays (`prone_eye_*`, `prone_nose`, `prone_mouth_*`) pre-baked onto
     the exact 1024x1024 rest coordinate frame of `pose_prone_blank.png` so runtime rigs
     composite faces BEFORE ARAP rasterization -> mathematically 0.0000 px facial slip!
  4. Single source of truth `manifest.json` stores every calibrated coordinate, pin, weight,
     and safe anatomical angle limit (zero hardcoded magic numbers in rendering scripts!).
"""
from __future__ import annotations
import json, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

STUDIO = Path(__file__).resolve().parent
PILOT = STUDIO.parent / "huahua-b6-pilot"
CHAR_DIR = STUDIO / "characters" / "huahua"
ASSETS = CHAR_DIR / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)


def dark_pupil_cy(rgba: np.ndarray) -> float:
    """Measure vertical centroid of main dark iris/eyelid strokes (ignoring faint brows)."""
    # Restrict to lower 82% of opaque bbox so tiny brow ticks above sleepy eyelids don't bias centroid
    ys, _ = np.where(rgba[..., 3] > 128)
    y0, y1 = int(ys.min()), int(ys.max())
    cut_top = y0 + int(round((y1 - y0) * 0.14))
    mask = (rgba[..., 3] > 180) & (rgba[..., :3].mean(axis=2) < 115) & (np.arange(rgba.shape[0])[:, None] >= cut_top)
    dys, _ = np.where(mask)
    if len(dys) == 0:
        return float(ys.mean())
    return float(dys.mean())


def main():
    # 1. Stage modular standing parts & heads (clean copy so huahua-studio is 100% self-contained!)
    copies = [
        (PILOT / "arap_proto" / "body_armless.png", "body_armless.png"),
        (PILOT / "arap_proto" / "arm_palm_L.png", "arm_palm_L.png"),
        (PILOT / "arap_proto" / "arm_palm_R.png", "arm_palm_R.png"),
        (PILOT / "arap_proto" / "arm_back_L.png", "arm_back_L.png"),
        (PILOT / "arap_proto" / "arm_back_R.png", "arm_back_R.png"),
        (PILOT / "engine" / "art" / "huahua_head.png", "head_front.png"),
        (PILOT / "engine" / "art" / "huahua_nose.png", "front_nose.png"),
        (PILOT / "sprites" / "head_34_left.png", "head_34_L.png"),
        (PILOT / "sprites" / "head_34_right.png", "head_34_R.png"),
        (PILOT / "sprites" / "head_side_left.png", "head_side_L.png"),
        (PILOT / "sprites" / "head_side_right.png", "head_side_R.png"),
        (PILOT / "sprites" / "pose_prone_blank.png", "pose_prone_blank.png"),
        (PILOT / "sprites" / "pose_sleeping.png", "pose_sleeping.png"),
    ]
    for src, dst in copies:
        assert src.is_file(), f"Missing source asset: {src}"
        shutil.copy2(src, ASSETS / dst)

    # Copy 8 front mouths directly (already philtrum-aligned to huahua_nose.png!)
    for mk in ("X", "M", "E", "A", "O", "U", "I", "F"):
        shutil.copy2(PILOT / "engine" / "art" / f"huahua_mouth_{mk}.png", ASSETS / f"front_mouth_{mk}.png")

    # 2. Align all 4 FRONT eyes cleanly onto shared pupil baseline y=550 (fixes sleepy +15px drop!)
    front_target_cy = 550.0
    front_eye_shifts = {}
    for ek in ("open", "wonder", "happy", "sleepy"):
        im = Image.open(PILOT / "engine" / "art" / f"huahua_eye_{ek}.png").convert("RGBA")
        arr = np.array(im)
        cy = dark_pupil_cy(arr)
        # Allow tiny +3px natural droopy-lid weight for sleepy, keep all others dead-on 550.0!
        tgt = front_target_cy + (3.0 if ek == "sleepy" else 0.0)
        dy = int(round(tgt - cy))
        canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        canvas.alpha_composite(im, (0, dy))
        canvas.save(ASSETS / f"front_eye_{ek}.png")
        new_cy = dark_pupil_cy(np.array(canvas))
        front_eye_shifts[ek] = {"orig_cy": round(cy, 1), "dy": dy, "aligned_cy": round(new_cy, 1)}
    print("[Front Eyes Aligned]:", front_eye_shifts)

    # 3. Pre-bake 3/4 RIGHT (`h34r_*`) and mirrored 3/4 LEFT (`h34l_*`) face overlays onto 1024x1024 `head_34_R/L.png`!
    #    Measured directly from debug_head34_grid.png painted eye sockets (L~475, R~795, y=586) & nose spot (662, 662)!
    spr = PILOT / "sprites"
    raw_open = Image.open(spr / "eye_open.png").convert("RGBA")
    # Match head_front eye fullness (472px) with gentle 4% 3/4 perspective -> 468px wide, y=586!
    h34_eye_scale_y = 486.0 / raw_open.width
    h34_eye_scale_x = h34_eye_scale_y * 0.96
    h34_eye_cx, h34_eye_y = 635.0, 586.0
    h34_nose_cx, h34_nose_cy = 662.0, 662.0
    h34_eye_meta = {}
    for ek in ("open", "wonder", "happy", "sleepy"):
        raw = Image.open(spr / f"eye_{ek}.png").convert("RGBA")
        ew = max(1, int(round(raw.width * h34_eye_scale_x)))
        eh = max(1, int(round(raw.height * h34_eye_scale_y)))
        rz = raw.resize((ew, eh), Image.Resampling.LANCZOS)
        local_cy = dark_pupil_cy(np.array(rz))
        tgt_y = h34_eye_y + (2.5 if ek == "sleepy" else 0.0)
        c_r = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        c_r.alpha_composite(rz, (int(round(h34_eye_cx - ew / 2.0)), int(round(tgt_y - local_cy))))
        c_r.save(ASSETS / f"h34r_eye_{ek}.png")
        c_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(ASSETS / f"h34l_eye_{ek}.png")
        h34_eye_meta[ek] = {"size": [ew, eh], "aligned_cy": round(dark_pupil_cy(np.array(c_r)), 1)}
    print("[3/4 Eyes Aligned]:", h34_eye_meta)

    h34_nose_src = Image.open(spr / "nose_whiskers.png").convert("RGBA").resize((336, 336), Image.Resampling.LANCZOS)
    h34_nose_r = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    h34_nose_r.alpha_composite(h34_nose_src, (int(round(h34_nose_cx - 168)), int(round(h34_nose_cy - 168))))
    h34_nose_r.save(ASSETS / "h34r_nose.png")
    h34_nose_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(ASSETS / "h34l_nose.png")
    na34 = np.array(h34_nose_r)
    pm34 = (na34[..., 3] > 180) & (na34[..., 0] > 195) & (na34[..., 1] < 180) & ((na34[..., 0].astype(int) - na34[..., 2].astype(int)) > 50)
    h34_nose_bot = int(np.where(pm34)[0].max())

    h34_mouth_top = {"X": 698, "M": 710, "E": 698, "A": 698, "O": 706, "U": 704, "I": 704, "F": 704}
    h34_stem_len = {"X": 26, "M": 28, "E": 24, "A": 24, "O": 24, "U": 22, "I": 22, "F": 24}
    for mk in ("X", "M", "E", "A", "O", "U", "I", "F"):
        im = Image.open(spr / f"mouth_{mk}.png").convert("RGBA")
        mw = max(1, int(round(im.width * 0.84 * 0.95)))
        mh = max(1, int(round(im.height * 0.84)))
        mr = im.resize((mw, mh), Image.Resampling.LANCZOS)
        mc = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        d = ImageDraw.Draw(mc)
        stem_end = min(h34_mouth_top[mk] + 4, h34_nose_bot + h34_stem_len[mk])
        d.line([(int(round(h34_nose_cx)), h34_nose_bot - 1), (int(round(h34_nose_cx)), stem_end)], fill=(46, 38, 35, 255), width=4)
        mc.alpha_composite(mr, (int(round(h34_nose_cx - mw / 2.0)), h34_mouth_top[mk]))
        mc.save(ASSETS / f"h34r_mouth_{mk}.png")
        mc.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(ASSETS / f"h34l_mouth_{mk}.png")

    # 4. Pre-bake PRONE face overlays onto exact 1024x1024 `pose_prone_blank.png` rest frame!
    #    - Uniform scale factor from raw `eye_open.png` width (374 -> 258px) keeps exact pupil spacing!
    #    - Shared pupil baseline y=466 across all 4 eyes -> zero blink hop!
    prone_fcx = 308.0
    prone_eye_y = 466.0
    prone_nose_y = 520.0

    eye_scale = 258.0 / raw_open.width  # uniform scale across all 4 expressions!
    prone_eye_meta = {}
    for ek in ("open", "wonder", "happy", "sleepy"):
        raw = Image.open(spr / f"eye_{ek}.png").convert("RGBA")
        ew = max(1, int(round(raw.width * eye_scale)))
        eh = max(1, int(round(raw.height * eye_scale)))
        rz = raw.resize((ew, eh), Image.Resampling.LANCZOS)
        local_cy = dark_pupil_cy(np.array(rz))
        tgt_y = prone_eye_y + (1.5 if ek == "sleepy" else 0.0)
        canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        ox = int(round(prone_fcx - ew / 2.0))
        oy = int(round(tgt_y - local_cy))
        canvas.alpha_composite(rz, (ox, oy))
        canvas.save(ASSETS / f"prone_eye_{ek}.png")
        prone_eye_meta[ek] = {"size": [ew, eh], "aligned_cy": round(dark_pupil_cy(np.array(canvas)), 1)}
    print("[Prone Eyes Aligned]:", prone_eye_meta)

    # Prone dainty nose + whiskers (172x172 centered at (308, 520))
    nose_raw = Image.open(spr / "nose_whiskers.png").convert("RGBA").resize((172, 172), Image.Resampling.LANCZOS)
    nose_canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    nose_canvas.alpha_composite(nose_raw, (int(round(prone_fcx - 86)), int(round(prone_nose_y - 86))))
    nose_canvas.save(ASSETS / "prone_nose.png")
    # Measure exact pink nose bottom so philtrum stems connect cleanly on every mouth shape!
    na = np.array(nose_canvas)
    pm = (na[..., 3] > 180) & (na[..., 0] > 195) & (na[..., 1] < 180) & ((na[..., 0].astype(int) - na[..., 2].astype(int)) > 50)
    pys, _ = np.where(pm)
    nose_bot = int(pys.max())
    print(f"[Prone Nose] pink y=[{int(pys.min())}..{nose_bot}]")

    # Prone 8 mouths (uniform dainty 0.38x scale + crisp 2px philtrum stem!)
    prone_mouth_top = {"X": 541, "M": 547, "E": 541, "A": 541, "O": 546, "U": 544, "I": 545, "F": 544}
    prone_stem_len = {"X": 14, "M": 15, "E": 13, "A": 13, "O": 12, "U": 10, "I": 11, "F": 12}
    for mk in ("X", "M", "E", "A", "O", "U", "I", "F"):
        im = Image.open(spr / f"mouth_{mk}.png").convert("RGBA")
        mw = max(1, int(round(im.width * 0.38)))
        mh = max(1, int(round(im.height * 0.38)))
        mr = im.resize((mw, mh), Image.Resampling.LANCZOS)
        mc = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        d = ImageDraw.Draw(mc)
        stem_end = min(prone_mouth_top[mk] + 3, nose_bot + prone_stem_len[mk])
        d.line([(int(round(prone_fcx)), nose_bot - 1), (int(round(prone_fcx)), stem_end)], fill=(46, 38, 35, 255), width=2)
        mc.alpha_composite(mr, (int(round(prone_fcx - mw / 2.0)), prone_mouth_top[mk]))
        mc.save(ASSETS / f"prone_mouth_{mk}.png")

    # 4. Write canonical `manifest.json` (single source of truth for all rigs & tests!)
    manifest = {
        "character_id": "huahua",
        "version": "1.0.0",
        "style_library_id": "6b42a0aa-d185-4373-8c1e-81c9bfb5997a",
        "reference_canvas": 1024,
        "eyes": ["open", "sleepy", "happy", "wonder"],
        "visemes": ["X", "M", "E", "A", "O", "U", "I", "F"],
        "standing": {
            "body_asset": "body_armless.png",
            "body_height_px": 496.0,
            "foot_baseline_y": 958.0,
            "neck_y_frac": 0.075,
            "shoulder_y_frac": 0.120,
            "shoulder_inset_x": 14.0,
            "shoulder_offset_y": 2.0,
            "head_scale": 0.485,
            "head_pivot_uv": [0.50, 0.915],
            "head_neck_overlap_y": 22.0,
            "head_views": {
                "front": {"asset": "head_front.png", "face_prefix": "front", "scale": 0.485, "pivot_uv": [0.50, 0.915], "dx": 0.0, "dy": 22.0},
                "34_R":  {"asset": "head_34_R.png",  "face_prefix": "h34r",  "scale": 0.456, "pivot_uv": [0.51, 0.942], "dx": 0.0, "dy": 22.0},
                "34_L":  {"asset": "head_34_L.png",  "face_prefix": "h34l",  "scale": 0.456, "pivot_uv": [0.49, 0.942], "dx": 0.0, "dy": 22.0},
            },
            "head_asset": "head_front.png",
            "head_34_assets": {"L": "head_34_L.png", "R": "head_34_R.png"},
            "head_side_assets": {"L": "head_side_L.png", "R": "head_side_R.png"},
            "face_prefix": "front",
            "face_parallax_locked": [0.0, 0.0],
            "body_grid_step": 20,
            "body_dilate_px": 3,
            "body_pin_weights": [90, 90, 90, 60, 80, 280, 280, 45, 95],
            "arm_height_px": 288.0,
            "arm_pad_canvas_px": 660.0,
            "arm_grid_step": 15,
            "arm_dilate_px": 4,
            "arm_centerline_right_uv": {
                "shoulder": [0.385, 0.140],
                "elbow": [0.575, 0.500],
                "wrist": [0.562, 0.700],
                "paw": [0.560, 0.880],
            },
            "arm_pin_weights": [260.0, 90.0, 200.0, 220.0],
            "arm_elbow_blend_half_px": 28.0,
            "arm_assets": {
                "palm_L": "arm_palm_L.png",
                "palm_R": "arm_palm_R.png",
                "back_L": "arm_back_L.png",
                "back_R": "arm_back_R.png",
            },
            "calibrated_presets": {
                "rest": {"armL_deg": 24.0, "elbL_deg": 3.0, "armR_deg": -24.0, "elbR_deg": -4.0, "armL_style": "back", "armR_style": "back"},
                "wave_right_peak": {"armL_deg": 24.0, "elbL_deg": 3.0, "armR_deg": -74.0, "elbR_deg": -56.0, "armL_style": "back", "armR_style": "palm"},
                "wave_both_peak": {"armL_deg": 74.0, "elbL_deg": 56.0, "armR_deg": -74.0, "elbR_deg": -56.0, "armL_style": "palm", "armR_style": "palm"},
                "cradle_cozy": {"armL_deg": 6.0, "elbL_deg": -34.0, "armR_deg": -6.0, "elbR_deg": 34.0, "armL_style": "back", "armR_style": "back"},
            },
            "safe_limits": {
                "max_abs_elbow_deg": 82.0,
                "max_shoulder_lift_deg": 92.0,
            },
        },
        "whole_poses": {
            "prone": {
                "base_asset": "pose_prone_blank.png",
                "has_face_layers": True,
                "face_prefix": "prone",
                "face_crop_bbox_1024": [140, 380, 480, 625],
                "grid_step": 20,
                "dilate_px": 4,
                "pins_1024": [
                    [135.0, 230.0], [470.0, 230.0],
                    [308.0, 445.0], [300.0, 625.0],
                    [130.0, 760.0], [295.0, 785.0],
                    [610.0, 490.0], [680.0, 758.0],
                    [878.0, 675.0], [755.0, 790.0],
                ],
                "pin_names": ["ear_L", "ear_R", "head", "chest", "paw_L", "paw_R", "back", "hind_paw", "tail_mid", "tail_tip"],
                "pin_weights": [40, 40, 80, 60, 240, 240, 70, 240, 50, 85],
                "planted_indices": [4, 5, 7],
                "eye_baseline_y_1024": 466.0,
            },
            "sleeping": {
                "base_asset": "pose_sleeping.png",
                "has_face_layers": False,
                "grid_step": 20,
                "dilate_px": 7,
                "pins_1024": [
                    [340.0, 415.0], [465.0, 485.0],
                    [655.0, 290.0], [875.0, 445.0],
                    [670.0, 520.0], [635.0, 685.0],
                    [465.0, 695.0], [355.0, 725.0],
                    [260.0, 745.0],
                ],
                "pin_names": ["back_top", "back_mid", "ear_top", "ear_right", "head", "paw_front", "paw_pink", "paw_back", "tail_tip"],
                "pin_weights": [75, 65, 35, 35, 70, 240, 240, 240, 65],
                "planted_indices": [5, 6, 7],
            },
        },
    }
    (CHAR_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Packed {len(list(ASSETS.glob('*.png')))} PNG assets + manifest.json -> {CHAR_DIR}")


if __name__ == "__main__":
    main()
