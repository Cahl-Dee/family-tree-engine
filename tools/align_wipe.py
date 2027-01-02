#!/usr/bin/env python3
"""Align a modern "Now" photograph onto a historical "Then" canvas for split-wipe comparisons.

Solves a uniform similarity transform (scale, rotation, translation — preserving natural
1:1 aspect ratio without vertical elevation-parallax stretching) either from 2+ landmark
correspondences (`--pairs`) or explicit transform parameters (`--scale`, `--angle`,
`--src-pt`, `--dst-pt`).

Automatically checks that all 4 corners of the output canvas stay inside the source photo
(zero black borders), strips EXIF/XMP metadata via `media_safety.strip_image_metadata`,
and optionally writes a matching 480px thumbnail (`--thumb`) and 3-split seam preview
(`--preview`) for visual QA.

Requires Pillow (`PIL`) only; zero other third-party dependencies.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from typing import Any

ENGINE_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

import media_safety  # noqa: E402


def fit_similarity(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """Fit optimal 2D similarity transform mapping mod (u, v) -> hist (x, y).

    Minimizes sum || (s * R(theta) * p_m + t) - p_h ||^2 in closed form (Procrustes).
    Returns dict with scale, angle_deg, src_pt (centroid), dst_pt (centroid), and rms_px.
    """
    if len(pairs) < 2:
        raise ValueError("fit_similarity requires at least 2 landmark pairs")
    n = len(pairs)
    mx = sum(float(p["mod"][0]) for p in pairs) / n
    my = sum(float(p["mod"][1]) for p in pairs) / n
    hx = sum(float(p["hist"][0]) for p in pairs) / n
    hy = sum(float(p["hist"][1]) for p in pairs) / n

    num_a = 0.0
    num_b = 0.0
    denom = 0.0
    for p in pairs:
        ux = float(p["mod"][0]) - mx
        uy = float(p["mod"][1]) - my
        vx = float(p["hist"][0]) - hx
        vy = float(p["hist"][1]) - hy
        num_a += ux * vx + uy * vy
        num_b += ux * vy - uy * vx
        denom += ux * ux + uy * uy

    if denom < 1e-9:
        raise ValueError("Degenerate landmark pairs (source points are identical)")

    a = num_a / denom
    b = num_b / denom
    scale = math.hypot(a, b)
    angle_deg = math.degrees(math.atan2(b, a))

    # Compute RMS residual in historical canvas pixels
    sq_err = 0.0
    for p in pairs:
        ux = float(p["mod"][0]) - mx
        uy = float(p["mod"][1]) - my
        px = hx + a * ux - b * uy
        py = hy + b * ux + a * uy
        sq_err += (px - float(p["hist"][0])) ** 2 + (py - float(p["hist"][1])) ** 2
    rms_px = math.sqrt(sq_err / n)

    return {
        "scale": scale,
        "angle_deg": angle_deg,
        "src_pt": (mx, my),
        "dst_pt": (hx, hy),
        "rms_px": rms_px,
    }


def _inv_affine_coeffs(
    src_pt: tuple[float, float],
    dst_pt: tuple[float, float],
    scale: float,
    angle_deg: float,
) -> tuple[float, float, float, float, float, float]:
    """Return Pillow AFFINE 6-tuple mapping output (x, y) -> input (u, v)."""
    if scale <= 0:
        raise ValueError(f"scale must be positive, got {scale}")
    inv_s = 1.0 / scale
    rad = math.radians(-angle_deg)
    cos_t = math.cos(rad) * inv_s
    sin_t = math.sin(rad) * inv_s
    sx, sy = src_pt
    dx, dy = dst_pt
    a = cos_t
    b = -sin_t
    c = sx - a * dx - b * dy
    d = sin_t
    e = cos_t
    f = sy - d * dx - e * dy
    return (a, b, c, d, e, f)


def check_coverage(
    src_size: tuple[int, int],
    dst_size: tuple[int, int],
    coeffs: tuple[float, float, float, float, float, float],
) -> dict[str, Any]:
    """Verify whether all 4 output canvas corners sample inside the source image."""
    sw, sh = src_size
    dw, dh = dst_size
    a, b, c, d, e, f = coeffs
    corners = [(0, 0), (dw - 1, 0), (dw - 1, dh - 1), (0, dh - 1)]
    out_of_bounds = []
    for cx, cy in corners:
        u = a * cx + b * cy + c
        v = d * cx + e * cy + f
        if u < 0 or u > sw - 1 or v < 0 or v > sh - 1:
            out_of_bounds.append({"dst": [cx, cy], "src": [round(u, 1), round(v, 1)]})
    return {"clean_edges": len(out_of_bounds) == 0, "out_of_bounds": out_of_bounds}


def align_image(
    hist_path: pathlib.Path,
    mod_path: pathlib.Path,
    out_path: pathlib.Path,
    *,
    src_pt: tuple[float, float],
    dst_pt: tuple[float, float],
    scale: float,
    angle_deg: float = 0.0,
    thumb_path: pathlib.Path | None = None,
    preview_path: pathlib.Path | None = None,
    quality: int = 90,
) -> dict[str, Any]:
    """Warp `mod_path` onto `hist_path`'s exact dimensions, strip metadata, and save."""
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise SystemExit("Pillow is required for align_wipe.py (pip install Pillow).") from exc

    hist_im = Image.open(hist_path).convert("RGB")
    mod_im = Image.open(mod_path).convert("RGB")
    dst_size = hist_im.size
    coeffs = _inv_affine_coeffs(src_pt, dst_pt, scale, angle_deg)
    cov = check_coverage(mod_im.size, dst_size, coeffs)

    warped = mod_im.transform(
        dst_size,
        Image.Transform.AFFINE,
        coeffs,
        resample=Image.Resampling.BICUBIC,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    warped.save(out_path, "JPEG", quality=quality, optimize=True)
    raw = out_path.read_bytes()
    out_path.write_bytes(media_safety.strip_image_metadata(raw))

    thumb_size = None
    if thumb_path is not None:
        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        t = warped.copy()
        t.thumbnail((480, 480), Image.Resampling.LANCZOS)
        t.save(thumb_path, "JPEG", quality=82, optimize=True)
        raw_t = thumb_path.read_bytes()
        thumb_path.write_bytes(media_safety.strip_image_metadata(raw_t))
        thumb_size = list(t.size)

    if preview_path is not None:
        preview_path.parent.mkdir(parents=True, exist_ok=True)
        w, h = dst_size
        splits = (0.35, 0.55, 0.75)
        canvas = Image.new("RGB", (w, h * len(splits) + 8 * (len(splits) - 1)), (30, 30, 30))
        for i, sp in enumerate(splits):
            sx = int(w * sp)
            comp = hist_im.copy()
            comp.paste(warped.crop((sx, 0, w, h)), (sx, 0))
            draw = ImageDraw.Draw(comp)
            draw.line([(sx, 0), (sx, h)], fill=(255, 220, 40), width=3)
            canvas.paste(comp, (0, i * (h + 8)))
        canvas.save(preview_path, "JPEG", quality=88)

    return {
        "out": out_path.as_posix(),
        "size": list(dst_size),
        "scale": round(scale, 4),
        "angle_deg": round(angle_deg, 3),
        "clean_edges": cov["clean_edges"],
        "out_of_bounds": cov["out_of_bounds"],
        "thumb": thumb_path.as_posix() if thumb_path else None,
        "thumb_size": thumb_size,
        "preview": preview_path.as_posix() if preview_path else None,
    }


def _parse_pt(raw: str) -> tuple[float, float]:
    parts = [float(x.strip()) for x in raw.split(",")]
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(f"Expected X,Y coordinate, got {raw!r}")
    return (parts[0], parts[1])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hist", required=True, help="Historical ('Then') image path (target canvas)")
    ap.add_argument("--mod", required=True, help="Modern ('Now') image path (source to align)")
    ap.add_argument("--out", required=True, help="Output aligned JPEG path")
    ap.add_argument("--thumb", help="Optional output thumbnail JPEG path (max 480px)")
    ap.add_argument("--preview", help="Optional 3-split seam QA preview JPEG path")
    ap.add_argument("--pairs", help="JSON file with list of {hist:[x,y], mod:[x,y]} landmark pairs")
    ap.add_argument("--scale", type=float, help="Explicit uniform scale factor")
    ap.add_argument("--angle", type=float, default=0.0, help="Explicit rotation angle in degrees")
    ap.add_argument("--src-pt", type=_parse_pt, help="Explicit source anchor X,Y")
    ap.add_argument("--dst-pt", type=_parse_pt, help="Explicit target anchor X,Y")
    ap.add_argument("--shift-x", type=float, default=0.0, help="Additional horizontal pixel shift on output")
    ap.add_argument("--shift-y", type=float, default=0.0, help="Additional vertical pixel shift on output")
    args = ap.parse_args()

    if args.pairs:
        raw_pairs = json.loads(pathlib.Path(args.pairs).read_text(encoding="utf-8"))
        pairs = raw_pairs["pairs"] if isinstance(raw_pairs, dict) else raw_pairs
        fit = fit_similarity(pairs)
        scale = args.scale if args.scale is not None else fit["scale"]
        angle = args.angle if args.angle != 0.0 else fit["angle_deg"]
        src_pt = fit["src_pt"]
        dst_pt = (fit["dst_pt"][0] + args.shift_x, fit["dst_pt"][1] + args.shift_y)
    else:
        if args.scale is None or args.src_pt is None or args.dst_pt is None:
            ap.error("Provide either --pairs JSON or --scale, --src-pt, and --dst-pt")
        scale = args.scale
        angle = args.angle
        src_pt = args.src_pt
        dst_pt = (args.dst_pt[0] + args.shift_x, args.dst_pt[1] + args.shift_y)

    meta = align_image(
        pathlib.Path(args.hist),
        pathlib.Path(args.mod),
        pathlib.Path(args.out),
        src_pt=src_pt,
        dst_pt=dst_pt,
        scale=scale,
        angle_deg=angle,
        thumb_path=pathlib.Path(args.thumb) if args.thumb else None,
        preview_path=pathlib.Path(args.preview) if args.preview else None,
    )
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
