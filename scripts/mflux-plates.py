#!/usr/bin/env python3
"""Local Apple Silicon (MLX) Storybook Plate Generator via `mflux` (FLUX.2 Klein 4B Q4).

Replaces all external image APIs for Route 2 (Illustrated Storybook Cinema) with 100% local,
zero-cost, character-consistent watercolor plate generation on Apple Silicon Macs (16GB+ RAM).

Verified on Apple M5 16GB with `mflux v0.25.0` + `mflux-community/flux2-klein-4b-mflux-q4` (~4.62 GB):
  - Peak MLX memory: ~4.55 GB (0 swaps)
  - 1344x752 (16:9, multiples of 16), 4 steps, -q 4: ~48–61 sec per plate
  - Supports both:
      * `mode: "t2i"`  -> `mflux-generate-flux2` (pure text-to-image for first character anchor)
      * `mode: "edit"` -> `mflux-generate-flux2-edit --image-paths ...` (multi-ref consistent plates)

Usage:
  # Validate config, refs, and print exact commands without running Metal inference:
  .venv/bin/python scripts/mflux-plates.py projects/star-postman-5min/plates_mflux.json --dry-run

  # Generate all missing plates locally + build a contact sheet:
  .venv/bin/python scripts/mflux-plates.py projects/star-postman-5min/plates_mflux.json --skip-existing --sheet plates_contact.png

  # Regenerate a single plate with a different seed:
  .venv/bin/python scripts/mflux-plates.py projects/star-postman-5min/plates_mflux.json --only plate_02 --seed 77
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def _find_mflux_bin(name: str) -> str:
    """Locate an mflux CLI binary in PATH or `~/.local/bin` (uv tool default)."""
    found = shutil.which(name)
    if found:
        return found
    uv_bin = Path.home() / ".local" / "bin" / name
    if uv_bin.exists():
        return str(uv_bin)
    raise FileNotFoundError(
        f"Cannot find `{name}` in PATH or ~/.local/bin. Install mflux via: uv tool install mflux"
    )


def _resolve_path(base_dir: Path, raw: str) -> Path:
    p = Path(os.path.expanduser(raw))
    return p if p.is_absolute() else (base_dir / p).resolve()


def _round16(v: int) -> int:
    return max(64, (int(v) // 16) * 16)


def build_plate_command(
    spec: dict[str, Any],
    plate: dict[str, Any],
    spec_dir: Path,
    out_dir: Path,
    seed_override: int | None = None,
) -> tuple[list[str], Path, list[Path]]:
    """Build verified mflux CLI command for a single plate entry."""
    model = str(plate.get("model", spec.get("model", "flux2-klein-4b")))
    quantize = int(plate.get("quantize", spec.get("quantize", 4)))
    steps = int(plate.get("steps", spec.get("steps", 4)))
    width = _round16(int(plate.get("width", spec.get("width", 1344))))
    height = _round16(int(plate.get("height", spec.get("height", 752))))
    seed = int(seed_override if seed_override is not None else plate.get("seed", spec.get("seed", 42)))
    low_ram = bool(plate.get("low_ram", spec.get("low_ram", False)))
    export_meta = bool(spec.get("metadata", True))

    style_prefix = str(spec.get("style_prefix", "")).strip()
    style_suffix = str(spec.get("style_suffix", "")).strip()
    body = str(plate["prompt"]).strip()
    prompt = " ".join(part for part in (style_prefix, body, style_suffix) if part)

    raw_refs = plate.get("refs", spec.get("refs", []))
    ref_paths = [_resolve_path(spec_dir, r) for r in raw_refs]
    mode = str(plate.get("mode", "edit" if ref_paths else "t2i")).lower()

    out_name = str(plate.get("output", f"{plate['id']}.png"))
    out_path = out_dir / out_name if not Path(out_name).is_absolute() else Path(out_name)

    if mode == "edit":
        if not ref_paths:
            raise ValueError(f"Plate {plate['id']!r} has mode='edit' but no `refs` specified.")
        exe = _find_mflux_bin("mflux-generate-flux2-edit")
        cmd = [exe, "--model", model, "--quantize", str(quantize), "--steps", str(steps)]
        cmd += ["--width", str(width), "--height", str(height), "--seed", str(seed)]
        cmd += ["--image-paths", *[str(p) for p in ref_paths]]
        cmd += ["--prompt", prompt, "--output", str(out_path)]
    elif mode == "t2i":
        exe = _find_mflux_bin("mflux-generate-flux2")
        cmd = [exe, "--model", model, "--quantize", str(quantize), "--steps", str(steps)]
        cmd += ["--width", str(width), "--height", str(height), "--seed", str(seed)]
        cmd += ["--prompt", prompt, "--output", str(out_path)]
    else:
        raise ValueError(f"Unsupported plate mode {mode!r} (expected 'edit' or 't2i').")

    if low_ram:
        cmd.append("--low-ram")
    if export_meta:
        cmd.append("--metadata")

    return cmd, out_path, ref_paths


def build_contact_sheet(image_paths: list[tuple[str, Path]], out_sheet: Path) -> None:
    """Assemble generated plates into a clean labeled contact sheet for rapid visual QC."""
    from PIL import Image, ImageDraw

    existing = [(pid, p) for pid, p in image_paths if p.exists()]
    if not existing:
        return
    cols = 2 if len(existing) <= 4 else 4
    tw, th = (640, 360) if cols == 4 else (960, 540)
    rows = math.ceil(len(existing) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * th), (16, 20, 38))
    for i, (pid, p) in enumerate(existing):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, min(tw, 320), 30], fill=(14, 18, 36))
        d.text((10, 7), f"{pid} ({p.name})", fill=(255, 244, 214))
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    out_sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_sheet)
    print(f"CONTACT SHEET SAVED: {out_sheet} ({len(existing)} plates)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Batch local storybook plate generator via mflux (FLUX.2 Klein 4B Q4)")
    ap.add_argument("spec", type=Path, help="Path to plates_mflux.json")
    ap.add_argument("--out-dir", type=Path, default=None, help="Override output directory")
    ap.add_argument("--only", type=str, default=None, help="Comma-separated plate IDs to render")
    ap.add_argument("--seed", type=int, default=None, help="Override seed for selected plate(s)")
    ap.add_argument("--skip-existing", action="store_true", help="Skip plates whose output file already exists")
    ap.add_argument("--dry-run", action="store_true", help="Validate refs & print commands without running mflux")
    ap.add_argument("--sheet", type=Path, default=None, help="Optional contact sheet PNG path after generation")
    args = ap.parse_args()

    spec_path = args.spec.resolve()
    spec_dir = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir = args.out_dir.resolve() if args.out_dir else _resolve_path(spec_dir, spec.get("out_dir", "plates_local"))

    only_set = set(s.strip() for s in args.only.split(",") if s.strip()) if args.only else None
    plates = [p for p in spec["plates"] if only_set is None or p["id"] in only_set]
    if not plates:
        raise SystemExit(f"No matching plates found (filter={args.only!r}).")

    # Preflight: validate every referenced image exists before burning GPU minutes
    jobs = []
    missing_refs: list[str] = []
    for p in plates:
        cmd, out_path, refs = build_plate_command(spec, p, spec_dir, out_dir, seed_override=args.seed)
        for r in refs:
            if not r.exists():
                missing_refs.append(f"{p['id']}: {r}")
        jobs.append((p["id"], cmd, out_path))

    if missing_refs:
        print("ERROR: Missing reference image(s):", file=sys.stderr)
        for m in missing_refs:
            print(f"  - {m}", file=sys.stderr)
        raise SystemExit(2)

    if not args.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)

    t_all = time.time()
    rendered = 0
    for idx, (pid, cmd, out_path) in enumerate(jobs, 1):
        if args.skip_existing and out_path.exists():
            print(f"[{idx}/{len(jobs)}] SKIP {pid} (exists: {out_path})")
            continue
        if args.dry_run:
            print(f"[{idx}/{len(jobs)}] DRY-RUN {pid} -> {out_path}")
            print("  CMD:", " ".join(f'"{c}"' if " " in c else c for c in cmd))
            continue

        print(f"[{idx}/{len(jobs)}] GENERATING {pid} -> {out_path} ...", flush=True)
        t0 = time.time()
        subprocess.run(cmd, check=True)
        dt = time.time() - t0
        rendered += 1
        print(f"[{idx}/{len(jobs)}] DONE {pid} in {dt:.1f}s ({out_path.stat().st_size:,} bytes)", flush=True)

    if not args.dry_run:
        print(f"ALL DONE: {rendered} rendered / {len(jobs)} total in {time.time() - t_all:.1f}s")
        if args.sheet:
            build_contact_sheet([(pid, op) for pid, _, op in jobs], args.sheet.resolve())


if __name__ == "__main__":
    main()
