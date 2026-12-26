#!/usr/bin/env python3
"""Phase 2 Showcase: 16.40s 4-shot 1080p multi-framing HuaHua bedtime finale.

Showcases all Phase 2 upgrades on HuaHua Character Pack v1.0 (`characters/huahua/manifest.json`):
  - Shot 1 (0.00-4.85s, Medium-Wide): 3/4_L looking at moon + 1-hand wave -> blink-turn -> front 2-hand wave!
  - Shot 2 (4.85-9.65s, Chest-Up Close-Up 1.38x): 3/4_R cozy cradle talking -> blink-turn -> front sleepy exhale!
  - Shot 3 (9.65-12.75s, Cozy Prone Medium-Close): 0.17px locked prone talking + 1 gentle blink!
  - Shot 4 (12.75-16.40s, Sleeping Close-Up): Curled sleeping deep lullaby breathing + warm fireflies!
"""
from __future__ import annotations
import json, math, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

STUDIO = Path(__file__).resolve().parent
SRC_5MIN = STUDIO.parent / "star-postman-5min"
CHAR_DIR = STUDIO / "characters" / "huahua"
sys.path.insert(0, str(STUDIO))

from engine import StandingModularActor, WholePoseARAPActor
from render_phase1_proof import (
    FONT_PATH, W, H, smooth, make_caption_pill,
    build_night_sky_base, build_cloud_band, build_standing_floor,
    build_bed_foreground, draw_twinkles_and_fireflies,
)

T0 = 368.80
DUR = 16.40
FPS = 30
N_FRAMES = round(DUR * FPS)

# Exact character-level 8-viseme map for the 16.4s bedtime finale
CHAR_VISEMES = {
    "晚": ["U", "A"], "安": ["A"], "啦": ["F", "A"], "花": ["U", "A"],
    "小": ["I", "A", "O"], "星": ["F", "I"], "陪": ["M", "E", "I"], "着": ["F", "E"],
    "你": ["I"], "慢": ["M", "A"], "闭": ["M", "I"], "上": ["F", "A"],
    "眼": ["I", "A"], "呼": ["U", "O"], "桃": ["A", "O"], "子": ["F", "I"],
    "妹": ["M", "E", "I"], "做": ["F", "U", "O"], "个": ["E"], "香": ["F", "I", "A"],
    "甜": ["I", "A"], "的": ["E"], "好": ["A", "O"], "梦": ["M", "O"], "吧": ["M", "A"],
}

CLAUSES = [
    (0.25, 4.70, "晚安啦，花花，小星星陪着你"),
    (4.95, 8.35, "慢慢闭上眼，呼——"),
    (10.15, 12.60, "晚安啦，桃子妹妹"),
    (12.80, 15.80, "做个香香甜甜的好梦吧。"),
]


def build_visemes() -> list[str]:
    timings = json.loads((SRC_5MIN / "timings.json").read_text(encoding="utf-8"))
    words = [w for w in timings["words"] if T0 - 0.1 <= w["start"] <= T0 + DUR]
    events = []
    for w in words:
        ch = w.get("text", w.get("word", "")).strip()
        ws = max(0.0, w["start"] - T0)
        we = max(ws + 0.08, w["end"] - T0)
        seq = CHAR_VISEMES.get(ch, ["E"])
        lead = 0.04
        span = we - ws
        if seq[0] == "M" and len(seq) > 1:
            t_a = max(0.0, ws - lead)
            t_b = min(we, t_a + min(0.085, span * 0.35))
            events.append((t_a, t_b, "M"))
            rem = seq[1:]
            step = max(0.04, (we - t_b) / len(rem))
            for i, v in enumerate(rem):
                events.append((t_b + i * step, t_b + (i + 1) * step, v))
        else:
            step = max(0.04, span / len(seq))
            for i, v in enumerate(seq):
                events.append((max(0.0, ws - lead) + i * step, ws + (i + 1) * step, v))

    vis = ["X"] * N_FRAMES
    for fi in range(N_FRAMES):
        t = fi / FPS
        for ta, tb, v in events:
            if ta <= t < tb:
                vis[fi] = v
                break
    return vis


def main():
    t_start = time.time()
    visemes = build_visemes()
    audio_slice = STUDIO / "phase2_audio.wav"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{T0:.2f}", "-t", f"{DUR:.2f}",
        "-i", str(SRC_5MIN / "mixed_5min.wav"),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(audio_slice),
    ], check=True)

    stand_actor = StandingModularActor(CHAR_DIR, canvas_size=768)
    prone_actor = WholePoseARAPActor(CHAR_DIR, "prone", canvas_size=768)
    sleep_actor = WholePoseARAPActor(CHAR_DIR, "sleeping", canvas_size=768)

    sky_base = build_night_sky_base()
    clouds_back = build_cloud_band(101, 610, (44, 50, 94, 200))
    clouds_front = build_cloud_band(202, 700, (56, 60, 106, 225))
    stand_floor = build_standing_floor()
    bed_floor = build_bed_foreground()
    dip_dark = Image.new("RGBA", (W, H), (14, 18, 38, 255))

    rng = np.random.default_rng(77)
    stars = np.column_stack([rng.uniform(70, W - 70, 36), rng.uniform(45, 470, 36), rng.uniform(1.8, 3.6, 36), rng.uniform(0, 6.28, 36)])
    flies = np.column_stack([rng.uniform(160, W - 160, 14), rng.uniform(280, 820, 14), rng.uniform(3.2, 5.8, 14), rng.uniform(0.6, 1.3, 14), rng.uniform(0, 6.28, 14)])
    pills = [(a, b, make_caption_pill(txt)) for a, b, txt in CLAUSES]

    def render_shot1(t: float, vis_ch: str) -> Image.Image:
        """0.00-4.85s Medium-Wide: 3/4_L gazing at moon + 1-hand wave -> blink-turn -> front 2-hand happy wave!"""
        omega = 2.0 * math.pi / 3.0
        # Right arm lifts smoothly from 0.25s; left arm joins for joyful 2-hand wave after blink-turn at 2.35s!
        wR = smooth((t - 0.25) / 0.65)
        wL = smooth((t - 2.35) / 0.65)
        osc = math.sin(t * 4.8)
        armR_deg = -24.0 - wR * (50.0 + 5.5 * math.sin(t * 4.8 + 0.3))
        elbR_deg = -4.0 - wR * (52.0 + 10.0 * osc)
        armL_deg = 24.0 + wL * (50.0 + 5.5 * math.sin(t * 4.8 + 0.8))
        elbL_deg = 3.0 + wL * (52.0 + 10.0 * math.sin(t * 4.8 + 0.5))

        # Calm eye acting + blink-masked turn from 3/4_L -> front at t=2.20..2.35s!
        head_view = "34_L" if t < 2.28 else "front"
        if 2.20 <= t < 2.35:
            eye_key = "happy"
        elif t >= 4.05:
            eye_key = "happy"
        else:
            eye_key = "open"
        # Subtle anticipatory nod dip during the blink-turn
        turn_dip = math.sin(math.pi * smooth((t - 2.16) / 0.26)) if 2.16 <= t <= 2.42 else 0.0
        tilt = (2.5 if head_view == "34_L" else 0.0) + 2.6 * math.sin(0.5 * omega * (t - 0.14)) - 2.5 * turn_dip

        body_im = stand_actor.render(
            t,
            armL_deg=armL_deg, elbL_deg=elbL_deg,
            armR_deg=armR_deg, elbR_deg=elbR_deg,
            armL_palm_blend=smooth((wL - 0.16) / 0.34),
            armR_palm_blend=smooth((wR - 0.16) / 0.34),
            eye_key=eye_key, mouth_key=vis_ch,
            head_view=head_view, head_tilt=tilt,
        )
        cam = sky_base.copy()
        cam.alpha_composite(clouds_back, (int(round(-t * 9)), 0))
        cam.alpha_composite(clouds_front, (int(round(-t * 17)), 0))
        cam.alpha_composite(stand_floor)
        draw_twinkles_and_fireflies(cam, t, stars, flies)
        cw = int(round(780 * (1.00 + 0.06 * smooth(t / 4.85))))
        cam.alpha_composite(body_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2, int(round(922 - cw * 0.935))))
        return cam

    def render_shot2(t: float, vis_ch: str) -> Image.Image:
        """4.85-9.65s Intimate Chest-Up Close-Up (1.38x): 3/4_R cozy cradle -> blink-turn -> front sleepy exhale!"""
        lt = t - 4.85
        omega = 2.0 * math.pi / 3.4
        # Cozy inward-tucked arms breathing gently
        br = math.sin(omega * lt)
        armL_deg = 6.0 + 2.5 * br
        elbL_deg = -34.0 - 3.5 * br
        armR_deg = -6.0 - 2.5 * br
        elbR_deg = 34.0 + 3.5 * br

        # Start looking 3/4_R gently, blink-turn to front at t=6.55s, then gently close eyes for "呼——" exhale!
        head_view = "34_R" if t < 6.62 else "front"
        if t < 6.54:
            eye_key = "open"
        elif t < 8.20:
            eye_key = "sleepy"
        else:
            eye_key = "happy"
        tilt = (-2.2 if head_view == "34_R" else 1.2) + 1.8 * math.sin(0.5 * omega * lt)

        body_im = stand_actor.render(
            t,
            armL_deg=armL_deg, elbL_deg=elbL_deg,
            armR_deg=armR_deg, elbR_deg=elbR_deg,
            armL_palm_blend=0.0, armR_palm_blend=0.0,
            eye_key=eye_key, mouth_key=vis_ch,
            head_view=head_view, head_tilt=tilt,
        )
        cam = sky_base.copy()
        cam.alpha_composite(clouds_back, (int(round(-t * 9 - 80)), 0))
        cam.alpha_composite(clouds_front, (int(round(-t * 17 - 120)), 0))
        draw_twinkles_and_fireflies(cam, t, stars, flies)
        # Warm chest-up close-up framing (1.38x -> 1.44x slow push-in, centered on face & cozy tucked paws!)
        cw = int(round(1080 * (1.00 + 0.045 * smooth(lt / 4.80))))
        # Place head comfortably in upper-middle frame (chin near y=565, tucked paws visible at bottom!)
        cam.alpha_composite(body_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2, int(round(1155 - cw * 0.96))))
        return cam

    def render_shot3(t: float, vis_ch: str) -> Image.Image:
        """9.65-12.75s Cozy Medium-Close Prone: 0.17px locked face, steady warm eyes + 1 gentle blink!"""
        lt = t - 9.65
        omega = 2.0 * math.pi / 3.2
        br = math.sin(omega * lt)
        tw = math.sin(omega * (lt - 0.25))
        eye_key = "happy" if (11.08 <= t < 11.24 or t >= 12.15) else "open"
        cat_im = prone_actor.render(
            {
                "ear_L": (-2.5 * br, -5.5 * br),
                "ear_R": (2.5 * br, -5.5 * br),
                "head": (1.5 * math.sin(0.5 * omega * lt), -5.0 * br),
                "chest": (1.0 * math.sin(0.5 * omega * lt), -5.0 * br),
                "back": (0.0, -10.0 * br),
                "tail_mid": (7.0 * tw, -8.5 * tw),
                "tail_tip": (11.0 * tw, -16.0 * tw - 4.0),
            },
            eye_key=eye_key, mouth_key=vis_ch, warm_start=True,
        )
        cam = sky_base.copy()
        cam.alpha_composite(clouds_back, (int(round(-t * 9)), 0))
        cam.alpha_composite(clouds_front, (int(round(-t * 17)), 0))
        cam.alpha_composite(bed_floor)
        draw_twinkles_and_fireflies(cam, t, stars, flies)
        cw = int(round(900 * (1.00 + 0.045 * smooth(lt / 3.10))))
        pan_x = int(round(-12 + 22 * smooth(lt / 3.10)))
        cam.alpha_composite(cat_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2 + pan_x, int(round(945 - cw * 0.86))))
        return cam

    def render_shot4(t: float) -> Image.Image:
        """12.75-16.40s Intimate Sleeping Close-Up: deep 3.6s lullaby breath + warm fireflies + fade-out!"""
        lt = t - 12.75
        omega = 2.0 * math.pi / 3.6
        br = math.sin(omega * lt)
        ear_t = 3.5 * math.exp(-((lt - 1.5) / 0.25) ** 2)
        cat_im = sleep_actor.render(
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
        cam = sky_base.copy()
        cam.alpha_composite(clouds_back, (int(round(-t * 9)), 0))
        cam.alpha_composite(clouds_front, (int(round(-t * 17)), 0))
        cam.alpha_composite(bed_floor)
        draw_twinkles_and_fireflies(cam, t, stars, flies)
        cw = int(round(940 * (1.00 + 0.06 * smooth(lt / 3.65))))
        cam.alpha_composite(cat_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2, int(round(950 - cw * 0.82))))
        return cam

    silent_mp4 = STUDIO / "huahua_phase2_silent.mp4"
    final_mp4 = STUDIO / "huahua_phase2_showcase_1080p.mp4"
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
            str(silent_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    cuts = [4.85, 9.65, 12.75]
    dip = 0.22
    for fi in range(N_FRAMES):
        t = fi / FPS
        vis_ch = visemes[fi]
        if t < cuts[0]:
            frame = render_shot1(t, vis_ch)
            if t > cuts[0] - dip:
                frame = Image.blend(frame, dip_dark, smooth((t - (cuts[0] - dip)) / dip))
        elif t < cuts[1]:
            frame = render_shot2(t, vis_ch)
            if t < cuts[0] + dip:
                frame = Image.blend(dip_dark, frame, smooth((t - cuts[0]) / dip))
            elif t > cuts[1] - dip:
                frame = Image.blend(frame, dip_dark, smooth((t - (cuts[1] - dip)) / dip))
        elif t < cuts[2]:
            frame = render_shot3(t, vis_ch)
            if t < cuts[1] + dip:
                frame = Image.blend(dip_dark, frame, smooth((t - cuts[1]) / dip))
            elif t > cuts[2] - dip:
                frame = Image.blend(frame, dip_dark, smooth((t - (cuts[2] - dip)) / dip))
        else:
            frame = render_shot4(t)
            if t < cuts[2] + dip:
                frame = Image.blend(dip_dark, frame, smooth((t - cuts[2]) / dip))

        if t > DUR - 0.70:
            frame = Image.blend(frame, dip_dark, smooth((t - (DUR - 0.70)) / 0.70) * 0.88)

        for a_t, b_t, pill in pills:
            if a_t <= t <= b_t:
                frame.alpha_composite(pill, ((W - pill.width) // 2, H - 102))

        ff.stdin.write(frame.convert("RGB").tobytes())
        if fi % 60 == 0 or fi == N_FRAMES - 1:
            print(f"Phase2 Rendered {fi + 1}/{N_FRAMES} (t={t:.2f}s) elapsed={time.time() - t_start:.1f}s", flush=True)

    ff.stdin.close()
    assert ff.wait() == 0, "ffmpeg encode failed"

    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(silent_mp4), "-i", str(audio_slice),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(final_mp4),
    ], check=True)
    print(f"Done in {time.time() - t_start:.1f}s! Saved {final_mp4}")


if __name__ == "__main__":
    main()
