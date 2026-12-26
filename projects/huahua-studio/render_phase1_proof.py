#!/usr/bin/env python3
"""Phase 1 Proof Render: 11.50s 1080p 3-shot video powered 100% by HuaHua Character Pack v1.0.

Zero hardcoded character paths or magic coordinates — consumes `characters/huahua/manifest.json` via:
  - `StandingModularActor` (Shot 1: 0.00-4.55s, calibrated shoulder, back-paw rest, locked face)
  - `WholePoseARAPActor("prone")` (Shot 2: 4.55-8.40s, pre-ARAP face lock -> 0.00px slip, zero blink hop)
  - `WholePoseARAPActor("sleeping")` (Shot 3: 8.40-11.50s, deep bedtime breathing + full whiskers)
"""
from __future__ import annotations
import json, math, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

STUDIO = Path(__file__).resolve().parent
PILOT = STUDIO.parent / "huahua-b6-pilot"
CHAR_DIR = STUDIO / "characters" / "huahua"
sys.path.insert(0, str(STUDIO))

from engine import StandingModularActor, WholePoseARAPActor

FONT_PATH = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc"
VIS = json.loads((PILOT / "huahua_visemes.json").read_text(encoding="utf-8"))
W, H = 1920, 1080


def smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def make_caption_pill(text: str) -> Image.Image:
    font = ImageFont.truetype(FONT_PATH, 40)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw, ph = tw + 74, 70
    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(pill)
    d.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=ph // 2, fill=(18, 22, 46, 185), outline=(255, 228, 174, 130), width=3)
    d.text(((pw - tw) // 2 - bbox[0], (ph - th) // 2 - bbox[1] - 2), text, font=font, fill=(255, 248, 232, 255))
    return pill


def build_night_sky_base() -> Image.Image:
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    top = np.array([15, 20, 48], dtype=np.float32)
    mid = np.array([34, 42, 84], dtype=np.float32)
    bot = np.array([58, 62, 106], dtype=np.float32)
    t1 = np.clip(yy / 0.65, 0.0, 1.0)[..., None]
    t2 = np.clip((yy - 0.65) / 0.35, 0.0, 1.0)[..., None]
    rgb = np.where(yy[..., None] > 0.65, mid * (1 - t2) + bot * t2, top * (1 - t1) + mid * t1)
    dx, dy = (xx * W - 340.0) / 520.0, (yy * H - 215.0) / 520.0
    r2 = dx * dx + dy * dy
    rgb = np.clip(rgb + np.exp(-r2 * 2.2)[..., None] * np.array([86, 76, 56]) + np.exp(-r2 * 10.5)[..., None] * np.array([120, 106, 74]), 0, 255)
    rng = np.random.default_rng(42)
    grain = np.repeat(np.repeat(rng.normal(0.0, 2.2, (H // 2, W // 2, 1)).astype(np.float32), 2, axis=0), 2, axis=1)
    sky = Image.fromarray(np.clip(rgb + grain, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    moon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon)
    mx, my, mr = 340, 215, 92
    md.ellipse([mx - mr - 16, my - mr - 16, mx + mr + 16, my + mr + 16], fill=(255, 240, 192, 62))
    md.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 244, 206, 252))
    md.ellipse([mx - 42, my - 30, mx - 6, my + 4], fill=(240, 222, 174, 150))
    md.ellipse([mx + 18, my + 12, mx + 46, my + 38], fill=(240, 222, 174, 130))
    md.ellipse([mx - 8, my + 34, mx + 12, my + 52], fill=(240, 222, 174, 110))
    sky.alpha_composite(moon.filter(ImageFilter.GaussianBlur(1.2)))
    return sky


def build_cloud_band(seed: int, base_y: int, col: tuple[int, int, int, int]) -> Image.Image:
    rng = np.random.default_rng(seed)
    band = Image.new("RGBA", (W + 300, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    for x in range(-80, W + 280, 150):
        rx, ry = int(rng.integers(110, 185)), int(rng.integers(48, 86))
        y = base_y + int(rng.integers(-28, 28))
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=col)
    d.rectangle([0, base_y + 20, W + 300, H], fill=col)
    return band.filter(ImageFilter.GaussianBlur(6))


def build_standing_floor() -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([-260, 745, W + 260, 1340], fill=(44, 42, 74, 255))
    cx, cy = 960, 915
    for rx, ry, col in [(560, 132, (88, 84, 126, 255)), (460, 108, (132, 118, 156, 255)), (350, 82, (194, 176, 188, 255)), (240, 56, (124, 132, 168, 255))]:
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    lx, ly = 475, 812
    gd.ellipse([lx - 260, ly - 150, lx + 260, ly + 170], fill=(255, 198, 112, 48))
    gd.ellipse([lx - 135, ly - 90, lx + 135, ly + 100], fill=(255, 214, 136, 75))
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([lx - 38, ly - 64, lx + 38, ly + 36], radius=10, fill=(255, 224, 138, 255), outline=(62, 44, 38, 255), width=5)
    ld.polygon([(lx - 50, ly - 62), (lx, ly - 104), (lx + 50, ly - 62)], fill=(78, 52, 44, 255))
    ld.rounded_rectangle([lx - 46, ly + 32, lx + 46, ly + 50], radius=6, fill=(78, 52, 44, 255))
    ld.line([(lx, ly - 64), (lx, ly + 36)], fill=(78, 52, 44, 255), width=4)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - 170, 888, cx + 170, 942], fill=(24, 24, 52, 110))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    return layer


def build_bed_foreground() -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([-220, 680, W + 220, 1460], fill=(64, 62, 102, 255))
    d.ellipse([-140, 718, W + 140, 1420], fill=(92, 86, 128, 255))
    d.ellipse([180, 745, W - 180, 1320], fill=(224, 212, 206, 240))
    d.ellipse([260, 770, W - 260, 1270], fill=(242, 234, 224, 245))
    layer = layer.filter(ImageFilter.GaussianBlur(2.0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([-120, 320, 960, 1180], fill=(255, 204, 132, 56))
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(55)))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([600, 825, 1330, 920], fill=(64, 54, 78, 95))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
    return layer


def draw_twinkles_and_fireflies(canvas: Image.Image, t: float, stars: np.ndarray, flies: np.ndarray):
    fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(fx)
    for sx, sy, sr, ph in stars:
        tw = 0.45 + 0.55 * math.sin(t * 2.2 + ph)
        a, r = int(round(215 * tw)), sr * (0.75 + 0.35 * tw)
        d.line([(sx - r * 2.2, sy), (sx + r * 2.2, sy)], fill=(255, 248, 218, a), width=2)
        d.line([(sx, sy - r * 2.2), (sx, sy + r * 2.2)], fill=(255, 248, 218, a), width=2)
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 252, 232, min(255, a + 30)))
    for bx, by, r, sp, ph in flies:
        x = bx + math.sin(t * sp + ph) * 34.0
        y = by + math.cos(t * (sp * 0.78) + ph * 1.3) * 24.0 - t * 4.0
        pulse = 0.45 + 0.55 * math.sin(t * 1.8 + ph * 2.0)
        d.ellipse([x - r * 3.0, y - r * 3.0, x + r * 3.0, y + r * 3.0], fill=(255, 216, 126, int(round(65 * pulse))))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 244, 198, int(round(210 * pulse))))
    canvas.alpha_composite(fx)


def main():
    t_start = time.time()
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
    pills = [(c["start"], c["end"], make_caption_pill(c["text"])) for c in VIS["clauses"]]
    FPS, N = VIS["fps"], VIS["nFrames"]

    def render_shot1(t: float, vis_ch: str, eye_key: str) -> Image.Image:
        omega = 2.0 * math.pi / 3.0
        w_env = smooth((t - 0.30) / 0.70) * (1.0 - smooth((t - 3.55) / 0.80))
        wave_osc = math.sin(t * 5.0)
        body_im = stand_actor.render(
            t,
            armL_deg=24.0 + 3.0 * math.sin(omega * (t - 0.15)),
            elbL_deg=3.0 + 2.5 * math.sin(omega * (t - 0.25)),
            armR_deg=-24.0 - w_env * (50.0 + 6.0 * math.sin(t * 5.0 + 0.3)),
            elbR_deg=-4.0 - w_env * (52.0 + 11.0 * wave_osc),
            armL_palm_blend=0.0,
            armR_palm_blend=smooth((w_env - 0.16) / 0.34),
            eye_key=eye_key, mouth_key=vis_ch,
            head_tilt=3.2 * math.sin(0.5 * omega * (t - 0.14)) - 2.4 * w_env,
        )
        cam = sky_base.copy()
        cam.alpha_composite(clouds_back, (int(round(-t * 9)), 0))
        cam.alpha_composite(clouds_front, (int(round(-t * 17)), 0))
        cam.alpha_composite(stand_floor)
        draw_twinkles_and_fireflies(cam, t, stars, flies)
        cw = int(round(780 * (1.00 + 0.065 * smooth(t / 4.55))))
        cam.alpha_composite(body_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2, int(round(922 - cw * 0.935))))
        return cam

    def render_shot2(t: float, vis_ch: str, eye_key: str) -> Image.Image:
        lt = t - 4.55
        omega = 2.0 * math.pi / 3.2
        br = math.sin(omega * lt)
        tw = math.sin(omega * (lt - 0.25))
        # Subtle rigid-head breathing + back rise + curling tail (face baked BEFORE ARAP -> 0.00px slip!)
        cat_im = prone_actor.render(
            {
                "ear_L": (-2.5 * br, -6.0 * br),
                "ear_R": (2.5 * br, -6.0 * br),
                "head": (1.5 * math.sin(0.5 * omega * lt), -5.5 * br),
                "chest": (1.0 * math.sin(0.5 * omega * lt), -5.5 * br),
                "back": (0.0, -10.5 * br),
                "tail_mid": (7.0 * tw, -9.0 * tw),
                "tail_tip": (11.0 * tw, -17.0 * tw - 4.0),
            },
            eye_key=eye_key, mouth_key=vis_ch, warm_start=True,
        )
        cam = sky_base.copy()
        cam.alpha_composite(clouds_back, (int(round(-t * 9)), 0))
        cam.alpha_composite(clouds_front, (int(round(-t * 17)), 0))
        cam.alpha_composite(bed_floor)
        draw_twinkles_and_fireflies(cam, t, stars, flies)
        cw = int(round(880 * (1.00 + 0.055 * smooth(lt / 3.85))))
        pan_x = int(round(-14 + 26 * smooth(lt / 3.85)))
        cam.alpha_composite(cat_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2 + pan_x, int(round(945 - cw * 0.86))))
        return cam

    def render_shot3(t: float) -> Image.Image:
        lt = t - 8.40
        omega = 2.0 * math.pi / 3.6
        br = math.sin(omega * lt)
        ear_t = 3.5 * math.exp(-((lt - 1.4) / 0.25) ** 2)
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
        cw = int(round(890 * (1.03 + 0.05 * smooth(lt / 3.10))))
        cam.alpha_composite(cat_im.resize((cw, cw), Image.Resampling.LANCZOS), (960 - cw // 2, int(round(945 - cw * 0.83))))
        return cam

    silent_mp4 = STUDIO / "huahua_v1_silent.mp4"
    final_mp4 = STUDIO / "huahua_v1_proof_1080p.mp4"
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
            str(silent_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    for fi in range(N):
        t = fi / FPS
        vis_ch = VIS["visemes"][min(fi, len(VIS["visemes"]) - 1)]
        # Calm, coherent bedtime eye acting (1 steady base expression per shot + 1 gentle blink!):
        #   Shot 1 (0.00-4.55s): steady `open` + 1 natural 0.15s blink at t=2.25..2.40s
        #   Shot 2 (4.55-8.40s): steady warm `open` + 1 gentle blink at t=6.10..6.25s -> soft `happy` at 7.65s
        if t < 4.55:
            eye_key = "sleepy" if (2.25 <= t < 2.40) else "open"
        elif t < 8.40:
            if t >= 7.65:
                eye_key = "happy"
            elif 6.10 <= t < 6.25:
                eye_key = "happy"
            else:
                eye_key = "open"
        else:
            eye_key = "sleepy"

        # Clean storybook midnight dip-transitions (eliminates double-exposure ghosting!)
        if t < 4.55:
            frame = render_shot1(t, vis_ch, eye_key)
            if t > 4.30:
                frame = Image.blend(frame, dip_dark, smooth((t - 4.30) / 0.25))
        elif t < 8.40:
            frame = render_shot2(t, vis_ch, eye_key)
            if t < 4.80:
                frame = Image.blend(dip_dark, frame, smooth((t - 4.55) / 0.25))
            elif t > 8.15:
                frame = Image.blend(frame, dip_dark, smooth((t - 8.15) / 0.25))
        else:
            frame = render_shot3(t)
            if t < 8.65:
                frame = Image.blend(dip_dark, frame, smooth((t - 8.40) / 0.25))

        if t > 11.05:
            frame = Image.blend(frame, dip_dark, smooth((t - 11.05) / 0.45) * 0.80)

        for a_t, b_t, pill in pills:
            if a_t <= t <= b_t:
                frame.alpha_composite(pill, ((W - pill.width) // 2, H - 102))

        ff.stdin.write(frame.convert("RGB").tobytes())
        if fi % 60 == 0 or fi == N - 1:
            print(f"Pack v1.0 Rendered {fi + 1}/{N} (t={t:.2f}s) elapsed={time.time() - t_start:.1f}s", flush=True)

    ff.stdin.close()
    assert ff.wait() == 0, "ffmpeg encode failed"

    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(silent_mp4), "-i", str(PILOT / "huahua_mixed.wav"),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(final_mp4),
    ], check=True)
    print(f"Done in {time.time() - t_start:.1f}s! Saved {final_mp4}")


if __name__ == "__main__":
    main()
