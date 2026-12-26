#!/usr/bin/env python3
"""Manifest-driven Whole-Pose ARAP Actor (composites face BEFORE rasterize -> 0.0000px facial slip!)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from PIL import Image
from .arap_mesh import ARAPDeformer, build_silhouette_mesh, prepare_premul, rasterize_mesh


class WholePoseARAPActor:
    """Reusable whole-pose watercolor ARAP actor (prone, sleeping, or any future blank/full pose).

    CRITICAL INVARIANT (fixes Shot 2 facial slip permanently):
      When `has_face_layers=True`, eyes + nose + mouth are composited onto the REST texture
      (inside the small face crop) BEFORE `rasterize_mesh()`, so face features share the EXACT
      same ARAP UV triangles as the cheek/forehead fur -> mathematically 0.0000 px slip!
    """

    def __init__(self, char_dir: Path | str, pose_name: str, canvas_size: int = 768):
        self.char_dir = Path(char_dir)
        self.assets = self.char_dir / "assets"
        self.manifest = json.loads((self.char_dir / "manifest.json").read_text(encoding="utf-8"))
        cfg = self.manifest["whole_poses"][pose_name]
        self.pose_name = pose_name
        self.cfg = cfg

        self.S = canvas_size
        ref_s = float(self.manifest["reference_canvas"])
        sc = canvas_size / ref_s
        self.sc = sc

        base_im = Image.open(self.assets / cfg["base_asset"]).convert("RGBA").resize(
            (canvas_size, canvas_size), Image.Resampling.LANCZOS
        )
        self.base_im = base_im
        self.base_arr = np.array(base_im)
        self.base_premul = prepare_premul(self.base_arr)

        self.pins_rest = np.asarray(cfg["pins_1024"], dtype=np.float64) * sc
        self.pin_names = list(cfg["pin_names"])
        self.pin_index = {n: i for i, n in enumerate(self.pin_names)}
        self.planted_indices = list(cfg.get("planted_indices", []))

        self.V0, self.T, self.P = build_silhouette_mesh(
            self.base_arr, self.pins_rest.tolist(),
            grid_step=int(cfg["grid_step"]), dilate_px=int(cfg["dilate_px"]),
        )
        self.arap = ARAPDeformer(self.V0, self.T, self.P, cfg["pin_weights"])

        # Preload pre-aligned face layers & cache premultiplied (eye, mouth) textures on demand!
        self.has_face = bool(cfg.get("has_face_layers", False))
        self._face_premul_cache: dict[tuple[str, str], np.ndarray] = {}
        if self.has_face:
            fp = cfg["face_prefix"]
            self.f_nose = Image.open(self.assets / f"{fp}_nose.png").convert("RGBA").resize(
                (canvas_size, canvas_size), Image.Resampling.LANCZOS
            )
            self.f_eyes = {
                k: Image.open(self.assets / f"{fp}_eye_{k}.png").convert("RGBA").resize(
                    (canvas_size, canvas_size), Image.Resampling.LANCZOS
                )
                for k in self.manifest["eyes"]
            }
            self.f_mouths = {
                k: Image.open(self.assets / f"{fp}_mouth_{k}.png").convert("RGBA").resize(
                    (canvas_size, canvas_size), Image.Resampling.LANCZOS
                )
                for k in self.manifest["visemes"]
            }
            x0, y0, x1, y1 = [int(round(v * sc)) for v in cfg["face_crop_bbox_1024"]]
            self.face_box = (x0, y0, x1, y1)

    def _get_premul(self, eye_key: str, mouth_key: str) -> np.ndarray:
        if not self.has_face:
            return self.base_premul
        ck = (eye_key, mouth_key)
        cached = self._face_premul_cache.get(ck)
        if cached is not None:
            return cached
        # Composite nose + eye + mouth ONLY inside face_box onto base texture ONCE per (eye, mouth) combo!
        x0, y0, x1, y1 = self.face_box
        patch = self.base_im.crop(self.face_box).copy()
        patch.alpha_composite(self.f_nose.crop(self.face_box))
        patch.alpha_composite(self.f_eyes[eye_key].crop(self.face_box))
        patch.alpha_composite(self.f_mouths[mouth_key].crop(self.face_box))
        premul = self.base_premul.copy()
        premul[y0:y1, x0:x1] = prepare_premul(np.array(patch))
        self._face_premul_cache[ck] = premul
        return premul

    def render(
        self,
        pin_offsets_1024: dict[str, tuple[float, float]] | None = None,
        eye_key: str = "open",
        mouth_key: str = "X",
        warm_start: bool = True,
        return_meta: bool = False,
    ):
        """Deform pose + baked face together via ARAP -> RGBA image (0.0000 px face slip!)."""
        tgt = self.pins_rest.copy()
        if pin_offsets_1024:
            for name, (dx, dy) in pin_offsets_1024.items():
                idx = self.pin_index[name]
                tgt[idx, 0] += dx * self.sc
                tgt[idx, 1] += dy * self.sc

        V1 = self.arap.solve(tgt, n_iter=4, warm_start=warm_start)
        src_premul = self._get_premul(eye_key, mouth_key)
        arr = rasterize_mesh(src_premul, self.V0, V1, self.T)
        im = Image.fromarray(arr, "RGBA")
        if not return_meta:
            return im

        tris = self.T
        def areas(V):
            q0, q1, q2 = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
            return (q1[:, 0] - q0[:, 0]) * (q2[:, 1] - q0[:, 1]) - (q1[:, 1] - q0[:, 1]) * (q2[:, 0] - q0[:, 0])
        flipped = int(np.sum((areas(self.V0) * areas(V1)) < 0))
        drifts = [float(np.linalg.norm(V1[self.P[i]] - tgt[i])) for i in self.planted_indices]
        max_drift = max(drifts) if drifts else 0.0
        return im, {"flipped": flipped, "max_planted_drift": max_drift, "V1": V1}
