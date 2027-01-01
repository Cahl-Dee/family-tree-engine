#!/usr/bin/env python3
"""Georeference historical map scans with leave-one-out cross-validation (LOOCV) error reporting.

Adapted from starl3xx/ethical-genealogy-agent-kit (MIT License) for family-tree-engine.
Supports both equirectangular (family-tree-engine Canvas map) and Web Mercator projections.

- `--check POINTS.json` uses Python 3.9+ stdlib only (zero dependencies): fits degree 1-3
  2D polynomials, selects the simplest degree that materially improves LOOCV error, flags
  outlier control points, and outputs a ready-to-paste `map_overlays` snippet for site_rules.json.
- `--warp SCAN.jpg POINTS.json --out OVERLAY.webp` uses Pillow (optional) to bicubic-warp the
  scan onto the target bounding box.

Points JSON format:
  {
    "id": "brooklyn_1898",
    "title": {"en": "1898 Brooklyn Harbor District", "es": "Distrito del Puerto de Brooklyn 1898"},
    "year": 1898,
    "bounds": [-74.08, 40.58, -73.88, 40.76],
    "points": [
      {"name": "Brooklyn Bridge", "lat": 40.7061, "lon": -73.9969, "x": 412, "y": 298},
      ...
    ]
  }
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import statistics
import sys
from typing import Any

EARTH_R_M = 6_371_000.0


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R_M * math.asin(min(1.0, math.sqrt(a)))


def _to_proj(lat: float, lon: float, projection: str) -> tuple[float, float]:
    if projection == "mercator":
        lat_c = max(-85.0511, min(85.0511, lat))
        y = math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat_c) / 2)))
        return lon, y
    return lon, lat


def _from_proj(u: float, v: float, projection: str) -> tuple[float, float]:
    if projection == "mercator":
        lat = math.degrees(2 * math.atan(math.exp(math.radians(v))) - math.pi / 2)
        return lat, u
    return v, u


def _poly_terms(u: float, v: float, degree: int) -> list[float]:
    terms = [1.0, u, v]
    if degree >= 2:
        terms.extend([u * u, u * v, v * v])
    if degree >= 3:
        terms.extend([u * u * u, u * u * v, u * v * v, v * v * v])
    return terms


def _min_points_for(degree: int) -> int:
    return {1: 3, 2: 6, 3: 10}[degree]


def _solve_linear(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            return None
        m[col], m[piv] = m[piv], m[col]
        div = m[col][col]
        for j in range(col, n + 1):
            m[col][j] /= div
        for r in range(n):
            if r == col:
                continue
            fac = m[r][col]
            if fac:
                for j in range(col, n + 1):
                    m[r][j] -= fac * m[col][j]
    return [m[i][n] for i in range(n)]


def _fit_poly(xs: list[float], ys: list[float], targets: list[float], degree: int) -> tuple[list[float], tuple[float, float, float, float]] | None:
    """Fit normalized 2D polynomial from (xs, ys) -> targets."""
    if len(xs) < _min_points_for(degree):
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    sx = max(max(abs(x - mx) for x in xs), 1e-9)
    sy = max(max(abs(y - my) for y in ys), 1e-9)
    rows = [_poly_terms((x - mx) / sx, (y - my) / sy, degree) for x, y in zip(xs, ys)]
    k = len(rows[0])
    ata = [[0.0] * k for _ in range(k)]
    atb = [0.0] * k
    for r, t in zip(rows, targets):
        for i in range(k):
            atb[i] += r[i] * t
            ri = r[i]
            for j in range(k):
                ata[i][j] += ri * r[j]
    coeffs = _solve_linear(ata, atb)
    if coeffs is None:
        return None
    return coeffs, (mx, my, sx, sy)


def _eval_poly(x: float, y: float, degree: int, coeffs: list[float], norm: tuple[float, float, float, float]) -> float:
    mx, my, sx, sy = norm
    terms = _poly_terms((x - mx) / sx, (y - my) / sy, degree)
    return sum(c * t for c, t in zip(coeffs, terms))


def evaluate_control_points(
    points: list[dict[str, Any]],
    *,
    projection: str = "equirectangular",
    max_degree: int = 3,
) -> dict[str, Any]:
    """Fit degrees 1..max_degree, select best via LOOCV, and return honest meter/km error metrics."""
    if len(points) < 4:
        raise ValueError("Need at least 4 control points for leave-one-out cross-validation")

    px = [float(p["x"]) for p in points]
    py = [float(p["y"]) for p in points]
    proj_uv = [_to_proj(float(p["lat"]), float(p["lon"]), projection) for p in points]
    pu = [uv[0] for uv in proj_uv]
    pv = [uv[1] for uv in proj_uv]

    best: dict[str, Any] | None = None
    for deg in range(1, min(max_degree, 3) + 1):
        if len(points) < _min_points_for(deg) + 1:
            break
        # Verify full fit succeeds (rejects collinear points)
        full_u = _fit_poly(px, py, pu, deg)
        full_v = _fit_poly(px, py, pv, deg)
        full_x = _fit_poly(pu, pv, px, deg)
        full_y = _fit_poly(pu, pv, py, deg)
        if not (full_u and full_v and full_x and full_y):
            continue

        loo_errors_m: list[float] = []
        per_point: list[dict[str, Any]] = []
        ok = True
        for i in range(len(points)):
            sub_px = px[:i] + px[i + 1 :]
            sub_py = py[:i] + py[i + 1 :]
            sub_pu = pu[:i] + pu[i + 1 :]
            sub_pv = pv[:i] + pv[i + 1 :]
            fu = _fit_poly(sub_px, sub_py, sub_pu, deg)
            fv = _fit_poly(sub_px, sub_py, sub_pv, deg)
            if not (fu and fv):
                ok = False
                break
            pred_u = _eval_poly(px[i], py[i], deg, fu[0], fu[1])
            pred_v = _eval_poly(px[i], py[i], deg, fv[0], fv[1])
            pred_lat, pred_lon = _from_proj(pred_u, pred_v, projection)
            err_m = _haversine_m(float(points[i]["lat"]), float(points[i]["lon"]), pred_lat, pred_lon)
            loo_errors_m.append(err_m)
            per_point.append({
                "name": str(points[i].get("name") or f"pt_{i + 1}"),
                "error_m": round(err_m, 1),
            })
        if not ok or not loo_errors_m:
            continue

        typical_m = statistics.median(loo_errors_m)
        largest_m = max(loo_errors_m)
        # Only promote to a higher polynomial degree when LOOCV median error improves by >10%
        if best is None or typical_m < 0.90 * best["typical_m"] - 1.0:
            outliers = [pt for pt in per_point if pt["error_m"] > max(3.0 * typical_m, 50.0)]
            best = {
                "degree": deg,
                "projection": projection,
                "count": len(points),
                "typical_m": round(typical_m, 1),
                "largest_m": round(largest_m, 1),
                "typical_km": round(typical_m / 1000.0, 3),
                "largest_km": round(largest_m / 1000.0, 3),
                "outliers": outliers,
                "per_point": per_point,
                "_geo_to_px": (full_x, full_y),
            }

    if best is None:
        raise ValueError("Could not fit control points (points may be collinear or degenerate)")
    return best


def warp_scan(
    scan_path: pathlib.Path,
    points_cfg: dict[str, Any],
    out_path: pathlib.Path,
    *,
    projection: str = "equirectangular",
    width: int = 1400,
    mesh_step: int = 32,
) -> dict[str, Any]:
    """Warp a historical map scan onto `bounds` using Pillow Image.MESH and return overlay metadata."""
    try:
        from PIL import Image
    except ImportError as exc:
        raise SystemExit("Pillow is required for --warp (pip install Pillow). --check works without Pillow.") from exc

    res = evaluate_control_points(points_cfg["points"], projection=projection)
    bounds = points_cfg.get("bounds")
    if not isinstance(bounds, list) or len(bounds) != 4:
        raise ValueError("points JSON must include bounds: [west, south, east, north]")
    west, south, east, north = [float(b) for b in bounds]
    u0, v0 = _to_proj(south, west, projection)
    u1, v1 = _to_proj(north, east, projection)
    aspect = abs((v1 - v0) / max(abs(u1 - u0), 1e-9))
    height = max(64, int(round(width * aspect)))

    (fx_c, fx_n), (fy_c, fy_n) = res["_geo_to_px"]
    deg = res["degree"]

    def _out_to_src(ox: float, oy: float) -> tuple[float, float]:
        u = u0 + (ox / width) * (u1 - u0)
        v = v1 - (oy / height) * (v1 - v0)
        sx = _eval_poly(u, v, deg, fx_c, fx_n)
        sy = _eval_poly(u, v, deg, fy_c, fy_n)
        return sx, sy

    mesh = []
    for y in range(0, height, mesh_step):
        y2 = min(height, y + mesh_step)
        for x in range(0, width, mesh_step):
            x2 = min(width, x + mesh_step)
            tl = _out_to_src(x, y)
            bl = _out_to_src(x, y2)
            br = _out_to_src(x2, y2)
            tr = _out_to_src(x2, y)
            mesh.append(((x, y, x2, y2), (tl[0], tl[1], bl[0], bl[1], br[0], br[1], tr[0], tr[1])))

    img = Image.open(scan_path).convert("RGBA")
    warped = img.transform((width, height), Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_kw: dict[str, Any] = {}
    if out_path.suffix.lower() == ".webp":
        save_kw = {"quality": 85, "method": 4}
    warped.save(out_path, **save_kw)

    return {
        "id": str(points_cfg.get("id") or out_path.stem),
        "title": points_cfg.get("title") or {"en": out_path.stem},
        "year": points_cfg.get("year"),
        "url": out_path.as_posix(),
        "bounds": [west, south, east, north],
        "error_m": int(round(res["typical_m"])),
        "largest_error_m": int(round(res["largest_m"])),
        "degree": deg,
        "projection": projection,
        "width": width,
        "height": height,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--projection", choices=("equirectangular", "mercator"), default="equirectangular")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_chk = sub.add_parser("check", help="Validate control points and report LOOCV accuracy (stdlib only)")
    p_chk.add_argument("points_json", help="Path to control points JSON file")
    p_chk.add_argument("--json", action="store_true", help="Emit JSON output")

    p_wrp = sub.add_parser("warp", help="Warp scan onto bounds using Pillow Image.MESH")
    p_wrp.add_argument("scan_file", help="Input historical map image")
    p_wrp.add_argument("points_json", help="Path to control points JSON file")
    p_wrp.add_argument("--out", required=True, help="Output warped WebP/PNG path")
    p_wrp.add_argument("--width", type=int, default=1400, help="Output image width in pixels")

    args = ap.parse_args()
    cfg = json.loads(pathlib.Path(args.points_json).read_text(encoding="utf-8"))

    if args.cmd == "check":
        res = evaluate_control_points(cfg["points"], projection=args.projection)
        pub = {k: v for k, v in res.items() if not k.startswith("_")}
        if args.json:
            print(json.dumps(pub, ensure_ascii=False, indent=2))
        else:
            print(
                f"Degree {pub['degree']} ({pub['projection']}): {pub['count']} points, "
                f"typical LOOCV error = {pub['typical_m']} m ({pub['typical_km']} km), "
                f"max = {pub['largest_m']} m"
            )
            if pub["outliers"]:
                print("Outliers:", ", ".join(f"{o['name']} ({o['error_m']} m)" for o in pub["outliers"]))
        return 0

    if args.cmd == "warp":
        meta = warp_scan(
            pathlib.Path(args.scan_file),
            cfg,
            pathlib.Path(args.out),
            projection=args.projection,
            width=args.width,
        )
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
