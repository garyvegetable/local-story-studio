#!/usr/bin/env python3
"""Lightweight 2D ARAP (As-Rigid-As-Possible) mesh deformer & premultiplied-alpha rasterizer."""
from __future__ import annotations
import numpy as np
from scipy import ndimage, sparse
from scipy.sparse.linalg import splu
from scipy.spatial import Delaunay


def build_silhouette_mesh(
    rgba: np.ndarray,
    pins: list[tuple[float, float]],
    grid_step: int = 24,
    dilate_px: int = 4,
    alpha_thresh: int = 24,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (verts [N,2] float64, tris [T,3] int32, pin_indices [P] int32)."""
    H, W = rgba.shape[:2]
    mask = rgba[..., 3] > alpha_thresh
    dmask = ndimage.binary_dilation(mask, iterations=dilate_px)

    ys = np.arange(grid_step // 2, H, grid_step)
    xs = np.arange(grid_step // 2, W, grid_step)
    gx, gy = np.meshgrid(xs, ys)
    in_grid = dmask[gy, gx]
    pts_grid = np.stack([gx[in_grid], gy[in_grid]], axis=1).astype(np.float64)

    eroded = ndimage.binary_erosion(dmask, iterations=1)
    border = dmask & ~eroded
    by, bx = np.where(border)
    if len(bx):
        bpts = np.stack([bx, by], axis=1).astype(np.float64)
        bstep = max(8, int(round(grid_step * 0.75)))
        keys = (bpts[:, 0] // bstep).astype(np.int64) * 100000 + (bpts[:, 1] // bstep).astype(np.int64)
        _, uniq_idx = np.unique(keys, return_index=True)
        pts_border = bpts[uniq_idx]
    else:
        pts_border = np.zeros((0, 2), dtype=np.float64)

    pts_pins = np.asarray(pins, dtype=np.float64).reshape(-1, 2)
    other = np.vstack([pts_grid, pts_border]) if len(pts_border) else pts_grid
    if len(pts_pins) and len(other):
        d2 = ((other[:, None, :] - pts_pins[None, :, :]) ** 2).sum(axis=2).min(axis=1)
        other = other[d2 > 36.0]
    all_pts = np.vstack([pts_pins, other]) if len(pts_pins) else other

    simplices = Delaunay(all_pts).simplices
    v0 = all_pts[simplices[:, 0]]
    v1 = all_pts[simplices[:, 1]]
    v2 = all_pts[simplices[:, 2]]
    checks = [(v0 + v1 + v2) / 3.0, 0.5 * (v0 + v1), 0.5 * (v1 + v2), 0.5 * (v2 + v0)]
    keep = np.ones(len(simplices), dtype=bool)
    for c in checks:
        cx = np.clip(np.round(c[:, 0]).astype(np.int32), 0, W - 1)
        cy = np.clip(np.round(c[:, 1]).astype(np.int32), 0, H - 1)
        keep &= dmask[cy, cx]
    tris = simplices[keep]

    used = np.unique(tris.ravel())
    remap = np.full(len(all_pts), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    verts = all_pts[used]
    tris = remap[tris].astype(np.int32)

    pin_ids = np.zeros(len(pts_pins), dtype=np.int32)
    for i, p in enumerate(pts_pins):
        pin_ids[i] = remap[i] if remap[i] >= 0 else int(np.argmin(((verts - p) ** 2).sum(axis=1)))
    return verts, tris, pin_ids


class ARAPDeformer:
    """Pre-factorized 2D As-Rigid-As-Possible mesh deformer (closed-form SO(2) local step)."""

    def __init__(self, verts: np.ndarray, tris: np.ndarray, pin_ids: np.ndarray, pin_weights: np.ndarray | list[float]):
        self.V0 = np.asarray(verts, dtype=np.float64)
        self.tris = np.asarray(tris, dtype=np.int32)
        self.pin_ids = np.asarray(pin_ids, dtype=np.int32)
        self.pin_weights = np.asarray(pin_weights, dtype=np.float64)
        self.N = len(self.V0)

        edge_w: dict[tuple[int, int], float] = {}
        for i0, i1, i2 in self.tris:
            p0, p1, p2 = self.V0[i0], self.V0[i1], self.V0[i2]
            for a, b, pa, pb, pc in ((i0, i1, p0, p1, p2), (i1, i2, p1, p2, p0), (i2, i0, p2, p0, p1)):
                u, v = pa - pc, pb - pc
                cross = abs(u[0] * v[1] - u[1] * v[0])
                w = max(0.05, 0.5 * float(np.dot(u, v) / max(cross, 1e-6)))
                key = (a, b) if a < b else (b, a)
                edge_w[key] = edge_w.get(key, 0.0) + w

        eu, ev, ew = [], [], []
        for (a, b), w in edge_w.items():
            eu.extend([a, b])
            ev.extend([b, a])
            ew.extend([w, w])
        self.eu = np.asarray(eu, dtype=np.int32)
        self.ev = np.asarray(ev, dtype=np.int32)
        self.ew = np.asarray(ew, dtype=np.float64)
        self.e0 = self.V0[self.eu] - self.V0[self.ev]

        rows = np.concatenate([self.eu, np.arange(self.N), self.pin_ids])
        cols = np.concatenate([self.ev, np.arange(self.N), self.pin_ids])
        deg = np.zeros(self.N, dtype=np.float64)
        np.add.at(deg, self.eu, self.ew)
        vals = np.concatenate([-self.ew, deg + 1e-6, self.pin_weights])
        A = sparse.csc_matrix((vals, (rows, cols)), shape=(self.N, self.N))
        self._solver = splu(A)
        self._last = self.V0.copy()

    def solve(
        self,
        target_pins: np.ndarray,
        n_iter: int = 4,
        warm_start: bool = False,
        init_verts: np.ndarray | None = None,
    ) -> np.ndarray:
        targets = np.asarray(target_pins, dtype=np.float64)
        if init_verts is not None:
            V = np.asarray(init_verts, dtype=np.float64).copy()
        elif warm_start:
            V = self._last.copy()
        else:
            V = self.V0.copy()
        eu, ev, ew, e0 = self.eu, self.ev, self.ew, self.e0
        pin_rhs = self.pin_weights[:, None] * targets

        for _ in range(n_iter):
            ed = V[eu] - V[ev]
            c_e = ew * (e0[:, 0] * ed[:, 0] + e0[:, 1] * ed[:, 1])
            s_e = ew * (e0[:, 0] * ed[:, 1] - e0[:, 1] * ed[:, 0])
            c_v = np.zeros(self.N, dtype=np.float64)
            s_v = np.zeros(self.N, dtype=np.float64)
            np.add.at(c_v, eu, c_e)
            np.add.at(s_v, eu, s_e)
            nm = np.hypot(c_v, s_v)
            cos_v = np.where(nm > 1e-9, c_v / np.maximum(nm, 1e-9), 1.0)
            sin_v = np.where(nm > 1e-9, s_v / np.maximum(nm, 1e-9), 0.0)

            cm = 0.5 * (cos_v[eu] + cos_v[ev])
            sm = 0.5 * (sin_v[eu] + sin_v[ev])
            rx = ew * (cm * e0[:, 0] - sm * e0[:, 1])
            ry = ew * (sm * e0[:, 0] + cm * e0[:, 1])
            rhs = np.zeros((self.N, 2), dtype=np.float64)
            np.add.at(rhs[:, 0], eu, rx)
            np.add.at(rhs[:, 1], eu, ry)
            np.add.at(rhs, self.pin_ids, pin_rhs)
            V = self._solver.solve(rhs)

        self._last = V
        return V


def prepare_premul(rgba: np.ndarray) -> np.ndarray:
    """Convert uint8 RGBA -> premultiplied float32 [H,W,4] in 0..1 for halo-free sampling."""
    f = rgba.astype(np.float32) * (1.0 / 255.0)
    out = np.empty_like(f)
    a = f[..., 3:4]
    out[..., :3] = f[..., :3] * a
    out[..., 3:4] = a
    return out


def rasterize_mesh(
    src_premul: np.ndarray,
    V0: np.ndarray,
    V1: np.ndarray,
    tris: np.ndarray,
    out_shape: tuple[int, int] | None = None,
) -> np.ndarray:
    """Fast premultiplied-alpha textured triangle rasterizer -> uint8 RGBA."""
    sH, sW = src_premul.shape[:2]
    H, W = out_shape if out_shape is not None else (sH, sW)
    out = np.zeros((H, W, 4), dtype=np.float32)

    p0, p1, p2 = V1[tris[:, 0]], V1[tris[:, 1]], V1[tris[:, 2]]
    u0, u1, u2 = V0[tris[:, 0]], V0[tris[:, 1]], V0[tris[:, 2]]
    e1x, e1y = p1[:, 0] - p0[:, 0], p1[:, 1] - p0[:, 1]
    e2x, e2y = p2[:, 0] - p0[:, 0], p2[:, 1] - p0[:, 1]
    det = e1x * e2y - e1y * e2x

    xmin = np.maximum(0, np.floor(np.minimum(p0[:, 0], np.minimum(p1[:, 0], p2[:, 0]))).astype(np.int32))
    xmax = np.minimum(W - 1, np.ceil(np.maximum(p0[:, 0], np.maximum(p1[:, 0], p2[:, 0]))).astype(np.int32))
    ymin = np.maximum(0, np.floor(np.minimum(p0[:, 1], np.minimum(p1[:, 1], p2[:, 1]))).astype(np.int32))
    ymax = np.minimum(H - 1, np.ceil(np.maximum(p0[:, 1], np.maximum(p1[:, 1], p2[:, 1]))).astype(np.int32))

    eps = -1.5e-3
    max_sx, max_sy = float(sW - 1.001), float(sH - 1.001)

    for t in range(len(tris)):
        d = det[t]
        if abs(d) < 1e-4:
            continue
        x0, x1 = int(xmin[t]), int(xmax[t])
        y0, y1 = int(ymin[t]), int(ymax[t])
        if x1 < x0 or y1 < y0:
            continue
        inv_d = 1.0 / d
        xs = np.arange(x0, x1 + 1, dtype=np.float64)[None, :]
        ys = np.arange(y0, y1 + 1, dtype=np.float64)[:, None]
        dx, dy = xs - p0[t, 0], ys - p0[t, 1]
        w1 = (dx * e2y[t] - dy * e2x[t]) * inv_d
        w2 = (e1x[t] * dy - e1y[t] * dx) * inv_d
        w0 = 1.0 - w1 - w2
        inside = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not np.any(inside):
            continue

        sx = np.clip(w0[inside] * u0[t, 0] + w1[inside] * u1[t, 0] + w2[inside] * u2[t, 0], 0.0, max_sx)
        sy = np.clip(w0[inside] * u0[t, 1] + w1[inside] * u1[t, 1] + w2[inside] * u2[t, 1], 0.0, max_sy)
        ix, iy = sx.astype(np.int32), sy.astype(np.int32)
        fx = (sx - ix).astype(np.float32)[:, None]
        fy = (sy - iy).astype(np.float32)[:, None]
        samp = (
            src_premul[iy, ix] * ((1.0 - fx) * (1.0 - fy))
            + src_premul[iy, ix + 1] * (fx * (1.0 - fy))
            + src_premul[iy + 1, ix] * ((1.0 - fx) * fy)
            + src_premul[iy + 1, ix + 1] * (fx * fy)
        )
        iy_out, ix_out = np.where(inside)
        out[y0 + iy_out, x0 + ix_out] = samp

    a = out[..., 3:4]
    rgb = np.where(a > 1e-4, out[..., :3] / np.maximum(a, 1e-4), 0.0)
    rgba_f = np.concatenate([np.clip(rgb, 0.0, 1.0), np.clip(a, 0.0, 1.0)], axis=-1)
    return np.round(rgba_f * 255.0).astype(np.uint8)
