#!/usr/bin/env python3
"""20s Chinese B9 Whiteboard MVP renderer using Stickman Free Studio's MIT core.
- Single-pen SerialPen queue from scripts/b9_sketch_kit.py (verified peak_simultaneous_writing == 1)
- Native 1920x1080 (board 1280x720 scaled by 1.5, supersampled 2x -> crisp anti-aliased strokes)
- Chinese hand-drawn labels & captions via cjk_fonts.py (HanziPen SC / Hannotate SC)
- Driven entirely by timings.json produced by scripts/edge-tts-narrate.mjs
"""
import json
import math
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from b9_sketch_kit import (
    CANVAS_BG, CAP_GRAY, GRAY, INK, RED, SEL_BLUE,
    SerialPen, draw_cursor, draw_handles, draw_stroke, ease_in_out, lerp, make_circle,
)
from cjk_fonts import load_cjk_font, verify_font_info

W, H = 1920, 1080
BOARD_W, BOARD_H = 1280, 720
SCALE = 1.5
FPS = 30
BLUE = (52, 112, 208)


def draw_cjk_label(draw: ImageDraw.ImageDraw, text: str, cx: float, cy: float, size: int, color, alpha: float, font_preset: str = "hand"):
    if alpha <= 0.01:
        return
    font = load_cjk_font(round(size * SCALE), preset=font_preset)
    rgba = (*color[:3], round(255 * max(0.0, min(1.0, alpha))))
    draw.text((round(cx * SCALE), round(cy * SCALE)), text, font=font, fill=rgba, anchor="mm")


def draw_caption_bar(img: Image.Image, text: str, alpha: float = 1.0):
    if not text or alpha <= 0.01:
        return
    font = load_cjk_font(round(32 * SCALE), preset="hand")
    d = ImageDraw.Draw(img, "RGBA")
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    if tw > W * 0.88:
        raise ValueError(f"Chinese caption exceeds safe width ({tw}px > {W*0.88:.0f}px): {text}")
    rgba = (*CAP_GRAY, round(255 * max(0.0, min(1.0, alpha))))
    d.text((W // 2, round(654 * SCALE)), text, font=font, fill=rgba, anchor="mm")


def build_scene_strokes(shots_map: dict):
    """Build single-pen stroke schedule for all 4 scenes bound to exact shot timings."""
    strokes = []
    labels = []  # (scene, gid, text, cx, cy, size, color, t_start, t_fade, preset)

    # --- Scene 1: Bed, awake stickman, clock 23:59 ---
    s1 = shots_map[1]
    t0, t1 = s1["start"], s1["end"]
    p1 = SerialPen(strokes, scene=1, t0=t0 + 0.05)
    # Bed frame & pillow
    p1.add_path("bed", [(220, 430), (660, 430)], 0.35, color=INK, role="scenery")
    p1.add_path("bed", [(220, 430), (220, 505)], 0.16, color=INK, role="scenery")
    p1.add_path("bed", [(660, 430), (660, 505)], 0.16, color=INK, role="scenery")
    p1.add_path("pillow", [(235, 425), (320, 392), (345, 425)], 0.24, color=INK, role="object")
    # Blanket dome
    p1.add_path("blanket", [(355, 428), (430, 385), (565, 390), (640, 428)], 0.35, color=BLUE, role="object")
    # Stickman head lying awake + wide eyes
    p1.add_path("head", make_circle(315, 355, 34, 34, seed=1), 0.30, color=INK, role="contour")
    p1.add_path("eyes", make_circle(304, 350, 6, 7, seed=2), 0.10, color=INK, role="detail")
    p1.add_path("eyes", make_circle(328, 350, 6, 7, seed=3), 0.10, color=INK, role="detail")
    p1.add_path("mouth", [(306, 372), (316, 369), (326, 372)], 0.09, color=INK, role="detail")
    # Clock on right
    p1.add_path("clock", make_circle(920, 265, 92, 92, seed=4), 0.42, color=INK, role="contour")
    p1.add_path("clock_hand", [(920, 265), (920, 200)], 0.16, color=RED, role="detail")
    p1.add_path("clock_hand", [(920, 265), (962, 240)], 0.15, color=RED, role="detail")
    # Lightning/awake zaps above head
    p1.add_path("zap", [(265, 300), (250, 275), (272, 275), (258, 250)], 0.16, color=RED, role="detail")
    p1.add_path("zap", [(368, 298), (382, 273), (362, 273), (376, 248)], 0.16, color=RED, role="detail")
    labels.append((1, "clock_lbl", "23:59", 920, 395, 38, RED, t0 + 1.6, 0.35, "marker"))
    labels.append((1, "title_lbl", "大脑：完全不想关机！", 640, 118, 44, INK, t0 + 2.3, 0.4, "hand"))

    # --- Scene 2: Exam card metaphor + marquee drag ---
    s2 = shots_map[2]
    t0, t1 = s2["start"], s2["end"]
    p2 = SerialPen(strokes, scene=2, t0=t0 + 0.05)
    # Left box: "睡觉"
    p2.add_path("box_sleep", [(175, 220), (455, 220), (455, 390), (175, 390), (175, 220)], 0.55, color=INK, role="contour")
    # Arrow
    p2.add_path("arrow", [(500, 305), (725, 305)], 0.30, color=RED, role="contour")
    p2.add_path("arrow_tip", [(700, 282), (732, 305), (700, 328)], 0.18, color=RED, role="contour")
    # Right box: "倒计时考核"
    p2.add_path("box_exam", [(775, 210), (1095, 210), (1095, 405), (775, 405), (775, 210)], 0.58, color=RED, role="contour")
    # Checkmark lines inside exam box
    p2.add_path("exam_line", [(825, 345), (1045, 345)], 0.18, color=GRAY, role="detail")
    p2.add_path("exam_line", [(825, 375), (985, 375)], 0.15, color=GRAY, role="detail")
    # Worried stickman underneath pointing
    p2.add_path("hero2", make_circle(315, 470, 28, 28, seed=5), 0.25, color=INK, role="contour")
    p2.add_path("hero2", [(315, 498), (315, 558)], 0.15, color=INK, role="contour")
    p2.add_path("hero2", [(315, 515), (370, 488)], 0.12, color=INK, role="object")
    p2.add_path("hero2", [(315, 515), (275, 535)], 0.12, color=INK, role="object")
    labels.append((2, "s2_h", "睡觉变成了 KPI？", 640, 120, 44, INK, t0 + 0.35, 0.35, "hand"))
    labels.append((2, "s2_l", "本来是休息", 315, 305, 36, INK, t0 + 0.75, 0.30, "hand"))
    labels.append((2, "s2_r", "倒计时考核！", 935, 278, 38, RED, t0 + 1.55, 0.30, "marker"))
    labels.append((2, "s2_sub", "“还剩 5 小时 20 分……”", 935, 465, 30, GRAY, t0 + 2.40, 0.35, "hand"))

    # --- Scene 3: Alert gauge spiking + heart line ---
    s3 = shots_map[3]
    t0, t1 = s3["start"], s3["end"]
    p3 = SerialPen(strokes, scene=3, t0=t0 + 0.05)
    # Alert gauge semicircle
    arc = [(380 + math.cos(math.radians(a)) * 165, 405 - math.sin(math.radians(a)) * 165) for a in range(180, -1, -6)]
    p3.add_path("gauge", arc, 0.45, color=INK, role="contour")
    p3.add_path("gauge_base", [(200, 405), (560, 405)], 0.25, color=INK, role="scenery")
    # Needle spiked red right
    p3.add_path("needle", [(380, 405), (510, 290)], 0.22, color=RED, role="contour")
    p3.add_path("needle_hub", make_circle(380, 405, 11, 11, seed=6), 0.12, color=RED, role="detail")
    # Right side: Heartbeat EKG line
    ekg = [(670, 345), (750, 345), (780, 300), (805, 395), (835, 215), (868, 425), (900, 325), (930, 345), (1035, 345)]
    p3.add_path("ekg", ekg, 0.65, color=RED, role="contour")
    # Small heart outline above EKG
    p3.add_path("heart", [(855, 195), (825, 165), (805, 185), (855, 228), (905, 185), (885, 165), (855, 195)], 0.36, color=RED, role="object")
    labels.append((3, "s3_h", "大脑误以为：有危险！", 640, 112, 44, RED, t0 + 0.35, 0.35, "marker"))
    labels.append((3, "s3_g", "清醒警报 100%", 380, 468, 34, RED, t0 + 1.10, 0.30, "hand"))
    labels.append((3, "s3_e", "心跳加速", 855, 468, 34, INK, t0 + 1.95, 0.30, "hand"))

    # --- Scene 4: Cross out forcing, calm wave + sleeping stickman ---
    s4 = shots_map[4]
    t0, t1 = s4["start"], s4["end"]
    p4 = SerialPen(strokes, scene=4, t0=t0 + 0.05)
    # Left box: crossed out "强迫入睡"
    p4.add_path("bad_box", [(175, 240), (470, 240), (470, 380), (175, 380), (175, 240)], 0.42, color=GRAY, role="object")
    p4.add_path("bad_x", [(195, 255), (450, 365)], 0.18, color=RED, role="contour")
    p4.add_path("bad_x", [(450, 255), (195, 365)], 0.18, color=RED, role="contour")
    # Arrow to calm side
    p4.add_path("s4_arrow", [(515, 310), (655, 310)], 0.25, color=BLUE, role="contour")
    p4.add_path("s4_arrow", [(632, 290), (660, 310), (632, 330)], 0.16, color=BLUE, role="contour")
    # Peaceful sleeping stickman + curved closed eyes + Zzz
    p4.add_path("s4_bed", [(715, 410), (1095, 410)], 0.28, color=INK, role="scenery")
    p4.add_path("s4_blanket", [(830, 408), (915, 360), (1045, 368), (1085, 408)], 0.30, color=BLUE, role="object")
    p4.add_path("s4_head", make_circle(785, 355, 34, 34, seed=7), 0.28, color=INK, role="contour")
    p4.add_path("s4_eye", [(766, 354), (778, 360)], 0.08, color=INK, role="detail")
    p4.add_path("s4_eye", [(792, 354), (804, 360)], 0.08, color=INK, role="detail")
    p4.add_path("s4_smile", [(775, 372), (785, 379), (795, 372)], 0.10, color=INK, role="detail")
    # Soft wave below
    wave = [(715 + i * 19, 470 + math.sin(i * 0.75) * 14) for i in range(21)]
    p4.add_path("wave", wave, 0.38, color=BLUE, role="detail")
    labels.append((4, "s4_h", "今晚只做一件事", 640, 118, 44, INK, t0 + 0.35, 0.35, "hand"))
    labels.append((4, "s4_b", "强迫入睡", 322, 310, 38, GRAY, t0 + 0.65, 0.25, "hand"))
    labels.append((4, "s4_ok", "只闭眼 · 放轻松", 905, 250, 36, BLUE, t0 + 1.50, 0.35, "hand"))
    labels.append((4, "s4_z", "Z z z", 845, 305, 32, BLUE, t0 + 2.50, 0.35, "marker"))

    return strokes, labels


def find_active_scene(shots: list, t: float) -> dict:
    for s in shots:
        if s["start"] <= t < s["end"]:
            return s
    return shots[-1]


def find_active_caption(captions: list, t: float) -> str:
    for c in captions:
        if c["start"] <= t <= c["end"]:
            return c["text"]
    return ""


def render(project_dir: Path):
    timings = json.loads((project_dir / "timings.json").read_text(encoding="utf-8"))
    duration = float(timings["duration"])
    shots = timings["shots"]
    captions = timings["captions"]
    shots_map = {s["shot"]: s for s in shots}

    print("Font check:", json.dumps(verify_font_info("hand"), ensure_ascii=False))
    strokes, labels = build_scene_strokes(shots_map)

    # Save schedule for b9_check_stroke_schedule.py validation
    schedule_path = project_dir / "b9_schedule.json"
    serializable = [
        {"id": s["id"], "scene": s["scene"], "gid": s["gid"], "start": s["start"], "end": s["end"]}
        for s in strokes
    ]
    schedule_path.write_text(json.dumps({"strokes": serializable}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Verify zero simultaneous writing overlap!
    check = subprocess.run(
        [sys.executable, str(ROOT / "scripts/b9_check_stroke_schedule.py"), str(schedule_path)],
        capture_output=True, text=True,
    )
    print("Stroke schedule check:", check.stdout.strip())
    if check.returncode != 0:
        raise RuntimeError(f"Stroke overlap detected!\n{check.stdout}\n{check.stderr}")

    silent_mp4 = project_dir / "silent.mp4"
    frames_dir = project_dir / "qc_frames"
    frames_dir.mkdir(exist_ok=True)
    total_frames = int(math.ceil(duration * FPS))

    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
            "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            str(silent_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    sample_times = [2.6, 7.2, 12.2, max(0.5, duration - 1.5)]
    sample_idx = {round(st * FPS): i for i, st in enumerate(sample_times)}
    s2_start = shots_map[2]["start"]

    for f in range(total_frames):
        t = f / FPS
        active = find_active_scene(shots, t)
        sid = active["shot"]

        img = Image.new("RGBA", (W, H), (*CANVAS_BG, 255))
        d = ImageDraw.Draw(img, "RGBA")

        # Draw scene strokes via official b9_sketch_kit.draw_stroke
        active_nib = None
        for st in strokes:
            if st["scene"] != sid:
                continue
            nib = draw_stroke(d, st, t, offset=(0, 0), ss=1, scale=SCALE)
            if nib is not None:
                active_nib = nib

        # Subtle editor selection marquee on scene 2 exam box once drawn!
        if sid == 2 and s2_start + 2.2 <= t <= s2_start + 3.7:
            ov = Image.new("RGBA", (BOARD_W, BOARD_H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov, "RGBA")
            draw_handles(od, (775, 210, 320, 195), ss=1)
            u = ease_in_out((t - (s2_start + 2.2)) / 1.0)
            cx = lerp(455, 935, u)
            cy = lerp(310, 310, u) - math.sin(u * math.pi) * 28
            draw_cursor(od, cx, cy, mode="arrow", ss=1)
            img.alpha_composite(ov.resize((W, H), Image.Resampling.LANCZOS))

        # Draw Chinese hand-drawn whiteboard labels with soft fade-in
        for (l_scene, _, text, cx, cy, size, color, ts, fade, preset) in labels:
            if l_scene != sid or t < ts:
                continue
            alpha = min(1.0, (t - ts) / max(0.05, fade))
            draw_cjk_label(d, text, cx, cy, size, color, alpha, preset)

        # Subtle pen tip dot when actively drawing
        if active_nib is not None:
            nx, ny = active_nib[0] * SCALE, active_nib[1] * SCALE
            r = 5.5
            d.ellipse((nx - r, ny - r, nx + r, ny + r), fill=(*RED, 220))

        # Subtle bottom divider hairline + Chinese single-line caption
        d.line([(round(140 * SCALE), round(615 * SCALE)), (round(1140 * SCALE), round(615 * SCALE))], fill=(228, 228, 222, 255), width=2)
        cap = find_active_caption(captions, t)
        draw_caption_bar(img, cap)

        rgb = img.convert("RGB")
        if f in sample_idx:
            rgb.save(frames_dir / f"frame_{sample_idx[f]+1}_s{sid}_{t:.1f}s.png")
        ff.stdin.write(rgb.tobytes())

    ff.stdin.close()
    rc = ff.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {rc}")
    print(json.dumps({"silent_mp4": str(silent_mp4), "duration": duration, "frames": total_frames}))


if __name__ == "__main__":
    render(Path(sys.argv[1]))
