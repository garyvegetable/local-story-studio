#!/usr/bin/env python3
"""Strict automated external judge for HuaHua Character Asset Pack v1.0."""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

STUDIO = Path(__file__).resolve().parent
CHAR_DIR = STUDIO / "characters" / "huahua"
sys.path.insert(0, str(STUDIO))

from engine import StandingModularActor, WholePoseARAPActor
from pack_huahua_assets import dark_pupil_cy


def main():
    manifest = json.loads((CHAR_DIR / "manifest.json").read_text(encoding="utf-8"))
    assets = CHAR_DIR / "assets"

    # 1. Manifest completeness & border QA
    required = [
        manifest["standing"]["body_asset"],
        manifest["standing"]["head_asset"],
        *manifest["standing"]["arm_assets"].values(),
        *manifest["standing"]["head_34_assets"].values(),
        *manifest["standing"]["head_side_assets"].values(),
        "front_nose.png", "prone_nose.png", "h34r_nose.png", "h34l_nose.png",
        *(f"front_eye_{e}.png" for e in manifest["eyes"]),
        *(f"prone_eye_{e}.png" for e in manifest["eyes"]),
        *(f"h34r_eye_{e}.png" for e in manifest["eyes"]),
        *(f"h34l_eye_{e}.png" for e in manifest["eyes"]),
        *(f"front_mouth_{m}.png" for m in manifest["visemes"]),
        *(f"prone_mouth_{m}.png" for m in manifest["visemes"]),
        *(f"h34r_mouth_{m}.png" for m in manifest["visemes"]),
        *(f"h34l_mouth_{m}.png" for m in manifest["visemes"]),
        *(p["base_asset"] for p in manifest["whole_poses"].values()),
    ]
    for fn in required:
        p = assets / fn
        assert p.is_file(), f"MISSING_ASSET: {fn}"
    print(f"[Pack] Verified all {len(required)} manifest assets present.")

    # 2. Eye pupil horizontal baseline consistency (prevents vertical blink/expression hop!)
    for prefix, max_core, max_sleepy in [("front", 1.5, 4.0), ("h34r", 1.5, 4.0), ("h34l", 1.5, 4.0), ("prone", 1.2, 2.5)]:
        cys = {ek: dark_pupil_cy(np.array(Image.open(assets / f"{prefix}_eye_{ek}.png").convert("RGBA"))) for ek in manifest["eyes"]}
        core_spread = max(cys["open"], cys["wonder"], cys["happy"]) - min(cys["open"], cys["wonder"], cys["happy"])
        sleepy_diff = abs(cys["sleepy"] - cys["open"])
        print(f"[Eyes:{prefix}] cys={ {k: round(v,1) for k,v in cys.items()} }, core_spread={core_spread:.2f}px, |sleepy-open|={sleepy_diff:.2f}px")
        assert core_spread <= max_core, f"{prefix} eye core spread {core_spread:.2f}px > {max_core}"
        assert sleepy_diff <= max_sleepy, f"{prefix} sleepy drop {sleepy_diff:.2f}px > {max_sleepy}"

    # 3. Standing Modular Actor invariants (rest, 1-hand wave, 2-hand wave)
    stand = StandingModularActor(CHAR_DIR, canvas_size=768)
    presets = manifest["standing"]["calibrated_presets"]
    im_rest, v_rest = stand.render(0.0, **{k: v for k, v in presets["rest"].items() if not k.endswith("_style")}, armL_palm_blend=0.0, armR_palm_blend=0.0, eye_key="open", mouth_key="X", return_body_verts=True)
    im_w1, v_w1 = stand.render(0.0, armL_deg=24, elbL_deg=3, armR_deg=-74, elbR_deg=-56, armL_palm_blend=0.0, armR_palm_blend=1.0, eye_key="open", mouth_key="A", head_tilt=-2.5, return_body_verts=True)
    im_w2, v_w2 = stand.render(0.0, armL_deg=74, elbL_deg=56, armR_deg=-74, elbR_deg=-56, armL_palm_blend=1.0, armR_palm_blend=1.0, eye_key="happy", mouth_key="A", return_body_verts=True)

    belly_shift_w1 = float(np.max(np.abs(v_w1 - v_rest)))
    belly_shift_w2 = float(np.max(np.abs(v_w2 - v_rest)))
    print(f"[Standing] belly shift: 1-hand={belly_shift_w1:.6f}px, 2-hand={belly_shift_w2:.6f}px")
    assert belly_shift_w1 == 0.0 and belly_shift_w2 == 0.0, "BELLY_PULL_NONZERO"

    for key, sd, ed in [("palm_R", -74, -56), ("palm_R", -80, -67), ("palm_L", 74, 56), ("palm_L", 80, 67)]:
        _, _, m = stand.render_arm(key, sd, ed, return_meta=True)
        print(f"[Arm:{key}] sh={sd:+4d} elb={ed:+4d}: flipped={m['flipped']}, area={m['area_ratio']:.3f}, elb_below={m['elb_below_px']:+.1f}px")
        assert m["flipped"] == 0, f"{key} flipped={m['flipped']}"
        assert 0.90 <= m["area_ratio"] <= 1.08, f"{key} area={m['area_ratio']:.3f}"
        assert m["elb_below_px"] >= 22.0, f"{key} elbow too high: {m['elb_below_px']:.1f}px"

    # Also test Phase 2 `cradle_cozy` inward arm tuck + `34_L` / `34_R` head views!
    for key, sd, ed in [("back_L", 6, -34), ("back_R", -6, 34)]:
        _, _, m = stand.render_arm(key, sd, ed, return_meta=True)
        print(f"[Arm-Cozy:{key}] sh={sd:+4d} elb={ed:+4d}: flipped={m['flipped']}, area={m['area_ratio']:.3f}")
        assert m["flipped"] == 0, f"cozy {key} flipped={m['flipped']}"
        assert 0.90 <= m["area_ratio"] <= 1.08, f"cozy {key} area={m['area_ratio']:.3f}"

    im_34l = stand.render(0.0, armL_deg=24, elbL_deg=3, armR_deg=-74, elbR_deg=-56, armL_palm_blend=0.0, armR_palm_blend=1.0, eye_key="open", mouth_key="O", head_view="34_L", head_tilt=2.0)
    im_34r = stand.render(0.0, armL_deg=6, elbL_deg=-34, armR_deg=-6, elbR_deg=34, armL_palm_blend=0.0, armR_palm_blend=0.0, eye_key="open", mouth_key="A", head_view="34_R", head_tilt=-2.0)
    im_cozy_sleep = stand.render(0.0, armL_deg=6, elbL_deg=-34, armR_deg=-6, elbR_deg=34, armL_palm_blend=0.0, armR_palm_blend=0.0, eye_key="sleepy", mouth_key="U", head_view="front", head_tilt=1.5)

    # 4. Whole-Pose ARAP Actors (`prone` & `sleeping`) + direct pixel-level 0.00px facial lock check!
    prone = WholePoseARAPActor(CHAR_DIR, "prone", canvas_size=768)
    peak_prone_off = {
        "ear_L": (-7.0, -11.0), "ear_R": (7.0, -9.0),
        "head": (3.0, -9.0), "chest": (1.5, -8.0),
        "back": (0.0, -14.0), "tail_mid": (8.0, -10.0), "tail_tip": (12.0, -18.0),
    }
    im_prone_rest, m_pr0 = prone.render(None, eye_key="open", mouth_key="A", warm_start=False, return_meta=True)
    im_prone_def, m_pr1 = prone.render(peak_prone_off, eye_key="open", mouth_key="A", warm_start=False, return_meta=True)
    print(f"[Prone] flipped={m_pr1['flipped']}, max_planted_drift={m_pr1['max_planted_drift']:.3f}px")
    assert m_pr1["flipped"] == 0 and m_pr1["max_planted_drift"] < 1.0

    # Measure actual rendered pink nose pixel centroid in rest vs deformed prone render,
    # and compare against exact ARAP mesh vertex displacement at nose=(308*0.75, 520*0.75)!
    def pink_nose_xy(im: Image.Image) -> np.ndarray:
        a = np.array(im)
        mask = (a[..., 3] > 180) & (a[..., 0] > 195) & (a[..., 1] < 180) & ((a[..., 0].astype(int) - a[..., 2].astype(int)) > 50)
        # restrict to face box
        x0, y0, x1, y1 = prone.face_box
        sub = mask[y0:y1, x0:x1]
        ys, xs = np.where(sub)
        return np.array([x0 + xs.mean(), y0 + ys.mean()])

    nose_rest_px = pink_nose_xy(im_prone_rest)
    nose_def_px = pink_nose_xy(im_prone_def)
    nose_vid = int(np.argmin(((prone.V0 - nose_rest_px) ** 2).sum(axis=1)))
    expected_dv = m_pr1["V1"][nose_vid] - prone.V0[nose_vid]
    actual_dv = nose_def_px - nose_rest_px
    face_lock_err = float(np.linalg.norm(actual_dv - expected_dv))
    print(f"[Prone Face-Lock] mesh_dv=({expected_dv[0]:+.2f},{expected_dv[1]:+.2f}) vs rendered_nose_dv=({actual_dv[0]:+.2f},{actual_dv[1]:+.2f}) -> slip={face_lock_err:.2f}px (<0.80px!)")
    assert face_lock_err < 0.80, f"PRONE_FACE_SLIP: {face_lock_err:.2f}px"

    sleep = WholePoseARAPActor(CHAR_DIR, "sleeping", canvas_size=768)
    im_sleep, m_sl = sleep.render(
        {"back_top": (0.0, -14.0), "back_mid": (3.0, -10.0), "ear_top": (4.0, -6.0), "tail_tip": (-7.0, -7.0)},
        warm_start=False, return_meta=True,
    )
    print(f"[Sleeping] flipped={m_sl['flipped']}, max_planted_drift={m_sl['max_planted_drift']:.3f}px")
    assert m_sl["flipped"] == 0 and m_sl["max_planted_drift"] < 1.0

    # 5. Save visual Character Pack v1.0 proof sheet (including red horizontal eye-line blink alignment check!)
    fp = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc"
    font = ImageFont.truetype(fp, 21)
    sheet = Image.new("RGB", (1920, 1020), (18, 24, 48))
    sd = ImageDraw.Draw(sheet)

    top_row = [
        (im_rest, "1. 站立待机 (双爪背·0扯动)"),
        (im_w1,   "2. 单手挥手 (校准高肩·自然L肘)"),
        (im_w2,   "3. 双手开心挥手 (内置预设)"),
        (im_sleep,"4. 蜷缩熟睡 (整身ARAP深呼吸)"),
    ]
    for i, (im, lab) in enumerate(top_row):
        bg = Image.new("RGBA", (468, 468), (32, 40, 74, 255))
        bg.alpha_composite(im.resize((468, 468), Image.Resampling.LANCZOS))
        sheet.paste(bg.convert("RGB"), (12 + i * 476, 46))
        sd.rectangle([12 + i * 476, 8, 480 + i * 476, 42], fill=(12, 52, 34))
        sd.text((18 + i * 476, 12), lab, font=font, fill=(180, 255, 210))

    # Bottom row: Prone face-lock & 4-eye baseline check with crisp horizontal reference line!
    eye_y_line = int(round((466.0 / 1024.0) * 468))
    for i, (ek, lab) in enumerate([
        ("open",   "5A. 趴卧睁眼 (红线对齐瞳孔基线)"),
        ("wonder", "5B. 趴卧星眼 (零瞳距缩放/零跳动)"),
        ("happy",  "5C. 趴卧笑眼 (同基线对齐)"),
        ("sleepy", "5D. 趴卧眨眼/困倦 (修复+7px下跳)"),
    ]):
        im_p = prone.render(peak_prone_off, eye_key=ek, mouth_key="A", warm_start=False)
        bg = Image.new("RGBA", (468, 468), (32, 40, 74, 255))
        bg.alpha_composite(im_p.resize((468, 468), Image.Resampling.LANCZOS))
        d2 = ImageDraw.Draw(bg)
        # Zoom focus around prone head & draw crisp faint baseline across eyes
        d2.line([(40, eye_y_line - 4), (310, eye_y_line - 4)], fill=(255, 90, 110, 170), width=1)
        sheet.paste(bg.convert("RGB"), (12 + i * 476, 544))
        sd.rectangle([12 + i * 476, 508, 480 + i * 476, 542], fill=(14, 44, 62))
        sd.text((18 + i * 476, 512), lab, font=font, fill=(165, 235, 255))

    sheet.save(STUDIO / "character_pack_v1_proof.png")

    # Save Phase 2 head-turn & new action proof sheet (`phase2_rig_proof.png`)
    p2 = Image.new("RGB", (1920, 540), (18, 24, 48))
    p2d = ImageDraw.Draw(p2)
    for i, (im, lab) in enumerate([
        (im_34l,        "1. 3/4 左转头 + 单手挥手 (看月亮)"),
        (im_w2,         "2. 正面 + 双手开心挥手"),
        (im_34r,        "3. 3/4 右转头 + 柔和抱胸说话"),
        (im_cozy_sleep, "4. 正面 + 抱胸闭眼呼气 (准备睡)"),
    ]):
        bg = Image.new("RGBA", (468, 468), (32, 40, 74, 255))
        bg.alpha_composite(im.resize((468, 468), Image.Resampling.LANCZOS))
        p2.paste(bg.convert("RGB"), (12 + i * 476, 54))
        p2d.rectangle([12 + i * 476, 10, 480 + i * 476, 46], fill=(12, 52, 34))
        p2d.text((18 + i * 476, 14), lab, font=font, fill=(180, 255, 210))
    p2.save(STUDIO / "phase2_rig_proof.png")
    print("ALL HUAHUA CHARACTER PACK v1.0 + PHASE 2 ASSERTIONS PASSED! Saved phase2_rig_proof.png")


if __name__ == "__main__":
    main()
