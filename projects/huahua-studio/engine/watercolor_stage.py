"""Procedural Gouache & Watercolor Storybook Stage Engine (Zero External APIs).

Inspired by B6 Studio 62 (`illustrate.py` nested hand-drawn organic SVG clusters +
`brush.wgsl` cold-press paper tooth, gouache wash, volumetric clouds, and warm-lamp
vs moonlit-indigo light pools), adapted specifically to HuaHua's warm espresso-ink
(`#4A3832`) children's watercolor picture-book aesthetic.

Key design principles:
  1. 100% parameterized & reusable across ANY future story (`theme`, `seed`, `palette`).
  2. Multi-plane 2.5D parallax layers (sky/moon, far clouds/hills, mid props, foreground
     stage) pre-rendered once per `(theme, seed, palette)` so per-frame compositing is fast.
  3. True watercolor finish: cold-press 300gsm paper tooth + fBm pigment granulation +
     wet-edge pigment pooling + warm/cool atmospheric light pools.
  4. Unified scene lighting metadata (`ground_y`, `key_color`, `shadow_color`) so HuaHua's
     contact shadow & subtle ambient bounce match every scene automatically.
"""
from __future__ import annotations

import io
import math
import random
from dataclasses import dataclass
from typing import Any

import numpy as np
import resvg_py
from PIL import Image, ImageDraw, ImageFilter

W_DEFAULT = 1920
H_DEFAULT = 1080
INK = "#4A3832"
INK_SOFT = "#5D4840"


# ---------------------------------------------------------------------------
# Low-level procedural watercolor & organic SVG primitives
# ---------------------------------------------------------------------------

def _value_noise_2d(h: int, w: int, grid_h: int, grid_w: int, rng: np.random.Generator) -> np.ndarray:
    """Smooth bilinearly upsampled 2D value noise in [0, 1]."""
    grid = rng.random((grid_h, grid_w), dtype=np.float32)
    im = Image.fromarray((grid * 255.0).astype(np.uint8), "L").resize((w, h), Image.Resampling.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def _fbm_field(h: int, w: int, seed: int, octaves: tuple[tuple[int, int, float], ...]) -> np.ndarray:
    """Multi-octave fBm field normalized approximately to [-0.5, 0.5]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for gh, gw, wt in octaves:
        acc += (_value_noise_2d(h, w, gh, gw, rng) - 0.5) * wt
        wsum += wt
    return acc / max(wsum, 1e-5)


def _paper_tooth(h: int, w: int, seed: int = 17) -> np.ndarray:
    """300gsm cold-press watercolor paper tooth (fine grain + gentle wash undulations)."""
    rng = np.random.default_rng(seed)
    fine = rng.normal(0.0, 1.0, (h // 2, w // 2)).astype(np.float32)
    fine = np.repeat(np.repeat(fine, 2, axis=0), 2, axis=1)[:h, :w]
    med = _fbm_field(h, w, seed + 101, ((14, 24, 0.60), (36, 64, 0.40)))
    return (0.018 * fine + 0.055 * med).astype(np.float32)


def _svg_to_rgba(svg_body: str, w: int, h: int, viewbox: tuple[float, float, float, float] | None = None) -> Image.Image:
    """Rasterize crisp hand-drawn SVG body via resvg_py into RGBA PIL Image."""
    vx, vy, vw, vh = viewbox if viewbox is not None else (0.0, 0.0, float(w), float(h))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" '
        f'stroke-linejoin="round" stroke-linecap="round">{svg_body}</svg>'
    )
    png_bytes = resvg_py.svg_to_bytes(svg_string=svg, width=w, height=h)
    return Image.open(io.BytesIO(png_bytes)).convert("RGBA")


def apply_watercolor_finish(
    im: Image.Image,
    seed: int = 11,
    wash_strength: float = 0.09,
    edge_pool: float = 0.14,
    paper_strength: float = 0.75,
) -> Image.Image:
    """Add authentic gouache/watercolor wash granulation + wet-edge pigment pooling to an RGBA layer."""
    arr = np.asarray(im, dtype=np.float32)
    h, w = arr.shape[:2]
    rgb = arr[..., :3]
    alpha = arr[..., 3] / 255.0
    if alpha.max() < 1e-3:
        return im

    wash = _fbm_field(h, w, seed, ((9, 16, 0.55), (22, 40, 0.30), (54, 96, 0.15)))
    tooth = _paper_tooth(h, w, seed + 33)

    # Wet-edge pigment pooling: darken slightly along alpha/color wash edges
    gx = np.abs(np.diff(alpha, axis=1, prepend=alpha[:, :1]))
    gy = np.abs(np.diff(alpha, axis=0, prepend=alpha[:1, :]))
    edge = np.clip((gx + gy) * 3.8, 0.0, 1.0)
    if edge_pool > 0.0 and edge.max() > 0.01:
        edge_im = Image.fromarray((edge * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(2.2))
        edge_soft = np.asarray(edge_im, dtype=np.float32) / 255.0
    else:
        edge_soft = 0.0

    # Warm-cool subtle pigment shift in wash + paper tooth modulation
    mod = 1.0 + wash_strength * wash * 1.9 + paper_strength * tooth - edge_pool * edge_soft
    warm_tint = np.stack([1.0 + 0.03 * wash, 1.0 + 0.01 * wash, 1.0 - 0.035 * wash], axis=-1)
    out_rgb = np.clip(rgb * mod[..., None] * warm_tint, 0.0, 255.0)
    out = np.concatenate([out_rgb, arr[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _organic_blob_path(
    cx: float, cy: float, rx: float, ry: float, rng: random.Random,
    n_pts: int = 22, jitter: float = 0.11, flat_bottom: float = 0.0,
) -> str:
    """Smooth closed hand-drawn organic blob using quadratic midpoint Bézier curve."""
    pts: list[tuple[float, float]] = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        rad = 1.0 + rng.uniform(-jitter, jitter)
        px = cx + rx * rad * math.cos(ang)
        py = cy + ry * rad * math.sin(ang)
        if flat_bottom > 0.0 and math.sin(ang) > 0.0:
            py = cy + (py - cy) * (1.0 - flat_bottom * math.sin(ang))
        pts.append((px, py))
    d_parts = []
    for i in range(n_pts):
        p0 = pts[i]
        p1 = pts[(i + 1) % n_pts]
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        if i == 0:
            prev = pts[-1]
            sx, sy = 0.5 * (prev[0] + p0[0]), 0.5 * (prev[1] + p0[1])
            d_parts.append(f"M{sx:.1f} {sy:.1f}")
        d_parts.append(f"Q{p0[0]:.1f} {p0[1]:.1f} {mx:.1f} {my:.1f}")
    d_parts.append("Z")
    return " ".join(d_parts)


def _wobbly_line(x0: float, y0: float, x1: float, y1: float, rng: random.Random, segs: int = 6, amp: float = 2.2) -> str:
    """Hand-inked slightly imperfect line segment."""
    dx, dy = x1 - x0, y1 - y0
    dist = max(math.hypot(dx, dy), 1e-4)
    nx, ny = -dy / dist, dx / dist
    pts = [(x0, y0)]
    for i in range(1, segs):
        t = i / segs
        off = rng.uniform(-amp, amp)
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    pts.append((x1, y1))
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(1, len(pts) - 1):
        mx = 0.5 * (pts[i][0] + pts[i + 1][0])
        my = 0.5 * (pts[i][1] + pts[i + 1][1])
        d += f" Q{pts[i][0]:.1f} {pts[i][1]:.1f} {mx:.1f} {my:.1f}"
    d += f" L{pts[-1][0]:.1f} {pts[-1][1]:.1f}"
    return d


def _svg_gouache_tree(
    cx: float, base_y: float, scale: float, rng: random.Random,
    palette: tuple[str, str, str, str, str], trunk_col: str = "#563D36",
) -> str:
    """B6 `illustrate.py`-inspired multi-cluster painterly gouache tree with warm rim flecks."""
    s = []
    tw = 24.0 * scale
    th = 175.0 * scale
    # Curved trunk + main fork
    trunk_d = (
        f"M{cx - tw * 0.9:.1f} {base_y:.1f} "
        f"Q{cx - tw * 0.45:.1f} {base_y - th * 0.45:.1f} {cx - tw * 0.38:.1f} {base_y - th:.1f} "
        f"L{cx + tw * 0.35:.1f} {base_y - th:.1f} "
        f"Q{cx + tw * 0.42:.1f} {base_y - th * 0.45:.1f} {cx + tw * 0.95:.1f} {base_y:.1f} Z"
    )
    s.append(f'<path d="{trunk_d}" fill="{trunk_col}" stroke="{INK}" stroke-width="{2.6 * scale:.1f}"/>')
    # Warm moonlit bark rim on left side
    s.append(
        f'<path d="M{cx - tw * 0.6:.1f} {base_y - 8 * scale:.1f} '
        f'Q{cx - tw * 0.32:.1f} {base_y - th * 0.5:.1f} {cx - tw * 0.25:.1f} {base_y - th * 0.92:.1f}" '
        f'fill="none" stroke="#9B7A67" stroke-width="{3.2 * scale:.1f}" opacity="0.55"/>'
    )
    # 7 overlapping canopy clusters painted back-to-front in 5-stop value ladder
    crown_cy = base_y - th * 1.18
    clusters = [
        (-86, 26, 62), (82, 24, 60), (-48, -32, 68), (52, -28, 66),
        (0, -64, 72), (-16, 18, 74), (24, 10, 66),
    ]
    for ox, oy, rad in clusters:
        x = cx + (ox + rng.uniform(-12, 12)) * scale
        y = crown_cy + (oy + rng.uniform(-10, 10)) * scale
        r = rad * scale * rng.uniform(0.88, 1.12)
        s.append(f'<path d="{_organic_blob_path(x, y + 8 * scale, r * 1.04, r * 0.88, rng, 18, 0.13)}" fill="{palette[0]}" stroke="{INK}" stroke-width="{2.2 * scale:.1f}" stroke-opacity="0.55"/>')
        s.append(f'<path d="{_organic_blob_path(x - 4 * scale, y - 3 * scale, r * 0.94, r * 0.78, rng, 18, 0.13)}" fill="{palette[1]}"/>')
        s.append(f'<path d="{_organic_blob_path(x - 8 * scale, y - 13 * scale, r * 0.80, r * 0.62, rng, 16, 0.14)}" fill="{palette[2]}"/>')
        # Tapered painterly leaf flecks (moonlit upper-left crown rim)
        for _ in range(12):
            ang = rng.uniform(-2.95, 0.45)
            dist = r * rng.uniform(0.32, 0.95)
            fx = x + math.cos(ang) * dist
            fy = y - 8 * scale + math.sin(ang) * dist * 0.82
            fl = rng.uniform(7.5, 16.0) * scale
            col = palette[4] if fy < y - 16 * scale else palette[3]
            s.append(
                f'<path d="M{fx:.1f} {fy:.1f} l{fl:.1f} {-fl * 0.58:.1f} l{-fl * 0.28:.1f} {fl * 0.72:.1f} Z" '
                f'fill="{col}" opacity="0.86"/>'
            )
    return "".join(s)


def _svg_gouache_cloud(
    cx: float, cy: float, w: float, h: float, rng: random.Random,
    col_shadow: str, col_mid: str, col_top: str, col_rim: str, ink_opacity: float = 0.0,
) -> str:
    """Volumetric multi-crown storybook gouache cloud with soft merged silhouettes (zero bubble seams!)."""
    s = []
    crowns = [
        (-0.34, 0.16, 0.31, 0.50),
        (-0.14, -0.10, 0.35, 0.64),
        (0.13, -0.06, 0.33, 0.60),
        (0.35, 0.17, 0.29, 0.46),
        (0.0, 0.22, 0.50, 0.44),
    ]
    # Soft underbelly shadow mass (no internal stroke seams!)
    for ox, oy, rx, ry in crowns:
        d = _organic_blob_path(cx + ox * w, cy + (oy + 0.09) * h, rx * w * 1.03, ry * h * 0.96, rng, 18, 0.09, flat_bottom=0.38)
        s.append(f'<path d="{d}" fill="{col_shadow}"/>')
    # Mid gouache body
    for ox, oy, rx, ry in crowns:
        d = _organic_blob_path(cx + ox * w, cy + oy * h, rx * w * 0.95, ry * h * 0.88, rng, 18, 0.09, flat_bottom=0.28)
        s.append(f'<path d="{d}" fill="{col_mid}"/>')
    # Moonlit cream top crowns (soft painterly overlapping puffs)
    for ox, oy, rx, ry in crowns[:4]:
        d = _organic_blob_path(cx + (ox - 0.02) * w, cy + (oy - 0.11) * h, rx * w * 0.78, ry * h * 0.64, rng, 16, 0.10)
        s.append(f'<path d="{d}" fill="{col_top}" opacity="0.88"/>')
    # Warm sunlit upper-crown rim highlights
    for ox, oy, rx, ry in crowns[1:3]:
        d = _organic_blob_path(cx + (ox - 0.04) * w, cy + (oy - 0.21) * h, rx * w * 0.52, ry * h * 0.34, rng, 14, 0.11)
        s.append(f'<path d="{d}" fill="{col_rim}" opacity="0.65"/>')
    return "".join(s)


def _svg_soft_glow_def(gid: str, hex_col: str, core_op: float = 0.45) -> str:
    return (
        f'<radialGradient id="{gid}" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="{hex_col}" stop-opacity="{core_op:.2f}"/>'
        f'<stop offset="45%" stop-color="{hex_col}" stop-opacity="{core_op * 0.42:.2f}"/>'
        f'<stop offset="100%" stop-color="{hex_col}" stop-opacity="0.0"/>'
        f'</radialGradient>'
    )


def _svg_brass_lantern(lx: float, ly: float, scale: float, rng: random.Random) -> str:
    """Hand-inked cozy storybook brass fairy lantern."""
    s = []
    bw, bh = 38 * scale, 56 * scale
    # Soft outer & inner halo (layered SVG gradients look super silky!)
    s.append(
        f'<defs><radialGradient id="lg_{int(lx)}_{int(ly)}" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="#FFF5C8" stop-opacity="0.95"/>'
        f'<stop offset="22%" stop-color="#FFCA72" stop-opacity="0.52"/>'
        f'<stop offset="58%" stop-color="#F6A254" stop-opacity="0.16"/>'
        f'<stop offset="100%" stop-color="#F6A254" stop-opacity="0.0"/>'
        f'</radialGradient></defs>'
    )
    s.append(f'<circle cx="{lx:.1f}" cy="{ly - 4 * scale:.1f}" r="{245 * scale:.1f}" fill="url(#lg_{int(lx)}_{int(ly)})"/>')
    # Handle ring
    s.append(f'<path d="M{lx - 14 * scale:.1f} {ly - bh - 12 * scale:.1f} Q{lx:.1f} {ly - bh - 34 * scale:.1f} {lx + 14 * scale:.1f} {ly - bh - 12 * scale:.1f}" fill="none" stroke="{INK}" stroke-width="{4.2 * scale:.1f}"/>')
    # Glowing glass pane
    glass_d = (
        f"M{lx - bw * 0.88:.1f} {ly - bh * 0.62:.1f} "
        f"L{lx + bw * 0.88:.1f} {ly - bh * 0.62:.1f} "
        f"L{lx + bw * 0.78:.1f} {ly + bh * 0.56:.1f} "
        f"L{lx - bw * 0.78:.1f} {ly + bh * 0.56:.1f} Z"
    )
    s.append(f'<path d="{glass_d}" fill="#FFE79E" stroke="{INK}" stroke-width="{3.8 * scale:.1f}"/>')
    # Bright flame heart inside
    s.append(f'<ellipse cx="{lx:.1f}" cy="{ly - 2 * scale:.1f}" rx="{bw * 0.44:.1f}" ry="{bh * 0.34:.1f}" fill="#FFFCE6" opacity="0.92"/>')
    # Brass roof cap
    roof_d = (
        f"M{lx - bw * 1.22:.1f} {ly - bh * 0.60:.1f} "
        f"Q{lx:.1f} {ly - bh * 1.24:.1f} {lx + bw * 1.22:.1f} {ly - bh * 0.60:.1f} Z"
    )
    s.append(f'<path d="{roof_d}" fill="#7C5644" stroke="{INK}" stroke-width="{3.8 * scale:.1f}"/>')
    s.append(f'<path d="M{lx - bw * 0.7:.1f} {ly - bh * 0.76:.1f} Q{lx - bw * 0.1:.1f} {ly - bh * 1.02:.1f} {lx + bw * 0.2:.1f} {ly - bh * 0.82:.1f}" fill="none" stroke="#D5A679" stroke-width="{2.6 * scale:.1f}" opacity="0.65"/>')
    # Brass mullions & base
    s.append(f'<path d="{_wobbly_line(lx, ly - bh * 0.62, lx, ly + bh * 0.56, rng, 4, 0.8)}" stroke="{INK}" stroke-width="{3.0 * scale:.1f}"/>')
    s.append(f'<rect x="{lx - bw * 1.08:.1f}" y="{ly + bh * 0.54:.1f}" width="{bw * 2.16:.1f}" height="{16 * scale:.1f}" rx="{6 * scale:.1f}" fill="#7C5644" stroke="{INK}" stroke-width="{3.6 * scale:.1f}"/>')
    return "".join(s)


def _build_sky_wash(
    w: int, h: int, seed: int,
    top_rgb: tuple[int, int, int],
    mid_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
    moon_pos: tuple[float, float] | None = None,
    moon_r: float = 84.0,
    moon_warmth: tuple[int, int, int] = (255, 241, 198),
    milky_way: bool = False,
) -> Image.Image:
    """Procedural watercolor night-sky wash with cold-press tooth, optional Milky Way, and painterly moon."""
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    top = np.array(top_rgb, dtype=np.float32)
    mid = np.array(mid_rgb, dtype=np.float32)
    bot = np.array(bot_rgb, dtype=np.float32)

    t1 = np.clip(yy / 0.58, 0.0, 1.0)[..., None]
    t2 = np.clip((yy - 0.58) / 0.42, 0.0, 1.0)[..., None]
    rgb = np.where(yy[..., None] > 0.58, mid * (1.0 - t2) + bot * t2, top * (1.0 - t1) + mid * t1)

    # Organic watercolor wet-on-wet sky blooms
    wash = _fbm_field(h, w, seed, ((7, 12, 0.55), (18, 32, 0.30), (42, 74, 0.15)))
    tooth = _paper_tooth(h, w, seed + 51)
    rgb = rgb * (1.0 + 0.14 * wash[..., None] + 0.65 * tooth[..., None])
    # Subtle lavender-peach watercolor pigment variation
    rgb[..., 0] += 10.0 * wash
    rgb[..., 2] += 14.0 * (-wash)

    if milky_way:
        diag = np.exp(-(((yy - (0.62 - 0.48 * xx) + 0.12 * wash) / 0.16) ** 2))
        rgb += diag[..., None] * np.array([34.0, 32.0, 58.0], dtype=np.float32)

    if moon_pos is not None:
        mx, my = moon_pos
        dx = (xx * w - mx) / (moon_r * 5.2)
        dy = (yy * h - my) / (moon_r * 5.2)
        r2 = dx * dx + dy * dy
        glow1 = np.exp(-r2 * 1.9)[..., None] * np.array([72.0, 64.0, 48.0], dtype=np.float32)
        glow2 = np.exp(-r2 * 11.0)[..., None] * np.array([105.0, 94.0, 66.0], dtype=np.float32)
        rgb = rgb + glow1 + glow2

    base = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    if moon_pos is not None:
        mx, my = moon_pos
        rng = random.Random(seed + 7)
        # Painterly cream gouache moon with soft crater washes & warm ink contour
        ms = [
            f'<defs><radialGradient id="mn" cx="42%" cy="38%" r="62%">'
            f'<stop offset="0%" stop-color="#FFFDF4"/>'
            f'<stop offset="68%" stop-color="#FFF3CE"/>'
            f'<stop offset="100%" stop-color="#EBD39D"/>'
            f'</radialGradient></defs>',
            f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{moon_r * 1.24:.1f}" fill="#FFF2C6" opacity="0.22"/>',
            f'<path d="{_organic_blob_path(mx, my, moon_r, moon_r, rng, 28, 0.025)}" fill="url(#mn)" stroke="#CBB07E" stroke-width="2.2" stroke-opacity="0.45"/>',
            f'<path d="{_organic_blob_path(mx - moon_r * 0.28, my - moon_r * 0.18, moon_r * 0.22, moon_r * 0.18, rng, 12, 0.12)}" fill="#E2C78E" opacity="0.42"/>',
            f'<path d="{_organic_blob_path(mx + moon_r * 0.24, my + moon_r * 0.18, moon_r * 0.17, moon_r * 0.15, rng, 12, 0.12)}" fill="#DFC287" opacity="0.38"/>',
            f'<path d="{_organic_blob_path(mx - moon_r * 0.05, my + moon_r * 0.36, moon_r * 0.12, moon_r * 0.10, rng, 10, 0.12)}" fill="#E2C78E" opacity="0.32"/>',
        ]
        moon_im = _svg_to_rgba("".join(ms), w, h)
        moon_im = apply_watercolor_finish(moon_im, seed + 19, wash_strength=0.05, edge_pool=0.08, paper_strength=0.45)
        base.alpha_composite(moon_im)

    return base


# ---------------------------------------------------------------------------
# Scene Lighting & Cached Multi-Plane Stage
# ---------------------------------------------------------------------------

@dataclass
class SceneLighting:
    ground_y: float                     # Default floor/bed baseline Y for standing/prone HuaHua
    key_tint: tuple[int, int, int]      # Subtle atmospheric bounce tint on character
    key_strength: float                 # 0.0..0.18 (kept subtle so watercolor fur stays faithful!)
    shadow_rgba: tuple[int, int, int, int]
    shadow_rx: float
    shadow_ry: float


class WatercolorStage:
    """Pre-rendered multi-plane parallax storybook stage for a given `(theme, seed, palette)`."""

    SUPPORTED_THEMES = ("cozy_bedroom", "moonlit_garden", "cloud_sea", "lotus_pond")

    def __init__(
        self,
        theme: str = "cozy_bedroom",
        seed: int = 42,
        w: int = W_DEFAULT,
        h: int = H_DEFAULT,
        palette: dict[str, Any] | None = None,
    ):
        if theme not in self.SUPPORTED_THEMES:
            raise ValueError(f"Unsupported theme {theme!r}; choose from {self.SUPPORTED_THEMES}")
        self.theme = theme
        self.seed = int(seed)
        self.w = int(w)
        self.h = int(h)
        self.palette = palette or {}
        # Overscan margin for smooth multi-plane parallax panning & slow cloud drift
        self.pad = 240
        self.pw = self.w + 2 * self.pad

        self.layers: list[tuple[Image.Image, float, float]] = []  # (rgba_img, parallax_x, drift_px_per_sec)
        self.fg_frame: Image.Image | None = None                 # Optional foreground framing silhouette (e.g. reeds/curtains)
        self.lighting = SceneLighting(918.0, (255, 224, 178), 0.06, (38, 30, 52, 108), 185.0, 32.0)

        rng = np.random.default_rng(self.seed + 909)
        self.stars = np.column_stack([
            rng.uniform(70, self.w - 70, 34),
            rng.uniform(42, int(self.h * 0.44), 34),
            rng.uniform(1.8, 3.6, 34),
            rng.uniform(0.0, 6.28, 34),
        ])
        self.flies = np.column_stack([
            rng.uniform(160, self.w - 160, 14),
            rng.uniform(int(self.h * 0.24), int(self.h * 0.78), 14),
            rng.uniform(3.2, 5.6, 14),
            rng.uniform(0.55, 1.25, 14),
            rng.uniform(0.0, 6.28, 14),
        ])

        builder = getattr(self, f"_build_{theme}")
        builder()

    # ----- Theme 1: Cozy Storybook Bedroom (Moonlit Window + Warm Lamp + Quilt) -----
    def _build_cozy_bedroom(self) -> None:
        pw, h, p = self.pw, self.h, self.pad
        rng = random.Random(self.seed + 101)

        # Plane 0: Starry night sky visible through the arched bedroom window
        sky = _build_sky_wash(
            pw, h, self.seed + 1,
            top_rgb=(20, 26, 58), mid_rgb=(42, 50, 94), bot_rgb=(74, 74, 118),
            moon_pos=(p + 410, 238), moon_r=76.0, milky_way=True,
        )
        self.layers.append((sky, 0.12, 0.0))

        # Plane 1: Slow drifting gouache clouds outside the window
        cs = [
            _svg_gouache_cloud(p + 250, 385, 260, 88, rng, "#5A6294", "#8189B8", "#C8CCE4", "#F4EFE4", 0.18),
            _svg_gouache_cloud(p + 530, 345, 210, 72, rng, "#555D8E", "#7C84B3", "#C2C6DF", "#F4EFE4", 0.18),
            _svg_gouache_cloud(p + 1480, 360, 240, 82, rng, "#5A6294", "#8189B8", "#C8CCE4", "#F4EFE4", 0.18),
        ]
        win_clouds = apply_watercolor_finish(_svg_to_rgba("".join(cs), pw, h), self.seed + 12, 0.08, 0.10, 0.5)
        self.layers.append((win_clouds, 0.20, -6.5))

        # Plane 2: Cozy warm timber bedroom wall with arched window cutout, shelves, plush books, bunting
        wx, wy, ww, wh = p + 170, 95, 500, 480
        arch_r = ww / 2.0
        win_hole = (
            f"M{wx:.1f} {wy + wh:.1f} L{wx:.1f} {wy + arch_r:.1f} "
            f"A{arch_r:.1f} {arch_r:.1f} 0 0 1 {wx + ww:.1f} {wy + arch_r:.1f} "
            f"L{wx + ww:.1f} {wy + wh:.1f} Z"
        )
        # Wall with even-odd arched window hole
        wall_d = f"M0 0 H{pw} V{h} H0 Z {win_hole}"
        s = [
            f'<defs>'
            f'<linearGradient id="wallg" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="#51425B"/>'
            f'<stop offset="45%" stop-color="#6B5364"/>'
            f'<stop offset="100%" stop-color="#7D5E5F"/>'
            f'</linearGradient>'
            f'<linearGradient id="wain" x1="0%" y1="0%" x2="0%" y2="100%">'
            f'<stop offset="0%" stop-color="#7B594B"/>'
            f'<stop offset="100%" stop-color="#583E37"/>'
            f'</linearGradient>'
            f'<radialGradient id="lampwall" cx="76%" cy="56%" r="52%">'
            f'<stop offset="0%" stop-color="#FFD086" stop-opacity="0.46"/>'
            f'<stop offset="45%" stop-color="#E8A262" stop-opacity="0.18"/>'
            f'<stop offset="100%" stop-color="#E8A262" stop-opacity="0.0"/>'
            f'</radialGradient>'
            f'<radialGradient id="moonwall" cx="25%" cy="32%" r="42%">'
            f'<stop offset="0%" stop-color="#BFD2FF" stop-opacity="0.22"/>'
            f'<stop offset="100%" stop-color="#BFD2FF" stop-opacity="0.0"/>'
            f'</radialGradient>'
            f'</defs>',
            f'<path d="{wall_d}" fill="url(#wallg)" fill-rule="evenodd"/>',
        ]
        # Soft vertical storybook wallpaper stripes (only outside window via mask-free vertical bounds)
        for sx_pos in range(60, pw, 96):
            if wx - 10 < sx_pos < wx + ww + 10:
                continue
            s.append(f'<rect x="{sx_pos}" y="0" width="24" height="690" fill="#8C6D77" opacity="0.13"/>')

        # Warm wooden wainscoting lower wall + chair rail
        s.append(f'<rect x="0" y="655" width="{pw}" height="240" fill="url(#wain)" stroke="{INK}" stroke-width="3.5"/>')
        for px in range(40, pw, 118):
            s.append(f'<path d="{_wobbly_line(px, 668, px, 875, rng, 5, 1.4)}" stroke="{INK}" stroke-width="2.4" opacity="0.45"/>')
        s.append(f'<rect x="0" y="640" width="{pw}" height="22" fill="#9A725B" stroke="{INK}" stroke-width="3.4"/>')

        # Window frame, curved wooden mullions & thick sill
        s.append(f'<path d="{win_hole}" fill="none" stroke="#8F6954" stroke-width="26"/>')
        s.append(f'<path d="{win_hole}" fill="none" stroke="{INK}" stroke-width="4.2"/>')
        # Inner crossbars
        s.append(f'<path d="{_wobbly_line(wx + ww * 0.5, wy + 8, wx + ww * 0.5, wy + wh, rng, 6, 1.2)}" stroke="#8F6954" stroke-width="11"/>')
        s.append(f'<path d="{_wobbly_line(wx + ww * 0.5, wy + 8, wx + ww * 0.5, wy + wh, rng, 6, 1.2)}" stroke="{INK}" stroke-width="3.2"/>')
        s.append(f'<path d="{_wobbly_line(wx + 8, wy + wh * 0.54, wx + ww - 8, wy + wh * 0.54, rng, 6, 1.2)}" stroke="#8F6954" stroke-width="11"/>')
        s.append(f'<path d="{_wobbly_line(wx + 8, wy + wh * 0.54, wx + ww - 8, wy + wh * 0.54, rng, 6, 1.2)}" stroke="{INK}" stroke-width="3.2"/>')
        s.append(f'<rect x="{wx - 34:.1f}" y="{wy + wh - 6:.1f}" width="{ww + 68:.1f}" height="28" rx="9" fill="#A67E65" stroke="{INK}" stroke-width="3.8"/>')

        # Wooden curtain rod with round finials mounted above the arched window
        rod_y = wy - 16
        s.append(f'<rect x="{wx - 92:.1f}" y="{rod_y - 6:.1f}" width="{ww + 184:.1f}" height="12" rx="6" fill="#7D5846" stroke="{INK}" stroke-width="3.2"/>')
        s.append(f'<circle cx="{wx - 94:.1f}" cy="{rod_y:.1f}" r="13" fill="#9E735A" stroke="{INK}" stroke-width="3.2"/>')
        s.append(f'<circle cx="{wx + ww + 94:.1f}" cy="{rod_y:.1f}" r="13" fill="#9E735A" stroke="{INK}" stroke-width="3.2"/>')
        # Soft draped cream watercolor curtains hanging from the rod with pleated folds & ribbon tie-backs
        curt_L = (
            f"M{wx - 76:.1f} {rod_y + 4:.1f} L{wx + 42:.1f} {rod_y + 4:.1f} "
            f"Q{wx + 32:.1f} {wy + 190:.1f} {wx - 4:.1f} {wy + 340:.1f} "
            f"Q{wx + 24:.1f} {wy + 455:.1f} {wx + 34:.1f} {wy + wh + 68:.1f} "
            f"L{wx - 76:.1f} {wy + wh + 64:.1f} Q{wx - 84:.1f} {wy + 290:.1f} {wx - 76:.1f} {rod_y + 4:.1f} Z"
        )
        curt_R = (
            f"M{wx + ww + 76:.1f} {rod_y + 4:.1f} L{wx + ww - 42:.1f} {rod_y + 4:.1f} "
            f"Q{wx + ww - 32:.1f} {wy + 190:.1f} {wx + ww + 4:.1f} {wy + 340:.1f} "
            f"Q{wx + ww - 24:.1f} {wy + 455:.1f} {wx + ww - 34:.1f} {wy + wh + 68:.1f} "
            f"L{wx + ww + 76:.1f} {wy + wh + 64:.1f} Q{wx + ww + 84:.1f} {wy + 290:.1f} {wx + ww + 76:.1f} {rod_y + 4:.1f} Z"
        )
        s.append(f'<path d="{curt_L}" fill="#EFE4D2" stroke="{INK}" stroke-width="3.2" opacity="0.95"/>')
        s.append(f'<path d="{curt_R}" fill="#EFE4D2" stroke="{INK}" stroke-width="3.2" opacity="0.95"/>')
        # Subtle vertical fabric fold shadows
        s.append(f'<path d="M{wx - 34:.1f} {rod_y + 16:.1f} Q{wx - 28:.1f} {wy + 220:.1f} {wx - 38:.1f} {wy + 344:.1f} Q{wx - 20:.1f} {wy + 455:.1f} {wx - 16:.1f} {wy + wh + 58:.1f}" fill="none" stroke="#CBB7A0" stroke-width="3.2" opacity="0.65"/>')
        s.append(f'<path d="M{wx + ww + 34:.1f} {rod_y + 16:.1f} Q{wx + ww + 28:.1f} {wy + 220:.1f} {wx + ww + 38:.1f} {wy + 344:.1f} Q{wx + ww + 20:.1f} {wy + 455:.1f} {wx + ww + 16:.1f} {wy + wh + 58:.1f}" fill="none" stroke="#CBB7A0" stroke-width="3.2" opacity="0.65"/>')
        # Curtain rod rings
        for rx_ring in (wx - 58, wx - 22, wx + 16, wx + ww - 16, wx + ww + 22, wx + ww + 58):
            s.append(f'<circle cx="{rx_ring:.1f}" cy="{rod_y:.1f}" r="8" fill="none" stroke="#D2A77D" stroke-width="3.0"/>')
        # Curtain tie-back ribbons
        s.append(f'<path d="M{wx - 76:.1f} {wy + 336:.1f} Q{wx - 34:.1f} {wy + 356:.1f} {wx - 2:.1f} {wy + 340:.1f}" fill="none" stroke="#D9947A" stroke-width="9"/>')
        s.append(f'<path d="M{wx + ww + 76:.1f} {wy + 336:.1f} Q{wx + ww + 34:.1f} {wy + 356:.1f} {wx + ww + 2:.1f} {wy + 340:.1f}" fill="none" stroke="#D9947A" stroke-width="9"/>')

        # Right-side cozy floating wooden bookshelf with picture books & tiny potted succulent
        shx, shy = p + 1290, 295
        s.append(f'<rect x="{shx}" y="{shy}" width="370" height="22" rx="7" fill="#9A7158" stroke="{INK}" stroke-width="3.5"/>')
        # Books on shelf
        book_specs = [
            (shx + 28, 34, 96, "#C97A73"), (shx + 66, 28, 84, "#E6B97A"),
            (shx + 98, 32, 92, "#7C9B8F"), (shx + 134, 30, 80, "#8B7CA8"),
        ]
        for bx, bw, bh, bcol in book_specs:
            s.append(f'<rect x="{bx}" y="{shy - bh}" width="{bw}" height="{bh}" rx="4" fill="{bcol}" stroke="{INK}" stroke-width="3.0"/>')
            s.append(f'<line x1="{bx + 6}" y1="{shy - bh + 18}" x2="{bx + bw - 6}" y2="{shy - bh + 18}" stroke="#FFF4DC" stroke-width="2.4" opacity="0.65"/>')
        # Small terracotta pot & leafy sprig
        s.append(f'<path d="M{shx + 260} {shy} L{shx + 250} {shy - 48} H{shx + 312} L{shx + 302} {shy} Z" fill="#C4785B" stroke="{INK}" stroke-width="3.2"/>')
        for a_deg in (-38, -12, 16, 40):
            rad = math.radians(a_deg)
            lx1, ly1 = shx + 281 + math.sin(rad) * 44, shy - 48 - math.cos(rad) * 46
            s.append(f'<path d="M{shx + 281} {shy - 46} Q{shx + 281 + math.sin(rad) * 18:.1f} {shy - 72:.1f} {lx1:.1f} {ly1:.1f} Q{shx + 281 + math.sin(rad) * 32:.1f} {shy - 50:.1f} {shx + 281} {shy - 46} Z" fill="#7D9E7A" stroke="{INK}" stroke-width="2.4"/>')

        # Warm paper star bunting garland draped across upper wall
        gx0, gy0, gx1, gy1 = p + 710, 120, p + 1780, 145
        s.append(f'<path d="M{gx0} {gy0} Q{(gx0 + gx1) * 0.5:.1f} 240 {gx1} {gy1}" fill="none" stroke="{INK}" stroke-width="2.8" opacity="0.65"/>')
        for i in range(6):
            u = (i + 0.5) / 6.0
            px = gx0 + (gx1 - gx0) * u
            py = (1 - u) ** 2 * gy0 + 2 * (1 - u) * u * 240 + u ** 2 * gy1
            col = ["#F5D38E", "#E5A592", "#B5C9B6"][i % 3]
            s.append(f'<polygon points="{px - 18:.1f},{py:.1f} {px + 18:.1f},{py:.1f} {px:.1f},{py + 34:.1f}" fill="{col}" stroke="{INK}" stroke-width="2.6"/>')

        # Warm bedside nightstand & glowing brass fairy lantern on right!
        ntx, nty = p + 1350, 625
        s.append(f'<rect x="{ntx}" y="{nty}" width="290" height="245" rx="14" fill="#8C654E" stroke="{INK}" stroke-width="4.0"/>')
        s.append(f'<rect x="{ntx - 16}" y="{nty - 14}" width="322" height="26" rx="8" fill="#A97F64" stroke="{INK}" stroke-width="3.8"/>')
        s.append(f'<rect x="{ntx + 24}" y="{nty + 34}" width="242" height="72" rx="8" fill="#7B5744" stroke="{INK}" stroke-width="3.0"/>')
        s.append(f'<circle cx="{ntx + 145}" cy="{nty + 70}" r="9" fill="#E8C285" stroke="{INK}" stroke-width="2.6"/>')
        s.append(_svg_brass_lantern(ntx + 145, nty - 52, 1.05, rng))

        # Soft atmospheric light pools on the wall
        s.append(f'<path d="{wall_d}" fill="url(#lampwall)" fill-rule="evenodd"/>')
        s.append(f'<path d="{wall_d}" fill="url(#moonwall)" fill-rule="evenodd"/>')

        wall_im = apply_watercolor_finish(_svg_to_rgba("".join(s), pw, h), self.seed + 23, 0.08, 0.12, 0.78)
        self.layers.append((wall_im, 0.48, 0.0))

        # Plane 3: Cozy Foreground Storybook Bed / Cream Fluffy Pillow & Scalloped Patchwork Quilt
        fs = [
            '<defs>'
            '<linearGradient id="quilt" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#D9C3B4"/>'
            f'<stop offset="35%" stop-color="#B99C9E"/>'
            '<stop offset="100%" stop-color="#7F687B"/>'
            '</linearGradient>'
            '<radialGradient id="pillow" cx="46%" cy="34%" r="60%">'
            '<stop offset="0%" stop-color="#FFFDF7"/>'
            '<stop offset="68%" stop-color="#F5EBE0"/>'
            '<stop offset="100%" stop-color="#DFCFC2"/>'
            '</radialGradient>'
            '</defs>',
            # Broad quilted duvet bed mound spanning full width
            f'<path d="M-40 835 Q{pw * 0.28:.1f} 735 {pw * 0.5:.1f} 748 Q{pw * 0.74:.1f} 735 {pw + 40} 830 L{pw + 40} {h + 40} H-40 Z" fill="url(#quilt)" stroke="{INK}" stroke-width="4.2"/>',
            # Soft cream scalloped quilt fold trim
            f'<path d="M-40 860 Q{pw * 0.25:.1f} 785 {pw * 0.5:.1f} 796 Q{pw * 0.75:.1f} 785 {pw + 40} 855 L{pw + 40} {h + 40} H-40 Z" fill="#9E8292" opacity="0.45"/>',
            # Soft woven rug / cozy cream blanket pad with delicate warm border (no heavy dark egg outline!)
            f'<path d="{_organic_blob_path(pw * 0.5, 922, 558, 158, rng, 26, 0.035)}" fill="#CBB4AC" opacity="0.72"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 922, 520, 144, rng, 26, 0.035)}" fill="url(#pillow)" stroke="#A78F88" stroke-width="2.6" stroke-opacity="0.65"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 922, 472, 126, rng, 24, 0.03)}" fill="none" stroke="#D8BFA9" stroke-width="2.6" stroke-dasharray="11 9" opacity="0.72"/>',
            # Delicate watercolor stitch lines on quilt
            f'<path d="M{p + 180} 845 Q{p + 480} 805 {p + 760} 816" fill="none" stroke="#FFF4E4" stroke-width="3.0" stroke-dasharray="14 12" opacity="0.55"/>',
            f'<path d="M{p + 1160} 816 Q{p + 1460} 805 {p + 1740} 845" fill="none" stroke="#FFF4E4" stroke-width="3.0" stroke-dasharray="14 12" opacity="0.55"/>',
        ]
        fg_im = apply_watercolor_finish(_svg_to_rgba("".join(fs), pw, h), self.seed + 37, 0.07, 0.13, 0.72)
        self.layers.append((fg_im, 0.96, 0.0))

        self.lighting = SceneLighting(
            ground_y=922.0,
            key_tint=(255, 218, 162),
            key_strength=0.075,
            shadow_rgba=(68, 52, 66, 98),
            shadow_rx=185.0,
            shadow_ry=30.0,
        )

    # ----- Theme 2: Moonlit Storybook Garden (B6 Layered Trees + Hills + Meadow + Lantern) -----
    def _build_moonlit_garden(self) -> None:
        pw, h, p = self.pw, self.h, self.pad
        rng = random.Random(self.seed + 202)

        # Plane 0: Deep indigo-teal watercolor night sky + glowing moon
        sky = _build_sky_wash(
            pw, h, self.seed + 2,
            top_rgb=(18, 28, 60), mid_rgb=(36, 52, 92), bot_rgb=(74, 86, 122),
            moon_pos=(p + 365, 205), moon_r=86.0, milky_way=True,
        )
        self.layers.append((sky, 0.10, 0.0))

        # Plane 1: Far drifting clouds + distant misty blue-violet rolling hills
        s1 = [
            _svg_gouache_cloud(p + 680, 290, 320, 96, rng, "#4F5A8D", "#7782B3", "#B9C0DC", "#F2ECDF", 0.16),
            _svg_gouache_cloud(p + 1490, 245, 360, 104, rng, "#4A5688", "#707CAE", "#B3BCD8", "#F2ECDF", 0.16),
            f'<path d="M-20 645 Q{pw * 0.22:.1f} 495 {pw * 0.46:.1f} 575 Q{pw * 0.72:.1f} 470 {pw + 20} 595 L{pw + 20} {h} H-20 Z" fill="#3C4872" stroke="{INK}" stroke-width="2.5" stroke-opacity="0.35"/>',
            f'<path d="M-20 705 Q{pw * 0.28:.1f} 580 {pw * 0.56:.1f} 640 Q{pw * 0.80:.1f} 560 {pw + 20} 670 L{pw + 20} {h} H-20 Z" fill="#465878" stroke="{INK}" stroke-width="2.5" stroke-opacity="0.40"/>',
        ]
        far_im = apply_watercolor_finish(_svg_to_rgba("".join(s1), pw, h), self.seed + 21, 0.09, 0.12, 0.65)
        self.layers.append((far_im, 0.24, -4.0))

        # Plane 2: B6-style multi-cluster gouache trees framing left & right + distant cozy cottage silhouette
        night_tree_pal_a = ("#25444E", "#375E62", "#517C73", "#7AA185", "#D7CFA0")
        night_tree_pal_b = ("#2A4754", "#3E666B", "#5B887C", "#85AD8D", "#E4D7A2")
        s2 = []
        # Tiny storybook cottage with glowing warm window & curled smoke sitting cleanly on right hill
        cx_c, cy_c = p + 1310, 622
        s2.append(f'<defs>{_svg_soft_glow_def("cottg", "#FFD27F", 0.52)}</defs>')
        s2.append(f'<path d="M{cx_c + 24} {cy_c - 86} Q{cx_c + 34} {cy_c - 114} {cx_c + 20} {cy_c - 134} Q{cx_c + 8} {cy_c - 152} {cx_c + 26} {cy_c - 170}" fill="none" stroke="#DCDDE8" stroke-width="8" opacity="0.34"/>')
        s2.append(f'<rect x="{cx_c + 16}" y="{cy_c - 88}" width="16" height="32" rx="2" fill="#8C6E63" stroke="{INK}" stroke-width="2.4"/>')
        s2.append(f'<rect x="{cx_c - 48}" y="{cy_c - 52}" width="96" height="62" rx="4" fill="#AE927D" stroke="{INK}" stroke-width="3.0"/>')
        s2.append(f'<polygon points="{cx_c - 64},{cy_c - 48} {cx_c},{cy_c - 98} {cx_c + 64},{cy_c - 48}" fill="#82514A" stroke="{INK}" stroke-width="3.2"/>')
        s2.append(f'<circle cx="{cx_c}" cy="{cy_c - 21}" r="68" fill="url(#cottg)"/>')
        s2.append(f'<rect x="{cx_c - 15}" y="{cy_c - 34}" width="30" height="26" rx="4" fill="#FFE6A4" stroke="{INK}" stroke-width="2.4"/>')

        # Left & right lush painterly elm trees + soft hedgerow bushes along horizon
        s2.append(_svg_gouache_tree(p + 165, 795, 1.32, rng, night_tree_pal_a))
        s2.append(_svg_gouache_tree(p + 415, 760, 0.88, rng, night_tree_pal_b))
        s2.append(_svg_gouache_tree(p + 1755, 800, 1.36, rng, night_tree_pal_b))
        s2.append(_svg_gouache_tree(p + 1585, 765, 0.82, rng, night_tree_pal_a))
        for bx_b, by_b, br_b in [(p + 55, 765, 78), (p + 295, 762, 68), (p + 555, 745, 58), (p + 1445, 750, 64), (p + 1685, 768, 76), (p + 1865, 770, 82)]:
            s2.append(f'<path d="{_organic_blob_path(bx_b, by_b, br_b * 1.15, br_b * 0.72, rng, 16, 0.14)}" fill="{night_tree_pal_a[1]}" stroke="{INK}" stroke-width="2.0" stroke-opacity="0.45"/>')
            s2.append(f'<path d="{_organic_blob_path(bx_b - 6, by_b - 10, br_b * 0.85, br_b * 0.52, rng, 14, 0.14)}" fill="{night_tree_pal_b[2]}" opacity="0.88"/>')
        mid_im = apply_watercolor_finish(_svg_to_rgba("".join(s2), pw, h), self.seed + 25, 0.08, 0.13, 0.72)
        self.layers.append((mid_im, 0.52, 0.0))

        # Plane 3: Foreground Moonlit Meadow, Cozy Woven Blanket Clearing, Wildflowers & Brass Lantern
        s3 = [
            '<defs><linearGradient id="mdw" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#4A6B66"/>'
            '<stop offset="48%" stop-color="#385458"/>'
            '<stop offset="100%" stop-color="#283C46"/>'
            '</linearGradient></defs>',
            f'<path d="M-40 772 Q{pw * 0.26:.1f} 718 {pw * 0.5:.1f} 736 Q{pw * 0.76:.1f} 715 {pw + 40} 770 L{pw + 40} {h + 40} H-40 Z" fill="url(#mdw)" stroke="{INK}" stroke-width="3.6"/>',
            # Soft moonlit sandy/moss clearing + cozy round storybook picnic blanket
            f'<path d="{_organic_blob_path(pw * 0.5, 922, 510, 128, rng, 24, 0.05)}" fill="#6B7E74" opacity="0.65"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 924, 385, 94, rng, 24, 0.04)}" fill="#D8C2B0" stroke="{INK}" stroke-width="3.4"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 924, 310, 74, rng, 22, 0.04)}" fill="#EFE3D3" opacity="0.88"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 924, 218, 52, rng, 20, 0.04)}" fill="#C49EA0" opacity="0.55"/>',
        ]
        # B6 `meadow.h`-inspired layered painterly grass blades & tiny cream/lavender bedtime blooms
        for _ in range(135):
            gx = rng.uniform(40, pw - 40)
            gy = rng.uniform(760, 1045)
            if abs(gx - pw * 0.5) < 390 and 830 < gy < 995:
                continue
            gh = rng.uniform(22, 54)
            lean = rng.uniform(-16, 16)
            col = rng.choice(["#3A5956", "#4F756A", "#688F7A", "#89AC8B"])
            s3.append(f'<path d="M{gx:.1f} {gy:.1f} Q{gx + lean * 0.5:.1f} {gy - gh * 0.6:.1f} {gx + lean:.1f} {gy - gh:.1f}" fill="none" stroke="{col}" stroke-width="{rng.uniform(2.6, 4.8):.1f}"/>')
            if rng.random() < 0.22:
                fcol = rng.choice(["#FFF3CF", "#F2C6B8", "#D2C2EB"])
                s3.append(f'<circle cx="{gx + lean:.1f}" cy="{gy - gh:.1f}" r="{rng.uniform(4.2, 6.8):.1f}" fill="{fcol}" stroke="{INK}" stroke-width="1.4" stroke-opacity="0.55"/>')

        # Warm glowing brass lantern resting in the grass on the left
        s3.append(_svg_brass_lantern(p + 468, 845, 0.96, rng))
        fg_im = apply_watercolor_finish(_svg_to_rgba("".join(s3), pw, h), self.seed + 29, 0.08, 0.13, 0.72)
        self.layers.append((fg_im, 0.98, 0.0))

        self.lighting = SceneLighting(
            ground_y=924.0,
            key_tint=(246, 224, 178),
            key_strength=0.065,
            shadow_rgba=(34, 42, 54, 108),
            shadow_rx=182.0,
            shadow_ry=30.0,
        )

    # ----- Theme 3: Dreamy Cloud Sea & Star-Lantern Boat -----
    def _build_cloud_sea(self) -> None:
        pw, h, p = self.pw, self.h, self.pad
        rng = random.Random(self.seed + 303)

        # Plane 0: Luminous lavender-twilight sky with Milky Way & big warm storybook moon
        sky = _build_sky_wash(
            pw, h, self.seed + 3,
            top_rgb=(22, 26, 66), mid_rgb=(54, 54, 108), bot_rgb=(112, 92, 138),
            moon_pos=(p + 1500, 218), moon_r=104.0, milky_way=True,
        )
        self.layers.append((sky, 0.08, 0.0))

        # Plane 1: Far lavender-blue cloud bank drifting gently
        s1 = []
        for x in range(80, pw, 310):
            s1.append(_svg_gouache_cloud(
                x + rng.uniform(-40, 40), 595 + rng.uniform(-35, 35),
                rng.uniform(360, 480), rng.uniform(130, 175), rng,
                "#54548C", "#7876AE", "#B9B2DA", "#F3E8E2", 0.18,
            ))
        c_far = apply_watercolor_finish(_svg_to_rgba("".join(s1), pw, h), self.seed + 31, 0.09, 0.11, 0.65)
        self.layers.append((c_far, 0.25, -8.0))

        # Plane 2: Mid warm cottony cream-periwinkle cloud billows + soft glowing fairy stars
        s2 = [f'<defs>{_svg_soft_glow_def("stgl", "#FFE8A8", 0.62)}</defs>']
        for x in range(40, pw + 120, 310):
            s2.append(_svg_gouache_cloud(
                x + rng.uniform(-35, 35), 748 + rng.uniform(-24, 24),
                rng.uniform(390, 520), rng.uniform(145, 195), rng,
                "#6B679D", "#9590C2", "#D8D0E8", "#FFF6E8", 0.0,
            ))
        # Soft radiant 4-point storybook stars (radial gradient glow, no bubble outlines!)
        for lx, ly, sc in [(p + 340, 315, 1.0), (p + 640, 215, 0.78), (p + 1180, 265, 0.88)]:
            s2.append(f'<circle cx="{lx}" cy="{ly}" r="{54 * sc:.1f}" fill="url(#stgl)"/>')
            r_out, r_in = 17 * sc, 5 * sc
            s2.append(
                f'<path d="M{lx} {ly - r_out:.1f} Q{lx + r_in:.1f} {ly - r_in:.1f} {lx + r_out:.1f} {ly} '
                f'Q{lx + r_in:.1f} {ly + r_in:.1f} {lx} {ly + r_out:.1f} '
                f'Q{lx - r_in:.1f} {ly + r_in:.1f} {lx - r_out:.1f} {ly} '
                f'Q{lx - r_in:.1f} {ly - r_in:.1f} {lx} {ly - r_out:.1f} Z" fill="#FFFCEF"/>'
            )
        c_mid = apply_watercolor_finish(_svg_to_rgba("".join(s2), pw, h), self.seed + 33, 0.08, 0.09, 0.68)
        self.layers.append((c_mid, 0.55, -10.0))

        # Plane 3: Foreground Plush Cotton-Cloud Sea (+ optional static boat; Phase 4 uses movable `moon_boat` prop!)
        include_boat = bool(self.palette.get("include_boat", True))
        s3 = [
            _svg_gouache_cloud(pw * 0.18, 935, 740, 270, rng, "#857EB0", "#B5ADCF", "#EAE3EE", "#FFF9F0", 0.0),
            _svg_gouache_cloud(pw * 0.82, 935, 740, 270, rng, "#857EB0", "#B5ADCF", "#EAE3EE", "#FFF9F0", 0.0),
            _svg_gouache_cloud(pw * 0.50, 955, 980, 280, rng, "#968EBC", "#C7C0DC", "#F4EEF4", "#FFFDF7", 0.0),
        ]
        if include_boat:
            s3 += [
                # Cozy cream quilt cushion nestled inside the crescent star-boat
                f'<ellipse cx="{pw * 0.5:.1f}" cy="908" rx="340" ry="52" fill="#FFF7EB" stroke="{INK}" stroke-width="2.8" stroke-opacity="0.45"/>',
                # Hand-inked wooden crescent boat with graceful upturned prows
                f'<path d="M{pw * 0.5 - 418:.1f} 864 Q{pw * 0.5:.1f} 962 {pw * 0.5 + 418:.1f} 864 '
                f'Q{pw * 0.5 + 345:.1f} 1026 {pw * 0.5:.1f} 1038 Q{pw * 0.5 - 345:.1f} 1026 {pw * 0.5 - 418:.1f} 864 Z" '
                f'fill="#B88462" stroke="{INK}" stroke-width="4.2"/>',
                f'<path d="M{pw * 0.5 - 370:.1f} 902 Q{pw * 0.5:.1f} 982 {pw * 0.5 + 370:.1f} 902" fill="none" stroke="#E8C299" stroke-width="5.2" opacity="0.68"/>',
                f'<circle cx="{pw * 0.5 - 155:.1f}" cy="974" r="6" fill="#FFE7A8" opacity="0.85"/>',
                f'<circle cx="{pw * 0.5:.1f}" cy="996" r="8" fill="#FFE7A8" opacity="0.90"/>',
                f'<circle cx="{pw * 0.5 + 155:.1f}" cy="974" r="6" fill="#FFE7A8" opacity="0.85"/>',
                f'<path d="M{pw * 0.5 - 412:.1f} 868 Q{pw * 0.5 - 455:.1f} 760 {pw * 0.5 - 415:.1f} 728" fill="none" stroke="{INK}" stroke-width="5.2"/>',
                _svg_brass_lantern(pw * 0.5 - 412, 778, 0.72, rng),
            ]
        fg_im = apply_watercolor_finish(_svg_to_rgba("".join(s3), pw, h), self.seed + 35, 0.07, 0.10, 0.72)
        self.layers.append((fg_im, 0.96, 0.0))

        self.lighting = SceneLighting(
            ground_y=928.0,
            key_tint=(255, 232, 196),
            key_strength=0.06,
            shadow_rgba=(92, 76, 114, 92),
            shadow_rx=180.0,
            shadow_ry=28.0,
        )

    # ----- Theme 4: Tranquil Moonlit Lotus Pond -----
    def _build_lotus_pond(self) -> None:
        pw, h, p = self.pw, self.h, self.pad
        rng = random.Random(self.seed + 404)

        # Plane 0: Deep sapphire-indigo twilight sky + bright moon reflecting into pond
        sky = _build_sky_wash(
            pw, h, self.seed + 4,
            top_rgb=(16, 26, 56), mid_rgb=(32, 54, 92), bot_rgb=(64, 86, 120),
            moon_pos=(p + 960, 198), moon_r=82.0, milky_way=False,
        )
        self.layers.append((sky, 0.08, 0.0))

        # Plane 1: Far willow/hill treeline silhouette + serene moonlit pond water gradient
        s1 = [
            '<defs><linearGradient id="pondg" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#3C5E82"/>'
            '<stop offset="45%" stop-color="#294769"/>'
            '<stop offset="100%" stop-color="#1B304D"/>'
            '</linearGradient></defs>',
            f'<path d="M-20 535 Q{pw * 0.25:.1f} 445 {pw * 0.5:.1f} 495 Q{pw * 0.75:.1f} 435 {pw + 20} 525 L{pw + 20} 610 H-20 Z" fill="#2A445E" stroke="{INK}" stroke-width="2.5" stroke-opacity="0.35"/>',
            f'<rect x="-20" y="535" width="{pw + 40}" height="{h - 515}" fill="url(#pondg)"/>',
        ]
        # Moon reflection shimmer ribbons on the water surface
        for i in range(18):
            ry = 562 + i * 24
            rw = max(24.0, 145.0 - i * 4.2 + rng.uniform(-22, 22))
            ox = rng.uniform(-16, 16)
            op = max(0.10, 0.56 - i * 0.024)
            s1.append(f'<ellipse cx="{pw * 0.5 + ox:.1f}" cy="{ry:.1f}" rx="{rw:.1f}" ry="{rng.uniform(4.2, 7.5):.1f}" fill="#FFF0C2" opacity="{op:.2f}"/>')
        water_im = apply_watercolor_finish(_svg_to_rgba("".join(s1), pw, h), self.seed + 41, 0.09, 0.10, 0.65)
        self.layers.append((water_im, 0.22, 0.0))

        # Plane 2: Floating painterly lily pads + gentle water ripple rings + soft radial-glow lotus blossoms
        s2 = [f'<defs>{_svg_soft_glow_def("lotg", "#FFE4BE", 0.58)}</defs>']
        pad_specs = [
            (p + 310, 685, 118, 34, 0.28), (p + 555, 745, 96, 28, -0.25),
            (p + 1390, 735, 110, 32, 0.35), (p + 1615, 675, 126, 36, -0.30),
            (p + 185, 795, 134, 38, 0.18), (p + 1740, 795, 132, 38, -0.20),
        ]
        for px, py, rx, ry, notch_a in pad_specs:
            # Soft pale moonlit water ripple ring around lily pad
            s2.append(f'<ellipse cx="{px:.1f}" cy="{py + 4:.1f}" rx="{rx * 1.18:.1f}" ry="{ry * 1.24:.1f}" fill="none" stroke="#9AC2D8" stroke-width="2.0" opacity="0.28"/>')
            # Soft reflection under pad
            s2.append(f'<ellipse cx="{px:.1f}" cy="{py + 8:.1f}" rx="{rx * 1.03:.1f}" ry="{ry * 1.08:.1f}" fill="#172A42" opacity="0.45"/>')
            # Lily pad with pie-notch
            d_pad = _organic_blob_path(px, py, rx, ry, rng, 18, 0.06)
            s2.append(f'<path d="{d_pad}" fill="#4A7E6E" stroke="{INK}" stroke-width="3.0"/>')
            s2.append(f'<path d="{_organic_blob_path(px - rx * 0.12, py - ry * 0.12, rx * 0.72, ry * 0.64, rng, 14, 0.08)}" fill="#699B83" opacity="0.72"/>')
            # Notch wedge
            nx1, ny1 = px + math.cos(notch_a - 0.18) * rx * 1.05, py + math.sin(notch_a - 0.18) * ry * 1.05
            nx2, ny2 = px + math.cos(notch_a + 0.18) * rx * 1.05, py + math.sin(notch_a + 0.18) * ry * 1.05
            s2.append(f'<polygon points="{px:.1f},{py:.1f} {nx1:.1f},{ny1:.1f} {nx2:.1f},{ny2:.1f}" fill="#294769"/>')

        # 3 soft glowing lotus blossoms (smooth radial gradient halo!)
        for bx, by, sc in [(p + 330, 672, 1.0), (p + 1410, 722, 0.92), (p + 1635, 662, 1.05)]:
            s2.append(f'<circle cx="{bx:.1f}" cy="{by - 12 * sc:.1f}" r="{86 * sc:.1f}" fill="url(#lotg)"/>')
            for a_deg in (-56, -28, 0, 28, 56):
                rad = math.radians(a_deg)
                tip_x = bx + math.sin(rad) * 44 * sc
                tip_y = by - math.cos(rad) * 42 * sc
                pcol = "#F5C4CC" if abs(a_deg) > 10 else "#FFF1EE"
                s2.append(
                    f'<path d="M{bx:.1f} {by:.1f} Q{bx + math.sin(rad) * 18 * sc - 14 * sc:.1f} {by - 24 * sc:.1f} '
                    f'{tip_x:.1f} {tip_y:.1f} Q{bx + math.sin(rad) * 18 * sc + 14 * sc:.1f} {by - 24 * sc:.1f} {bx:.1f} {by:.1f} Z" '
                    f'fill="{pcol}" stroke="{INK}" stroke-width="2.4"/>'
                )
            s2.append(f'<ellipse cx="{bx:.1f}" cy="{by - 6 * sc:.1f}" rx="{14 * sc:.1f}" ry="{8 * sc:.1f}" fill="#FFE48F"/>')

        pads_im = apply_watercolor_finish(_svg_to_rgba("".join(s2), pw, h), self.seed + 43, 0.07, 0.11, 0.65)
        self.layers.append((pads_im, 0.56, 0.0))

        # Plane 3: Mossy Foreground Bank + Wooden Pier Pad + Draping Upper Willow Boughs & Reeds
        s3 = [
            f'<path d="M-40 835 Q{pw * 0.25:.1f} 788 {pw * 0.5:.1f} 796 Q{pw * 0.75:.1f} 788 {pw + 40} 835 L{pw + 40} {h + 40} H-40 Z" fill="#375B57" stroke="{INK}" stroke-width="3.6"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 922, 470, 118, rng, 24, 0.04)}" fill="#A8866B" stroke="{INK}" stroke-width="3.4"/>',
            f'<path d="{_organic_blob_path(pw * 0.5, 916, 420, 96, rng, 22, 0.04)}" fill="#C9A88C" opacity="0.86"/>',
        ]
        for py_line in (878, 916, 954):
            s3.append(f'<path d="{_wobbly_line(pw * 0.5 - 380, py_line, pw * 0.5 + 380, py_line, rng, 8, 1.4)}" stroke="{INK}" stroke-width="2.4" opacity="0.42"/>')
        # Soft mossy tufts tucking over edges of the wooden pad so it blends organically into the bank
        for mx_t, my_t, mr_t in [(pw * 0.5 - 435, 938, 48), (pw * 0.5 - 365, 995, 42), (pw * 0.5 + 430, 945, 50), (pw * 0.5 + 355, 998, 40)]:
            s3.append(f'<path d="{_organic_blob_path(mx_t, my_t, mr_t * 1.25, mr_t * 0.65, rng, 14, 0.14)}" fill="#467264" stroke="{INK}" stroke-width="2.0" stroke-opacity="0.45"/>')
            s3.append(f'<path d="{_organic_blob_path(mx_t - 4, my_t - 6, mr_t * 0.85, mr_t * 0.45, rng, 12, 0.14)}" fill="#69947D" opacity="0.82"/>')

        # Graceful weeping willow strands draping softly from top-left & top-right storybook edges
        for wx_b, length, sway in [
            (p + 70, 340, 36), (p + 155, 290, 44), (p + 250, 235, 38), (p + 340, 180, 30),
            (p + 1580, 185, -30), (p + 1675, 240, -38), (p + 1770, 295, -42), (p + 1855, 350, -34),
        ]:
            s3.append(f'<path d="M{wx_b:.1f} -10 Q{wx_b + sway * 0.4:.1f} {length * 0.5:.1f} {wx_b + sway:.1f} {length:.1f}" fill="none" stroke="#365A54" stroke-width="3.6" opacity="0.82"/>')
            for k in range(5, int(length), 36):
                u = k / length
                lx = wx_b + sway * (0.4 * 2 * (1 - u) * u + u * u)
                ly = k
                lside = 1 if (k // 36) % 2 == 0 else -1
                s3.append(f'<ellipse cx="{lx + lside * 10:.1f}" cy="{ly:.1f}" rx="12" ry="4.5" transform="rotate({lside * 34} {lx + lside * 10:.1f} {ly:.1f})" fill="#558273" stroke="{INK}" stroke-width="1.2" stroke-opacity="0.45"/>')

        # Left & right graceful watercolor reeds and cattails framing the composition
        for side_x in (p + 105, p + 165, p + 225, p + 1695, p + 1755, p + 1815):
            lean = 45 if side_x < pw * 0.5 else -45
            rh = rng.uniform(290, 420)
            s3.append(f'<path d="M{side_x:.1f} {h + 20} Q{side_x + lean * 0.45:.1f} {h - rh * 0.55:.1f} {side_x + lean:.1f} {h - rh:.1f}" fill="none" stroke="#3F665B" stroke-width="6.5"/>')
            s3.append(f'<path d="M{side_x + 14:.1f} {h + 20} Q{side_x + 14 + lean * 0.65:.1f} {h - rh * 0.5:.1f} {side_x + 14 + lean * 1.15:.1f} {h - rh * 0.82:.1f}" fill="none" stroke="#5D8775" stroke-width="4.5"/>')
            cx_t, cy_t = side_x + lean * 0.85, h - rh * 0.84
            s3.append(f'<ellipse cx="{cx_t:.1f}" cy="{cy_t:.1f}" rx="9" ry="30" fill="#6D463B" stroke="{INK}" stroke-width="2.6"/>')

        s3.append(_svg_brass_lantern(p + 448, 845, 0.92, rng))
        fg_im = apply_watercolor_finish(_svg_to_rgba("".join(s3), pw, h), self.seed + 47, 0.08, 0.12, 0.72)
        self.layers.append((fg_im, 0.98, 0.0))

        self.lighting = SceneLighting(
            ground_y=922.0,
            key_tint=(244, 224, 184),
            key_strength=0.065,
            shadow_rgba=(42, 36, 48, 102),
            shadow_rx=182.0,
            shadow_ry=30.0,
        )

    # ----- Per-frame 2.5D parallax rendering + live stars/fireflies + character integration -----

    def render_background(
        self,
        t: float,
        pan_x: float = 0.0,
        pan_y: float = 0.0,
        bg_zoom: float = 1.0,
        zoom_anchor_y: float = 0.36,
    ) -> Image.Image:
        """Composite all pre-rendered watercolor parallax planes + live stars & fireflies."""
        canvas = Image.new("RGBA", (self.w, self.h), (16, 20, 44, 255))
        for layer, px_factor, drift in self.layers:
            # C-infinity smooth drift bounded cleanly inside overscan (zero wrap or jump at any t!)
            if drift != 0.0:
                amp = min(self.pad * 0.65, abs(drift) * 16.0)
                drift_px = amp * math.sin(t * (abs(drift) / max(amp, 1.0))) * (1.0 if drift > 0.0 else -1.0)
            else:
                drift_px = 0.0
            ox = int(round(-self.pad - pan_x * px_factor + drift_px))
            ox = max(-self.pad * 2, min(0, ox))
            oy = int(round(-pan_y * px_factor))
            canvas.alpha_composite(layer, (ox, oy))

        self._draw_ambient_particles(canvas, t)

        # True camera zoom for close-up framing (keeps horizon/canopies coherent behind close-up actor!)
        if bg_zoom > 1.002:
            cw = self.w / bg_zoom
            ch = self.h / bg_zoom
            x0 = (self.w - cw) * 0.5
            y0 = max(0.0, min(self.h - ch, self.h * zoom_anchor_y - ch * zoom_anchor_y))
            canvas = canvas.crop((x0, y0, x0 + cw, y0 + ch)).resize((self.w, self.h), Image.Resampling.BILINEAR)
        return canvas

    def _draw_ambient_particles(self, canvas: Image.Image, t: float) -> None:
        fx = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(fx)
        # Stars: for cozy_bedroom restrict stars to the arched window sky region!
        for sx, sy, sr, ph in self.stars:
            if self.theme == "cozy_bedroom":
                if not (195 <= sx <= 645 and 120 <= sy <= 545):
                    continue
            tw = 0.45 + 0.55 * math.sin(t * 2.1 + ph)
            a = int(round(215 * tw))
            r = sr * (0.75 + 0.35 * tw)
            d.line([(sx - r * 2.2, sy), (sx + r * 2.2, sy)], fill=(255, 248, 220, a), width=2)
            d.line([(sx, sy - r * 2.2), (sx, sy + r * 2.2)], fill=(255, 248, 220, a), width=2)
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 252, 234, min(255, a + 30)))

        # Warm drifting bedtime fireflies / lantern motes
        n_flies = 8 if self.theme == "cozy_bedroom" else len(self.flies)
        for bx, by, r, sp, ph in self.flies[:n_flies]:
            x = bx + math.sin(t * sp + ph) * 32.0
            y = by + math.cos(t * (sp * 0.78) + ph * 1.3) * 22.0 - (t * 3.5) % 90.0
            pulse = 0.42 + 0.58 * math.sin(t * 1.8 + ph * 2.0)
            d.ellipse([x - r * 3.2, y - r * 3.2, x + r * 3.2, y + r * 3.2], fill=(255, 214, 128, int(round(58 * pulse))))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 244, 200, int(round(205 * pulse))))
        canvas.alpha_composite(fx)

    def composite_character(
        self,
        canvas: Image.Image,
        char_im: Image.Image,
        cx: float,
        foot_y: float,
        size: int,
        foot_frac: float = 0.935,
        draw_shadow: bool = True,
    ) -> None:
        """Composite HuaHua onto the watercolor stage with grounded contact shadow + warm bounce tint."""
        if draw_shadow:
            srx = self.lighting.shadow_rx * (size / 780.0)
            sry = self.lighting.shadow_ry * (size / 780.0)
            pad = 40
            sw, sh = int(round(srx * 2 + pad * 2)), int(round(sry * 2 + pad * 2))
            sh_im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            ImageDraw.Draw(sh_im).ellipse([pad, pad, sw - pad, sh - pad], fill=self.lighting.shadow_rgba)
            sh_im = sh_im.filter(ImageFilter.GaussianBlur(22))
            canvas.alpha_composite(sh_im, (int(round(cx - sw / 2)), int(round(foot_y - sh / 2))))

        resized = char_im.resize((size, size), Image.Resampling.LANCZOS)
        # Subtle warm scene bounce tint so HuaHua belongs inside the lantern/moonlight world
        if self.lighting.key_strength > 0.0:
            arr = np.asarray(resized, dtype=np.float32)
            a = arr[..., 3:4] / 255.0
            tint = np.array(self.lighting.key_tint, dtype=np.float32)
            k = self.lighting.key_strength
            arr[..., :3] = np.clip(arr[..., :3] * (1.0 - k) + tint * k, 0.0, 255.0) * (a > 0.004) + arr[..., :3] * (a <= 0.004)
            resized = Image.fromarray(arr.astype(np.uint8), "RGBA")

        x0 = int(round(cx - size / 2.0))
        y0 = int(round(foot_y - size * foot_frac))
        canvas.alpha_composite(resized, (x0, y0))
