"""Reusable Procedural Hand-Inked Watercolor Story Cast & Props Engine (Zero AI APIs).

Every prop and supporting storybook friend is generated via `resvg_py` organic SVG +
the exact `#4A3832` warm espresso ink & `apply_watercolor_finish()` cold-press paper wash
used by `WatercolorStage`, so supporting characters (sleepy cloud, lavender-pajama bunny,
pond frog, crescent moon boat, bedtime pillow, glowing delivery star) belong to the EXACT
same illustrated picture-book universe as HuaHua!

All props support lightweight per-frame storybook animation (breathing, gentle bobbing,
starlight pulsing, and Bezier delivery flight paths `x0,y0 -> x1,y1` with stardust trail).
"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from typing import Any

from PIL import Image, ImageDraw

from .watercolor_stage import (
    INK,
    _organic_blob_path,
    _svg_brass_lantern,
    _svg_soft_glow_def,
    _svg_to_rgba,
    apply_watercolor_finish,
)


def _smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


@lru_cache(maxsize=32)
def _build_prop_sprite(kind: str, seed: int = 42, variant: str = "default") -> Image.Image:
    """Build and cache a high-resolution watercolor RGBA sprite for a story prop/friend."""
    rng = random.Random(seed)

    if kind == "glowing_star":
        w, h = 260, 260
        cx, cy = 130.0, 130.0
        # Soft multi-stop radial starlight aura + plump hand-drawn rounded 5-point golden star
        pts = []
        r_out, r_in = 46.0, 23.0
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        d = []
        for i in range(10):
            p0 = pts[i]
            p1 = pts[(i + 1) % 10]
            mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
            if i == 0:
                prev = pts[-1]
                d.append(f"M{0.5 * (prev[0] + p0[0]):.1f} {0.5 * (prev[1] + p0[1]):.1f}")
            d.append(f"Q{p0[0]:.1f} {p0[1]:.1f} {mx:.1f} {my:.1f}")
        d.append("Z")
        star_d = " ".join(d)
        s = [
            f'<defs>'
            f'{_svg_soft_glow_def("sg1", "#FFE48E", 0.78)}'
            f'<radialGradient id="sfill" cx="42%" cy="38%" r="65%">'
            f'<stop offset="0%" stop-color="#FFFDF0"/>'
            f'<stop offset="55%" stop-color="#FFE38A"/>'
            f'<stop offset="100%" stop-color="#F1B654"/>'
            f'</radialGradient></defs>',
            f'<circle cx="{cx}" cy="{cy}" r="118" fill="url(#sg1)"/>',
            f'<path d="{star_d}" fill="url(#sfill)" stroke="{INK}" stroke-width="4.2"/>',
            # Cute sleepy tiny rosy cheeks & sweet closed smile on the little star!
            f'<ellipse cx="{cx - 12:.1f}" cy="{cy + 4:.1f}" rx="5.5" ry="3.2" fill="#F29E95" opacity="0.65"/>',
            f'<ellipse cx="{cx + 12:.1f}" cy="{cy + 4:.1f}" rx="5.5" ry="3.2" fill="#F29E95" opacity="0.65"/>',
            f'<path d="M{cx - 5:.1f} {cy + 4:.1f} Q{cx:.1f} {cy + 9:.1f} {cx + 5:.1f} {cy + 4:.1f}" fill="none" stroke="{INK}" stroke-width="2.4"/>',
            f'<circle cx="{cx - 9:.1f}" cy="{cy - 3:.1f}" r="2.6" fill="{INK}"/>',
            f'<circle cx="{cx + 9:.1f}" cy="{cy - 3:.1f}" r="2.6" fill="{INK}"/>',
        ]
        return _svg_to_rgba("".join(s), w, h)

    if kind == "sleepy_cloud":
        # Plump cotton-candy little cloud with rosy cheeks, closed drowsy eyes & gentle yawn/smile!
        w, h = 540, 400
        cx, cy = 270.0, 215.0
        warm_glow = variant == "lit"
        top_c = "#FFF8E8" if warm_glow else "#F7F2FA"
        mid_c = "#F3E4DF" if warm_glow else "#E2DAF0"
        sh_c = "#D6BFC8" if warm_glow else "#B9B0D4"
        s = [f'<defs>{_svg_soft_glow_def("clg", "#FFE4A0", 0.58 if warm_glow else 0.22)}</defs>']
        if warm_glow:
            s.append(f'<circle cx="{cx}" cy="{cy - 20}" r="230" fill="url(#clg)"/>')
        # Merged plump cloud silhouette (underbelly + soft fluffy crown puffs)
        puffs = [
            (-118, 22, 76, 62), (-54, -46, 92, 78), (54, -42, 88, 76),
            (122, 24, 74, 60), (0, 32, 148, 74),
        ]
        # Outer espresso ink silhouette pass
        for ox, oy, rx, ry in puffs:
            s.append(f'<ellipse cx="{cx + ox:.1f}" cy="{cy + oy:.1f}" rx="{rx + 4:.1f}" ry="{ry + 4:.1f}" fill="{INK}"/>')
        # Shadow fill
        for ox, oy, rx, ry in puffs:
            s.append(f'<ellipse cx="{cx + ox:.1f}" cy="{cy + oy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{sh_c}"/>')
        # Mid soft body
        for ox, oy, rx, ry in puffs:
            s.append(f'<ellipse cx="{cx + ox:.1f}" cy="{cy + oy - 8:.1f}" rx="{rx * 0.94:.1f}" ry="{ry * 0.88:.1f}" fill="{mid_c}"/>')
        # Bright sunlit cream top puffs
        for ox, oy, rx, ry in puffs[:4]:
            s.append(f'<ellipse cx="{cx + ox - 4:.1f}" cy="{cy + oy - 16:.1f}" rx="{rx * 0.80:.1f}" ry="{ry * 0.68:.1f}" fill="{top_c}"/>')
        # Rosy warm cheeks
        s.append(f'<ellipse cx="{cx - 64:.1f}" cy="{cy + 26:.1f}" rx="26" ry="15" fill="#F4A5A2" opacity="0.58"/>')
        s.append(f'<ellipse cx="{cx + 64:.1f}" cy="{cy + 26:.1f}" rx="26" ry="15" fill="#F4A5A2" opacity="0.58"/>')
        # Sleepy closed curved eyelashes
        s.append(f'<path d="M{cx - 66:.1f} {cy + 4:.1f} Q{cx - 42:.1f} {cy + 22:.1f} {cx - 18:.1f} {cy + 4:.1f}" fill="none" stroke="{INK}" stroke-width="5.2"/>')
        s.append(f'<path d="M{cx + 18:.1f} {cy + 4:.1f} Q{cx + 42:.1f} {cy + 22:.1f} {cx + 66:.1f} {cy + 4:.1f}" fill="none" stroke="{INK}" stroke-width="5.2"/>')
        if variant == "yawn":
            # Cute round sleepy yawn mouth
            s.append(f'<ellipse cx="{cx:.1f}" cy="{cy + 36:.1f}" rx="15" ry="19" fill="#DA898E" stroke="{INK}" stroke-width="4.2"/>')
            s.append(f'<ellipse cx="{cx:.1f}" cy="{cy + 44:.1f}" rx="9" ry="7" fill="#F2B4B2"/>')
        else:
            # Sweet peaceful sleepy smile
            s.append(f'<path d="M{cx - 16:.1f} {cy + 30:.1f} Q{cx:.1f} {cy + 44:.1f} {cx + 16:.1f} {cy + 30:.1f}" fill="none" stroke="{INK}" stroke-width="4.6"/>')
        return apply_watercolor_finish(_svg_to_rgba("".join(s), w, h), seed + 11, 0.06, 0.08, 0.65)

    if kind == "sleepy_bunny":
        # Cozy storybook cottage doorway/porch with warm glowing round window + drowsy seated bunny
        # leaning comfortably against the doorway hugging her plump pink pillow (NEVER standing in an open field!)
        w, h = 680, 620
        bx, by = 295.0, 405.0
        s = [
            f'<defs>'
            f'{_svg_soft_glow_def("winlg", "#FFE090", 0.62)}'
            f'<radialGradient id="bfur" cx="44%" cy="38%" r="62%">'
            f'<stop offset="0%" stop-color="#FFFDF8"/><stop offset="72%" stop-color="#F5EDE2"/><stop offset="100%" stop-color="#DFD2C5"/>'
            f'</radialGradient>'
            f'<linearGradient id="bpj" x1="0%" y1="0%" x2="0%" y2="100%">'
            f'<stop offset="0%" stop-color="#C9BAE0"/><stop offset="100%" stop-color="#9B89BC"/>'
            f'</linearGradient>'
            f'<radialGradient id="bpil" cx="42%" cy="36%" r="62%">'
            f'<stop offset="0%" stop-color="#FFE8EA"/><stop offset="70%" stop-color="#F3BDC4"/><stop offset="100%" stop-color="#DB98A6"/>'
            f'</radialGradient></defs>',
            # Cozy foreground mushroom-roof garden cottage corner on right!
            f'<ellipse cx="380" cy="568" rx="255" ry="34" fill="#23363B" opacity="0.40"/>',
            # Cream plaster cottage wall
            f'<path d="M180 552 L192 248 Q380 218 615 248 L628 552 Z" fill="#C9B29E" stroke="{INK}" stroke-width="4.6"/>',
            # Soft overhanging curved shingle roof
            f'<path d="M118 262 Q380 86 664 252 Q652 288 610 278 Q380 226 164 278 Q128 286 118 262 Z" fill="#8C564C" stroke="{INK}" stroke-width="4.8"/>',
            f'<path d="M168 238 Q380 128 606 234" fill="none" stroke="#B67C6D" stroke-width="5.5" opacity="0.55"/>',
            # Warm arched wooden cottage doorway behind the seated bunny (tall arch framing long bunny ears!)
            f'<path d="M210 548 L210 342 A96 96 0 0 1 402 342 L402 548 Z" fill="#63453B" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M228 548 L228 350 A78 78 0 0 1 384 350 L384 548 Z" fill="#8D6550" stroke="{INK}" stroke-width="3.2"/>',
            # Warm glowing round cottage window to the right of the door
            f'<circle cx="508" cy="364" r="98" fill="url(#winlg)"/>',
            f'<circle cx="508" cy="364" r="46" fill="#FFE7A2" stroke="{INK}" stroke-width="4.2"/>',
            f'<line x1="508" y1="318" x2="508" y2="410" stroke="{INK}" stroke-width="3.2"/>',
            f'<line x1="462" y1="364" x2="554" y2="364" stroke="{INK}" stroke-width="3.2"/>',
            # Curved stone doorstep + warm porch cushion where bunny sits!
            f'<path d="M148 552 Q306 520 462 552 Q470 584 306 592 Q142 584 148 552 Z" fill="#B5A698" stroke="{INK}" stroke-width="4.2"/>',
            f'<ellipse cx="{bx}" cy="542" rx="110" ry="24" fill="#E8D8CA" stroke="{INK}" stroke-width="3.0"/>',
            # Seated drowsy bunny (tilted slightly right, leaning cozy against doorframe!)
            f'<g transform="rotate(5 {bx} {by + 45})">',
            # Unmistakable tall soft bunny ears (left tall gentle tilt, right adorably soft-bent bunny ear!)
            f'<path d="M{bx - 36} {by - 88} Q{bx - 64} {by - 208} {bx - 24} {by - 210} Q{bx + 4} {by - 206} {bx - 6} {by - 92} Z" fill="url(#bfur)" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M{bx - 32} {by - 96} Q{bx - 48} {by - 182} {bx - 24} {by - 186} Q{bx - 8} {by - 182} {bx - 12} {by - 98} Z" fill="#F4C2C4" opacity="0.82"/>',
            f'<path d="M{bx + 12} {by - 92} Q{bx + 36} {by - 206} {bx + 76} {by - 188} Q{bx + 94} {by - 166} {bx + 44} {by - 86} Z" fill="url(#bfur)" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M{bx + 20} {by - 98} Q{bx + 38} {by - 178} {bx + 64} {by - 168} Q{bx + 72} {by - 154} {bx + 36} {by - 94} Z" fill="#F4C2C4" opacity="0.82"/>',
            # Seated rounded body in lavender pajamas (sitting down on porch cushion!)
            f'<path d="M{bx - 76} {by + 124} Q{bx - 86} {by + 22} {bx - 48} {by - 6} H{bx + 48} Q{bx + 86} {by + 22} {bx + 76} {by + 124} Q{bx} {by + 144} {bx - 76} {by + 124} Z" fill="url(#bpj)" stroke="{INK}" stroke-width="4.6"/>',
            # Cute tucked seated feet resting forward on the stone doorstep
            f'<ellipse cx="{bx - 56}" cy="{by + 126}" rx="34" ry="22" fill="url(#bfur)" stroke="{INK}" stroke-width="4.2"/>',
            f'<ellipse cx="{bx + 56}" cy="{by + 126}" rx="34" ry="22" fill="url(#bfur)" stroke="{INK}" stroke-width="4.2"/>',
            f'<ellipse cx="{bx - 56}" cy="{by + 128}" rx="12" ry="9" fill="#F2B2B6" opacity="0.72"/>',
            f'<ellipse cx="{bx + 56}" cy="{by + 128}" rx="12" ry="9" fill="#F2B2B6" opacity="0.72"/>',
            # Round sleepy head resting gently onto the pink pillow
            f'<ellipse cx="{bx}" cy="{by - 48}" rx="78" ry="66" fill="url(#bfur)" stroke="{INK}" stroke-width="4.6"/>',
            f'<ellipse cx="{bx - 42}" cy="{by - 34}" rx="17" ry="10" fill="#F4A4A4" opacity="0.56"/>',
            f'<ellipse cx="{bx + 42}" cy="{by - 34}" rx="17" ry="10" fill="#F4A4A4" opacity="0.56"/>',
            f'<path d="M{bx - 44} {by - 50} Q{bx - 28} {by - 39} {bx - 12} {by - 50}" fill="none" stroke="{INK}" stroke-width="4.2"/>',
            f'<path d="M{bx + 12} {by - 50} Q{bx + 28} {by - 39} {bx + 44} {by - 50}" fill="none" stroke="{INK}" stroke-width="4.2"/>',
            f'<ellipse cx="{bx}" cy="{by - 34}" rx="7.5" ry="5.5" fill="#EA9B9E" stroke="{INK}" stroke-width="2.2"/>',
            f'<path d="M{bx - 12} {by - 24} Q{bx - 6} {by - 17} {bx} {by - 24} Q{bx + 6} {by - 17} {bx + 12} {by - 24}" fill="none" stroke="{INK}" stroke-width="3.4"/>',
            # Plump pink soft pillow hugged tightly in her lap
            f'<rect x="{bx - 64}" y="{by + 12}" width="128" height="96" rx="34" fill="url(#bpil)" stroke="{INK}" stroke-width="4.2"/>',
            f'<path d="M{bx - 46} {by + 30} Q{bx} {by + 22} {bx + 46} {by + 30}" fill="none" stroke="#FFF4F4" stroke-width="3.6" opacity="0.72"/>',
            # Lavender sleeves & cream paws curled snugly around the pillow
            f'<path d="M{bx - 74} {by + 26} Q{bx - 84} {by + 68} {bx - 46} {by + 74} Q{bx - 26} {by + 74} {bx - 32} {by + 52} Q{bx - 48} {by + 42} {bx - 60} {by + 22} Z" fill="url(#bpj)" stroke="{INK}" stroke-width="4.0"/>',
            f'<ellipse cx="{bx - 38}" cy="{by + 62}" rx="15" ry="12" fill="url(#bfur)" stroke="{INK}" stroke-width="3.6"/>',
            f'<path d="M{bx + 74} {by + 26} Q{bx + 84} {by + 68} {bx + 46} {by + 74} Q{bx + 26} {by + 74} {bx + 32} {by + 52} Q{bx + 48} {by + 42} {bx + 60} {by + 22} Z" fill="url(#bpj)" stroke="{INK}" stroke-width="4.0"/>',
            f'<ellipse cx="{bx + 38}" cy="{by + 62}" rx="15" ry="12" fill="url(#bfur)" stroke="{INK}" stroke-width="3.6"/>',
            f'</g>',
        ]
        return apply_watercolor_finish(_svg_to_rgba("".join(s), w, h), seed + 22, 0.06, 0.10, 0.68)

    if kind == "sleepy_frog":
        # Cute round sage-green storybook frog sitting peacefully on a large foreground lily pad!
        w, h = 440, 340
        cx, cy = 220.0, 175.0
        s = [
            f'<defs>'
            f'<radialGradient id="frg" cx="44%" cy="36%" r="64%">'
            f'<stop offset="0%" stop-color="#B8D98E"/><stop offset="68%" stop-color="#7EB16E"/><stop offset="100%" stop-color="#588958"/>'
            f'</radialGradient></defs>',
            # Big cozy foreground lily pad beneath the frog
            f'<path d="{_organic_blob_path(cx, 258, 176, 52, rng, 20, 0.05)}" fill="#4A826E" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="{_organic_blob_path(cx - 12, 252, 134, 36, rng, 16, 0.06)}" fill="#6EA487" opacity="0.72"/>',
            f'<polygon points="{cx + 8},258 {cx + 168},238 {cx + 178},264" fill="#294769"/>',
            # Soft shadow under frog
            f'<ellipse cx="{cx}" cy="242" rx="96" ry="22" fill="#27463F" opacity="0.45"/>',
            # Back tucked frog legs
            f'<ellipse cx="{cx - 72}" cy="222" rx="42" ry="30" fill="#6B9E64" stroke="{INK}" stroke-width="4.6"/>',
            f'<ellipse cx="{cx + 72}" cy="222" rx="42" ry="30" fill="#6B9E64" stroke="{INK}" stroke-width="4.6"/>',
            # Chubby round green body & cream belly
            f'<ellipse cx="{cx}" cy="186" rx="92" ry="74" fill="url(#frg)" stroke="{INK}" stroke-width="5.0"/>',
            f'<ellipse cx="{cx}" cy="204" rx="64" ry="44" fill="#EFF3C8" opacity="0.92"/>',
            # Top round frog eye bumps
            f'<circle cx="{cx - 46}" cy="112" r="34" fill="url(#frg)" stroke="{INK}" stroke-width="5.0"/>',
            f'<circle cx="{cx + 46}" cy="112" r="34" fill="url(#frg)" stroke="{INK}" stroke-width="5.0"/>',
            # Re-fill forehead bridge so eye bumps merge smoothly
            f'<ellipse cx="{cx}" cy="144" rx="74" ry="36" fill="url(#frg)"/>',
            # Happy squinting curved closed eyes + rosy cheeks + gentle serene smile
            f'<path d="M{cx - 60} 114 Q{cx - 46} 100 {cx - 32} 114" fill="none" stroke="{INK}" stroke-width="4.8"/>',
            f'<path d="M{cx + 32} 114 Q{cx + 46} 100 {cx + 60} 114" fill="none" stroke="{INK}" stroke-width="4.8"/>',
            f'<ellipse cx="{cx - 58}" cy="156" rx="18" ry="10" fill="#F29E9A" opacity="0.62"/>',
            f'<ellipse cx="{cx + 58}" cy="156" rx="18" ry="10" fill="#F29E9A" opacity="0.62"/>',
            f'<path d="M{cx - 34} 160 Q{cx} 182 {cx + 34} 160" fill="none" stroke="{INK}" stroke-width="4.6"/>',
            # Little front hands resting neatly on the lily pad
            f'<path d="M{cx - 42} 226 Q{cx - 36} 248 {cx - 24} 244" fill="none" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M{cx + 42} 226 Q{cx + 36} 248 {cx + 24} 244" fill="none" stroke="{INK}" stroke-width="4.4"/>',
        ]
        return apply_watercolor_finish(_svg_to_rgba("".join(s), w, h), seed + 33, 0.06, 0.09, 0.65)

    if kind == "moon_boat":
        # Movable hand-inked wooden crescent star-boat with plush cream cushion & bow fairy lantern!
        w, h = 980, 360
        cx = 505.0
        s = [
            # Soft cloud cushion beneath the hull
            f'<ellipse cx="{cx}" cy="296" rx="370" ry="44" fill="#9A92C0" opacity="0.45"/>',
            # Cream quilt cushion inside boat
            f'<ellipse cx="{cx}" cy="202" rx="322" ry="48" fill="#FFF7EB" stroke="{INK}" stroke-width="3.0" stroke-opacity="0.45"/>',
            # Wooden crescent boat hull with graceful upturned prows
            f'<path d="M{cx - 395:.1f} 158 Q{cx:.1f} 254 {cx + 395:.1f} 158 '
            f'Q{cx + 328:.1f} 314 {cx:.1f} 326 Q{cx - 328:.1f} 314 {cx - 395:.1f} 158 Z" '
            f'fill="#B88462" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M{cx - 350:.1f} 196 Q{cx:.1f} 274 {cx + 350:.1f} 196" fill="none" stroke="#E8C299" stroke-width="5.2" opacity="0.68"/>',
            f'<circle cx="{cx - 148:.1f}" cy="264" r="6" fill="#FFE7A8" opacity="0.88"/>',
            f'<circle cx="{cx:.1f}" cy="284" r="8" fill="#FFE7A8" opacity="0.92"/>',
            f'<circle cx="{cx + 148:.1f}" cy="264" r="6" fill="#FFE7A8" opacity="0.88"/>',
            # Hanging fairy lantern at left prow
            f'<path d="M{cx - 390:.1f} 162 Q{cx - 436:.1f} 66 {cx - 398:.1f} 36" fill="none" stroke="{INK}" stroke-width="5.2"/>',
            _svg_brass_lantern(cx - 394, 88, 0.72, rng),
        ]
        return apply_watercolor_finish(_svg_to_rgba("".join(s), w, h), seed + 44, 0.07, 0.10, 0.68)

    if kind == "bedside_pillow":
        # Full cozy bed corner: wooden headboard edge + plump ruffled pillow + draped patchwork quilt!
        w, h = 680, 440
        s = [
            f'<defs>'
            f'<radialGradient id="plw" cx="42%" cy="35%" r="65%">'
            f'<stop offset="0%" stop-color="#FFFDF8"/><stop offset="68%" stop-color="#F7EAE0"/><stop offset="100%" stop-color="#DFC9BE"/>'
            f'</radialGradient>'
            f'<linearGradient id="qlt" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="#E9C2BA"/><stop offset="50%" stop-color="#D7A7AE"/><stop offset="100%" stop-color="#B58A9D"/>'
            f'</linearGradient></defs>',
            # Soft curved warm wooden bed headboard behind right side of pillow
            f'<path d="M295 250 L295 82 Q480 42 648 92 L658 310 Z" fill="#8C6450" stroke="{INK}" stroke-width="4.6"/>',
            f'<path d="M322 240 L322 106 Q480 74 624 114 L632 290 Z" fill="#A27962" stroke="{INK}" stroke-width="3.0"/>',
            # Soft shadow under pillow on mattress
            f'<ellipse cx="350" cy="340" rx="265" ry="48" fill="#5D4B63" opacity="0.30"/>',
            # Plump ruffled cream bedtime pillow leaning naturally against the headboard
            f'<path d="M108 248 Q98 148 212 138 Q350 124 495 140 Q598 152 590 252 Q596 332 488 342 Q345 352 204 340 Q100 328 108 248 Z" fill="url(#plw)" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M138 244 Q134 174 222 166 Q350 154 480 166 Q564 174 560 246 Q564 306 476 314 Q348 322 218 312 Q132 302 138 244 Z" fill="none" stroke="#E4CFC4" stroke-width="3.2" stroke-dasharray="11 9"/>',
            # Warm draped patchwork quilt mound tucked cleanly across lower bed
            f'<path d="M44 352 Q186 254 415 268 Q565 276 664 316 L664 426 L28 426 Z" fill="url(#qlt)" stroke="{INK}" stroke-width="4.4"/>',
            f'<path d="M68 358 Q205 282 418 294 Q550 302 648 336" fill="none" stroke="#FFF4EA" stroke-width="3.6" stroke-dasharray="14 10" opacity="0.72"/>',
            # Subtle pastel quilt squares
            f'<path d="M240 288 L220 422 M430 294 L445 422" fill="none" stroke="#FFF4EA" stroke-width="2.4" opacity="0.35"/>',
        ]
        return apply_watercolor_finish(_svg_to_rgba("".join(s), w, h), seed + 55, 0.06, 0.10, 0.68)

    raise ValueError(f"Unknown story prop kind: {kind!r}")


def render_story_props(
    canvas: Image.Image,
    props: list[dict[str, Any]],
    lt: float,
    shot_dur: float,
    t_global: float,
    layer: str = "back",
) -> None:
    """Render declarative story props (`layer='back'` behind HuaHua or `layer='front'` in front)."""
    for prop in props:
        if str(prop.get("layer", "back")) != layer:
            continue
        kind = str(prop["kind"])
        seed = int(prop.get("seed", 42))
        variant = str(prop.get("variant", "default"))

        # Optional appear/vanish timing inside shot
        t_show = float(prop.get("t_start", 0.0))
        t_hide = float(prop.get("t_end", shot_dur + 10.0))
        if lt < t_show or lt > t_hide:
            continue

        # Smooth movement along optional path (with gentle arched Bezier lift for flying stars!)
        move_start = float(prop.get("move_start", 0.0))
        move_end = float(prop.get("move_end", shot_dur))
        u = _smooth((lt - move_start) / max(0.05, move_end - move_start)) if move_end > move_start else 1.0

        x0 = float(prop.get("x0", prop.get("x", 1340.0)))
        y0 = float(prop.get("y0", prop.get("y", 720.0)))
        x1 = float(prop.get("x1", x0))
        y1 = float(prop.get("y1", y0))
        arc_y = float(prop.get("arc_y", 0.0))

        cx = x0 + (x1 - x0) * u
        cy = y0 + (y1 - y0) * u - arc_y * math.sin(math.pi * u)

        # Gentle living motion (breathing/bobbing/star pulse)
        bob_amp = float(prop.get("bob_amp", 7.0 if kind in ("sleepy_cloud", "glowing_star") else 3.0))
        bob_freq = float(prop.get("bob_freq", 1.5))
        phase = float(prop.get("phase", 0.0))
        cy += bob_amp * math.sin(t_global * bob_freq + phase)

        # Optional glowing variant switch once star lands!
        lit_after = prop.get("lit_after")
        if lit_after is not None and lt >= float(lit_after):
            variant = "lit"

        scale0 = float(prop.get("scale0", prop.get("scale", 1.0)))
        scale1 = float(prop.get("scale1", scale0))
        scale = scale0 + (scale1 - scale0) * u
        if kind == "glowing_star":
            scale *= 1.0 + 0.07 * math.sin(t_global * 3.0 + phase)
        elif kind in ("sleepy_bunny", "sleepy_frog"):
            # Subtle sleeping chest breath scale
            scale *= 1.0 + 0.014 * math.sin(t_global * 1.9 + phase)

        # Draw delicate sparkling stardust breadcrumb trail behind a moving star!
        if kind == "glowing_star" and (abs(x1 - x0) > 10.0 or abs(y1 - y0) > 10.0) and 0.03 < u < 0.98:
            trail = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            td = ImageDraw.Draw(trail)
            for k in range(1, 7):
                uk = max(0.0, u - k * 0.055)
                tx = x0 + (x1 - x0) * uk
                ty = y0 + (y1 - y0) * uk - arc_y * math.sin(math.pi * uk) + math.sin(k * 1.7 + t_global * 3.0) * 6.0
                r = max(2.0, (7 - k) * 1.6)
                a = int(round((1.0 - k / 7.2) * 195))
                td.ellipse([tx - r * 2.2, ty - r * 2.2, tx + r * 2.2, ty + r * 2.2], fill=(255, 224, 134, a // 3))
                td.ellipse([tx - r, ty - r, tx + r, ty + r], fill=(255, 250, 220, a))
            canvas.alpha_composite(trail)

        sprite = _build_prop_sprite(kind, seed, variant)
        if prop.get("flip_x"):
            sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        sw = max(8, int(round(sprite.width * scale)))
        sh = max(8, int(round(sprite.height * scale)))
        im = sprite.resize((sw, sh), Image.Resampling.LANCZOS)

        # Smooth fade-in / fade-out if bounded
        fade = 1.0
        if t_show > 0.0:
            fade *= _smooth((lt - t_show) / 0.35)
        if t_hide < shot_dur:
            fade *= 1.0 - _smooth((lt - (t_hide - 0.35)) / 0.35)
        if fade < 0.99:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v: int(v * fade)))

        canvas.alpha_composite(im, (int(round(cx - sw * 0.5)), int(round(cy - sh * 0.5))))
