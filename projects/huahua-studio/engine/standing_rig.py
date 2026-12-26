#!/usr/bin/env python3
"""Manifest-driven 4-layer Modular Standing Actor (0.00px belly pull, 0.00px face slip)."""
from __future__ import annotations
import json, math
from pathlib import Path
import numpy as np
from PIL import Image
from .arap_mesh import ARAPDeformer, build_silhouette_mesh, prepare_premul, rasterize_mesh


def feather_shoulder_cap(arm_rgba: np.ndarray, is_right: bool) -> np.ndarray:
    """Softly feather top-inner shoulder edge so arm melts cleanly into tabby torso."""
    out = arm_rgba.copy()
    H, W = out.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    u_top = np.clip((yy - H * 0.01) / (H * 0.16), 0.0, 1.0)
    u_in = (
        np.clip((xx - W * 0.04) / (W * 0.42), 0.0, 1.0)
        if is_right
        else np.clip(((W - 1 - xx) - W * 0.04) / (W * 0.42), 0.0, 1.0)
    )
    fade = np.clip(np.maximum(u_top, u_in), 0.0, 1.0)
    fade = fade * fade * (3.0 - 2.0 * fade)
    out[..., 3] = np.round(out[..., 3].astype(np.float32) * (0.25 + 0.75 * fade)).astype(np.uint8)
    return out


class StandingModularActor:
    """Reusable 4-layer watercolor standing rig loaded strictly from `manifest.json`."""

    def __init__(self, char_dir: Path | str, canvas_size: int = 768):
        self.char_dir = Path(char_dir)
        self.assets = self.char_dir / "assets"
        self.manifest = json.loads((self.char_dir / "manifest.json").read_text(encoding="utf-8"))
        cfg = self.manifest["standing"]
        self.cfg = cfg

        self.S = canvas_size
        ref_s = float(self.manifest["reference_canvas"])
        sc = canvas_size / ref_s
        self.sc = sc

        # 1. Stage armless torso on SxS canvas using manifest parameters
        raw_body = Image.open(self.assets / cfg["body_asset"]).convert("RGBA")
        bh = int(round(cfg["body_height_px"] * sc))
        bw = int(round(raw_body.width * bh / raw_body.height))
        b_im = raw_body.resize((bw, bh), Image.Resampling.LANCZOS)

        ba = np.array(b_im)
        fy, fx = np.where((ba[..., 3] > 128) & (np.arange(bh)[:, None] > bh * 0.85))
        torso_cx_local = float(fx.mean())
        self.cx = canvas_size * 0.50
        self.foot_y = cfg["foot_baseline_y"] * sc
        bx0 = int(round(self.cx - torso_cx_local))
        by0 = int(round(self.foot_y - bh))

        body_canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        body_canvas.alpha_composite(b_im, (bx0, by0))
        self.body_arr = np.array(body_canvas)
        self.neck_y = by0 + bh * cfg["neck_y_frac"]

        def reg(x0, x1, y0, y1):
            sub = self.body_arr[int(y0):int(y1), int(x0):int(x1), 3] > 128
            ys, xs = np.where(sub)
            return (float(int(x0) + xs.mean()), float(int(y0) + ys.mean()))

        sh_row_y = int(round(by0 + bh * cfg["shoulder_y_frac"]))
        sh_xs = np.where(self.body_arr[sh_row_y, :, 3] > 128)[0]
        self.shL_rest = (float(sh_xs.min() + cfg["shoulder_inset_x"] * sc), float(sh_row_y + cfg["shoulder_offset_y"] * sc))
        self.shR_rest = (float(sh_xs.max() - cfg["shoulder_inset_x"] * sc), float(sh_row_y + cfg["shoulder_offset_y"] * sc))
        self.footL = reg(self.cx - 170 * sc, self.cx - 10 * sc, self.foot_y - 60 * sc, self.foot_y + 2)
        self.footR = reg(self.cx + 10 * sc, self.cx + 170 * sc, self.foot_y - 60 * sc, self.foot_y + 2)
        ty, tx = np.where(
            (self.body_arr[..., 3] > 128)
            & (np.arange(canvas_size)[:, None] > by0 + bh * 0.68)
            & (np.arange(canvas_size)[None, :] < self.cx - 135 * sc)
        )
        self.tail_tip = (float(tx.min() + 14 * sc), float(ty[tx <= tx.min() + 24 * sc].mean()))
        self.tail_mid = (0.5 * (self.tail_tip[0] + (self.cx - 130 * sc)), 0.5 * (self.tail_tip[1] + (by0 + bh * 0.78)))

        self.body_pins = np.array([
            (self.cx, self.neck_y),
            self.shL_rest, self.shR_rest,
            (self.cx, by0 + bh * 0.42),
            (self.cx, by0 + bh * 0.68),
            self.footL, self.footR,
            self.tail_mid, self.tail_tip,
        ], dtype=np.float64)
        self.V0_b, self.T_b, self.P_b = build_silhouette_mesh(
            self.body_arr, self.body_pins.tolist(),
            grid_step=int(cfg["body_grid_step"]), dilate_px=int(cfg["body_dilate_px"]),
        )
        self.arap_b = ARAPDeformer(self.V0_b, self.T_b, self.P_b, cfg["body_pin_weights"])
        self.premul_b = prepare_premul(self.body_arr)

        # 2. Load 4 modular arm sprites (palm_L/R, back_L/R) with manifest 4-pin centerlines
        arm_h = int(round(cfg["arm_height_px"] * sc))
        P_SZ = int(round(cfg["arm_pad_canvas_px"] * sc))
        pc = P_SZ // 2
        cl = cfg["arm_centerline_right_uv"]
        self.blend_half = float(cfg["arm_elbow_blend_half_px"]) * sc
        self.arms = {}
        for key, fn in cfg["arm_assets"].items():
            is_right = key.endswith("_R")
            im = Image.open(self.assets / fn).convert("RGBA")
            aw = int(round(im.width * arm_h / im.height))
            ar = feather_shoulder_cap(np.array(im.resize((aw, arm_h), Image.Resampling.LANCZOS)), is_right=is_right)
            fx_uv = (lambda r: r) if is_right else (lambda r: 1.0 - r)
            piv_x_local = aw * fx_uv(cl["shoulder"][0])
            piv_y_local = arm_h * cl["shoulder"][1]
            pad_arr = np.zeros((P_SZ, P_SZ, 4), dtype=np.uint8)
            ox, oy = int(round(pc - piv_x_local)), int(round(pc - piv_y_local))
            pad_arr[oy:oy + arm_h, ox:ox + aw] = ar
            apins = np.array([
                (float(pc), float(pc)),
                (float(ox + aw * fx_uv(cl["elbow"][0])), float(oy + arm_h * cl["elbow"][1])),
                (float(ox + aw * fx_uv(cl["wrist"][0])), float(oy + arm_h * cl["wrist"][1])),
                (float(ox + aw * fx_uv(cl["paw"][0])), float(oy + arm_h * cl["paw"][1])),
            ], dtype=np.float64)
            V0_a, T_a, P_a = build_silhouette_mesh(
                pad_arr, apins.tolist(),
                grid_step=int(cfg["arm_grid_step"]), dilate_px=int(cfg["arm_dilate_px"]),
            )
            arap_a = ARAPDeformer(V0_a, T_a, P_a, cfg["arm_pin_weights"])
            self.arms[key] = {
                "pc": pc, "pins": apins, "V0": V0_a, "T": T_a, "P": P_a,
                "arap": arap_a, "premul": prepare_premul(pad_arr),
                "rest_area": int((pad_arr[..., 3] > 128).sum()),
            }

        # 3. Load rigidly locked heads (`front`, `34_L`, `34_R`) + pre-aligned eyes/nose/mouths (0.00px slip!)
        self.heads = {}
        for vkey, vcfg in cfg["head_views"].items():
            hsz = int(round(canvas_size * vcfg["scale"]))
            fp = vcfg["face_prefix"]
            self.heads[vkey] = {
                "sz": hsz,
                "piv": (hsz * vcfg["pivot_uv"][0], hsz * vcfg["pivot_uv"][1]),
                "dx": vcfg["dx"] * sc,
                "dy": vcfg["dy"] * sc,
                "base": Image.open(self.assets / vcfg["asset"]).convert("RGBA").resize((hsz, hsz), Image.Resampling.LANCZOS),
                "nose": Image.open(self.assets / f"{fp}_nose.png").convert("RGBA").resize((hsz, hsz), Image.Resampling.LANCZOS),
                "eyes": {
                    k: Image.open(self.assets / f"{fp}_eye_{k}.png").convert("RGBA").resize((hsz, hsz), Image.Resampling.LANCZOS)
                    for k in self.manifest["eyes"]
                },
                "mouths": {
                    k: Image.open(self.assets / f"{fp}_mouth_{k}.png").convert("RGBA").resize((hsz, hsz), Image.Resampling.LANCZOS)
                    for k in self.manifest["visemes"]
                },
            }

    def render_arm(self, key: str, shoulder_deg: float, elbow_deg: float, return_meta: bool = False):
        """Deform intact watercolor arm with piecewise-rigid shoulder/elbow init (zero paw shrink!)."""
        a = self.arms[key]
        pc = a["pc"]
        p0, p1, p2, p3 = a["pins"]
        sh_rad = math.radians(shoulder_deg)
        el_rad = math.radians(shoulder_deg + elbow_deg)
        cs, ss = math.cos(sh_rad), math.sin(sh_rad)
        ce, se = math.cos(el_rad), math.sin(el_rad)
        rot = lambda v, c, s: np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])
        tgt = a["pins"].copy()
        tgt[1] = p0 + rot(p1 - p0, cs, ss)
        tgt[2] = tgt[1] + rot(p2 - p1, ce, se)
        tgt[3] = tgt[1] + rot(p3 - p1, ce, se)

        V0 = a["V0"]
        dv_sh = V0 - p0
        V_sh = p0 + np.column_stack([dv_sh[:, 0] * cs - dv_sh[:, 1] * ss, dv_sh[:, 0] * ss + dv_sh[:, 1] * cs])
        dv_el = V0 - p1
        V_el = tgt[1] + np.column_stack([dv_el[:, 0] * ce - dv_el[:, 1] * se, dv_el[:, 0] * se + dv_el[:, 1] * ce])
        bh = self.blend_half
        w_el = np.clip((V0[:, 1] - (p1[1] - bh)) / (2.0 * bh), 0.0, 1.0)
        w_el = (w_el * w_el * (3.0 - 2.0 * w_el))[:, None]
        init_v = V_sh * (1.0 - w_el) + V_el * w_el

        V1 = a["arap"].solve(tgt, n_iter=6, init_verts=init_v)
        arr = rasterize_mesh(a["premul"], V0, V1, a["T"])
        im = Image.fromarray(arr, "RGBA")
        if not return_meta:
            return im, pc
        tris = a["T"]
        def areas(V):
            q0, q1, q2 = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
            return (q1[:, 0] - q0[:, 0]) * (q2[:, 1] - q0[:, 1]) - (q1[:, 1] - q0[:, 1]) * (q2[:, 0] - q0[:, 0])
        flipped = int(np.sum((areas(V0) * areas(V1)) < 0))
        area_ratio = float((arr[..., 3] > 128).sum()) / max(1, a["rest_area"])
        q0, q1, q3 = V1[a["P"][0]], V1[a["P"][1]], V1[a["P"][3]]
        u = q3 - q0
        t_proj = float(np.dot(q1 - q0, u) / max(1e-6, np.dot(u, u)))
        below_px = float(q1[1] - (q0[1] + t_proj * u[1]))
        return im, pc, {"flipped": flipped, "area_ratio": area_ratio, "elb_below_px": below_px}

    def render(
        self,
        t: float,
        armL_deg: float = 24.0,
        elbL_deg: float = 3.0,
        armR_deg: float = -24.0,
        elbR_deg: float = -4.0,
        armL_palm_blend: float = 0.0,
        armR_palm_blend: float = 0.0,
        eye_key: str = "open",
        mouth_key: str = "X",
        head_view: str = "front",
        head_tilt: float = 0.0,
        return_body_verts: bool = False,
    ):
        omega = 2.0 * math.pi / 3.0
        br = math.sin(omega * t)
        sway = math.sin(0.5 * omega * t)
        sc = self.sc

        # Body ARAP depends ONLY on breathing, sway, and tail -> mathematically 0.0000 px belly pull!
        tgt = self.body_pins.copy()
        tgt[0] += [sway * 6.5 * sc, -br * 5.0 * sc]
        tgt[1] += [sway * 5.5 * sc, -br * 4.5 * sc]
        tgt[2] += [sway * 5.5 * sc, -br * 4.5 * sc]
        tgt[3] += [sway * 4.5 * sc, -br * 4.0 * sc]
        tgt[4] += [sway * 2.5 * sc, -br * 2.0 * sc]
        tw = math.sin(omega * (t - 0.24))
        tgt[7] += [-tw * 4.0 * sc, -tw * 10.0 * sc - 5.0 * sc]
        tgt[8] += [-tw * 8.0 * sc, -tw * 24.0 * sc - 8.0 * sc]

        V1_b = self.arap_b.solve(tgt, n_iter=4)
        canvas = Image.fromarray(rasterize_mesh(self.premul_b, self.V0_b, V1_b, self.T_b), "RGBA")

        def composite_arm(side: str, sh_d: float, el_d: float, blend: float, socket: np.ndarray):
            if blend <= 0.0:
                im, pc = self.render_arm(f"back_{side}", sh_d, el_d)
            elif blend >= 1.0:
                im, pc = self.render_arm(f"palm_{side}", sh_d, el_d)
            else:
                im_b, pc = self.render_arm(f"back_{side}", sh_d, el_d)
                im_p, _ = self.render_arm(f"palm_{side}", sh_d, el_d)
                im = Image.blend(im_b, im_p, blend)
            canvas.alpha_composite(im, (int(round(socket[0] - pc)), int(round(socket[1] - pc))))

        composite_arm("L", armL_deg, elbL_deg, armL_palm_blend, V1_b[self.P_b[1]])
        composite_arm("R", armR_deg, elbR_deg, armR_palm_blend, V1_b[self.P_b[2]])

        # Eyes, nose, and mouth baked rigidly at (0, 0) onto active head (`front` / `34_L` / `34_R`) BEFORE rotating!
        neck_def = V1_b[self.P_b[0]]
        hv = self.heads[head_view]
        head = hv["base"].copy()
        head.alpha_composite(hv["nose"])
        head.alpha_composite(hv["eyes"][eye_key])
        head.alpha_composite(hv["mouths"][mouth_key])
        if abs(head_tilt) > 0.05:
            head = head.rotate(-head_tilt, resample=Image.Resampling.BICUBIC, center=hv["piv"], expand=False)
        canvas.alpha_composite(
            head,
            (int(round(neck_def[0] + hv["dx"] - hv["piv"][0])), int(round(neck_def[1] + hv["dy"] - hv["piv"][1]))),
        )
        if return_body_verts:
            return canvas, V1_b
        return canvas
