"""Page 50 (222-32-50-043, PDF page 2) native measurement and route continuity.

Reads the deterministic native render (work/U-32/rebuild_p50/pages/page_02/page.png,
produced by skills/pid-to-kg/scripts/render_pages.py) and returns measurements.
Nothing here guesses: every object box is an ink/edge/circle measurement on the
native raster, and every route leg is checked for ink continuity along its axis.
Gaps along a leg are attributed to a drawn symbol, a drawn hop crossing, or are
reported as unexplained.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[5]
RASTER = ROOT / "work/U-32/rebuild_p50/pages/page_02/page.png"
WIDTH, HEIGHT = 9923, 7016

_gray = np.array(Image.open(RASTER).convert("L"))
assert _gray.shape == (HEIGHT, WIDTH), _gray.shape
INK = _gray < 128


def raster_sha256() -> str:
    return hashlib.sha256(RASTER.read_bytes()).hexdigest()


def runs(arr, minlen):
    d = np.diff(np.concatenate([[0], arr.astype(np.int8), [0]]))
    return [(int(a), int(b) - 1) for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]) if b - a >= minlen]


def ink_bbox(win, exclude=()):
    x0, y0, x1, y1 = win
    sub = INK[y0:y1, x0:x1].copy()
    for a, b, c, d in exclude:
        sub[b - y0:d - y0, a - x0:c - x0] = False
    ys, xs = np.where(sub)
    if not len(xs):
        return None
    return [x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()) + 1, y0 + int(ys.max()) + 1]


def hough_circles():
    sub = _gray[1300:6400, 900:7650]
    blurred = cv2.GaussianBlur(sub, (5, 5), 1.5)
    found = cv2.HoughCircles(blurred, cv2.HOUGH_GRADIENT, dp=1.5, minDist=60, param1=120,
                             param2=55, minRadius=40, maxRadius=70)
    return [(int(x + 900), int(y + 1300), int(r)) for x, y, r in found[0]]


def circle_near(circles, cx, cy, tol=25):
    hits = [c for c in circles if abs(c[0] - cx) <= tol and abs(c[1] - cy) <= tol]
    if len(hits) != 1:
        raise ValueError(f"circle near {(cx, cy)}: {len(hits)} candidates")
    x, y, r = hits[0]
    return [x - r, y - r, x + r, y + r]


def symbol_components():
    """Ink components left after erasing long straight runs (symbols, text, arrows)."""
    er = INK.copy()
    for r in range(HEIGHT):
        for a, b in runs(INK[r], 100):
            er[r, a:b + 1] = False
    for c in range(WIDTH):
        for a, b in runs(INK[:, c], 100):
            er[a:b + 1, c] = False
    sub = er[1300:6400, 900:7650]
    lab, _ = ndi.label(ndi.binary_dilation(sub, iterations=6))
    comps = []
    for i, s in enumerate(ndi.find_objects(lab), 1):
        ink = int(sub[s].sum())
        if ink < 30:
            continue
        x0, x1 = s[1].start + 900 + 6, s[1].stop + 900 - 6
        y0, y1 = s[0].start + 1300 + 6, s[0].stop + 1300 - 6
        comps.append((x0, y0, x1, y1))
    return comps


_COMPS = None


def comps():
    global _COMPS
    if _COMPS is None:
        _COMPS = symbol_components()
    return _COMPS


def leg_profile(p, q, tol=4):
    (x0, y0), (x1, y1) = p, q
    if y0 == y1:
        lo, hi = sorted((x0, x1))
        arr = np.array([INK[y0 - tol:y0 + tol + 1, x].any() for x in range(lo, hi + 1)])
        return "h", lo, arr
    lo, hi = sorted((y0, y1))
    arr = np.array([INK[y, x0 - tol:x0 + tol + 1].any() for y in range(lo, hi + 1)])
    return "v", lo, arr


def crossing_hop(axis, fixed, gap_lo, gap_hi):
    """True when a perpendicular line is continuous through the gap (drawn hop)."""
    if axis == "v":
        return any(INK[r, fixed - 40:fixed - 8].all() and INK[r, fixed + 8:fixed + 41].all()
                   for r in range(gap_lo - 3, gap_hi + 4))
    return any(INK[fixed - 40:fixed - 8, c].all() and INK[fixed + 8:fixed + 41, c].all()
               for c in range(gap_lo - 3, gap_hi + 4))


def symbol_beside(axis, fixed, g0, g1, near=7, far=36, pad=14, minink=12):
    """A gap is a drawn symbol when ink stands on both sides of the pipe axis in the gap span."""
    if axis == "h":
        a = INK[fixed - far:fixed - near, g0 - pad:g1 + pad + 1]
        b = INK[fixed + near:fixed + far + 1, g0 - pad:g1 + pad + 1]
        ox, oy = g0 - pad, fixed - far
    else:
        a = INK[g0 - pad:g1 + pad + 1, fixed - far:fixed - near]
        b = INK[g0 - pad:g1 + pad + 1, fixed + near:fixed + far + 1]
        ox, oy = fixed - far, g0 - pad
    if a.sum() < minink or b.sum() < minink:
        return None
    box = ink_bbox((max(0, ox), max(0, oy), ox + (g1 - g0 + 2 * pad + 1 if axis == "h" else 2 * far + 1),
                    oy + (2 * far + 1 if axis == "h" else g1 - g0 + 2 * pad + 1)))
    return box


def check_leg(p, q, kind="solid", tol=4):
    """Return dict(coverage, gaps=[{span, explanation}], confirmed)."""
    axis, lo, arr = leg_profile(p, q, tol)
    fixed = p[1] if axis == "h" else p[0]
    gaps = []
    maxgap = 5 if kind == "solid" else 45
    for a, b in runs(~arr, maxgap if kind == "solid" else 1):
        g0, g1 = lo + a, lo + b
        if kind == "dashed":
            if g1 - g0 > maxgap:
                gaps.append({"span": [g0, g1], "explanation": "UNEXPLAINED_WIDE_DASH_GAP"})
            continue
        if crossing_hop(axis, fixed, g0, g1):
            gaps.append({"span": [g0, g1], "explanation": "HOP_CROSSING"})
            continue
        sym = symbol_beside(axis, fixed, g0, g1)
        gaps.append({"span": [g0, g1], "explanation": "SYMBOL_COMPONENT" if sym else "UNEXPLAINED_GAP",
                     "symbol_bbox": sym})
    bad = [g for g in gaps if g["explanation"].startswith("UNEXPLAINED")]
    return {"axis": axis, "from": list(p), "to": list(q), "coverage": round(float(arr.mean()), 4),
            "gaps": gaps, "confirmed": not bad and float(arr.mean()) > (0.8 if kind == "solid" else 0.5)}


def long_segments(min_len=150, max_thick=10, area=(900, 1400, 7600, 6300)):
    """Long straight ink runs (merged across adjacent rows/columns) inside area."""
    ax0, ay0, ax1, ay1 = area
    out = []
    for axis in ("h", "v"):
        items = []
        rng = range(ay0, ay1) if axis == "h" else range(ax0, ax1)
        for k in rng:
            line = INK[k, ax0:ax1] if axis == "h" else INK[ay0:ay1, k]
            base = ax0 if axis == "h" else ay0
            for a, b in runs(line, min_len):
                items.append((k, a + base, b + base))
        merged = []
        for k, a, b in items:
            for m in merged:
                if m[1] >= k - 1 and abs(a - m[2]) <= 8 and abs(b - m[3]) <= 8:
                    m[1] = k
                    m[2], m[3] = min(m[2], a), max(m[3], b)
                    break
            else:
                merged.append([k, k, a, b])
        for k0, k1, a, b in merged:
            if k1 - k0 <= max_thick:
                out.append((axis, k0, k1, a, b))
    return out
