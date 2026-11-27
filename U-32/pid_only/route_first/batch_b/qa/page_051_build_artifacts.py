"""Page 51 (222-32-50-044-01, PDF page 1): topology-first route-first artifacts.

Order enforced by this script:
  1. persist the visually traced topology/semantic candidates (no measurement yet);
  2. natively measure ONLY endpoints/connectors/anchors that participate in a candidate,
     plus an axis ink scan of each candidate route leg;
  3. persist regions, canonical review, native sidecar, then run the UNCHANGED frozen gate.
Everything not in a candidate stays in the unmeasured inventory with approximate
location only; approximate geometry is never promoted to native-measured evidence.
Writes are temp -> parse -> validate -> readback -> atomic rename.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi  # noqa: F401

Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent
BATCH_B = HERE.parent
REGIONS = BATCH_B / "regions"
REVIEWS = BATCH_B / "reviews"
ROOT = HERE.parents[4]
sys.path.insert(0, str(BATCH_B.parent))
import route_first_gate as gate  # noqa: E402
import route_review_workflow as workflow  # noqa: E402

PAGE = 51
DRAWING = "222-32-50-044-01"
TITLE_BLOCK = "01990-32-50-044 SHEET 1 OF 2 (AF DWG No 222-32-50-044-01, REV 8)"
NATIVE_IMAGE = "work/U-32/rebuild_p51/pages/page_01/page.png"
SOURCE_PDF = "work/U-32/incoming/pids-process/222-32-50-044-01.pdf"
RASTER = ROOT / NATIVE_IMAGE
_gray = np.array(Image.open(RASTER).convert("L"))
H, W = _gray.shape
INK = _gray < 128
SHA = hashlib.sha256(RASTER.read_bytes()).hexdigest()

REGION_DEFS = {
    1: ("West/suction side: PL/PW feeds, 20in suction line, start-up strainer, N2 purge, K-002 stage 1, performance and anti-surge controllers", [150, 0, 2400, 3450]),
    2: ("Discharge spine upper/east: PSV-211, 32-PSV-242, flushing naphtha strainer 32-F-033, flush header, east connectors", [2400, 0, 4130, 2480]),
    3: ("Discharge lower/south-east: 32-E-014A/B intercooler, cooling water, PSV-210, shell outlet to 32-V-009", [2400, 2480, 4130, 3450]),
}
TILES = [f"r{r}c{c}" for r in (1, 2, 3) for c in (1, 2, 3, 4)]


def norm(b):
    return [round(b[0] / W, 5), round(b[1] / H, 5), round(b[2] / W, 5), round(b[3] / H, 5)]


def region_of_point(x, y):
    for n, (_, (a, b, c, d)) in REGION_DEFS.items():
        if a <= x < c and b <= y < d:
            return n
    return None


def atomic_write(path: Path, obj, check=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    tmp.write_text(text, encoding="utf-8")
    parsed = json.loads(tmp.read_text(encoding="utf-8"))
    if parsed != json.loads(text):
        raise SystemExit(f"readback mismatch for {path}")
    if check:
        check(parsed)
    os.replace(tmp, path)
    if json.loads(path.read_text(encoding="utf-8")) != parsed:
        raise SystemExit(f"post-rename readback mismatch for {path}")
    return path


# ------------------------------------------------------------------ native geometry helpers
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


def leg_profile(p, q, tol):
    (x0, y0), (x1, y1) = p, q
    if y0 == y1:
        lo, hi = sorted((x0, x1))
        return "h", lo, np.array([INK[y0 - tol:y0 + tol + 1, x].any() for x in range(lo, hi + 1)])
    lo, hi = sorted((y0, y1))
    return "v", lo, np.array([INK[y, x0 - tol:x0 + tol + 1].any() for y in range(lo, hi + 1)])


def crossing_hop(axis, fixed, g0, g1):
    if axis == "v":
        return any(INK[r, fixed - 40:fixed - 8].all() and INK[r, fixed + 8:fixed + 41].all() for r in range(g0 - 3, g1 + 4))
    return any(INK[fixed - 40:fixed - 8, c].all() and INK[fixed + 8:fixed + 41, c].all() for c in range(g0 - 3, g1 + 4))


def end_ticks_symbol(axis, fixed, g0, g1, reach=24, minrun=12, span=34):
    """Swing-check style gap: a perpendicular end tick (>= minrun px tall) within `span` px on each side of the gap."""
    def tall(c):
        col = INK[fixed - reach:fixed + reach + 1, c] if axis == "h" else INK[c, fixed - reach:fixed + reach + 1]
        return any(b - a + 1 >= minrun for a, b in runs(col, minrun))
    left = any(tall(c) for c in range(g0 - span, g0 + 1))
    right = any(tall(c) for c in range(g1, g1 + span + 1))
    if not (left and right):
        return None
    return ink_bbox((g0 - span, fixed - reach, g1 + span + 1, fixed + reach + 1) if axis == "h" else (fixed - reach, g0 - span, fixed + reach + 1, g1 + span + 1))


def symbol_beside(axis, fixed, g0, g1, near=7, far=36, pad=14, minink=12):
    if axis == "h":
        a, b = INK[fixed - far:fixed - near, g0 - pad:g1 + pad + 1], INK[fixed + near:fixed + far + 1, g0 - pad:g1 + pad + 1]
        ox, oy, w, h = g0 - pad, fixed - far, g1 - g0 + 2 * pad + 1, 2 * far + 1
    else:
        a, b = INK[g0 - pad:g1 + pad + 1, fixed - far:fixed - near], INK[g0 - pad:g1 + pad + 1, fixed + near:fixed + far + 1]
        ox, oy, w, h = fixed - far, g0 - pad, 2 * far + 1, g1 - g0 + 2 * pad + 1
    if a.sum() < minink or b.sum() < minink:
        return end_ticks_symbol(axis, fixed, g0, g1)
    return ink_bbox((max(0, ox), max(0, oy), ox + w, oy + h))


def check_leg(p, q, kind="solid", tol=4):
    axis, lo, arr = leg_profile(p, q, tol)
    fixed = p[1] if axis == "h" else p[0]
    gaps = []
    maxgap = 5 if kind == "solid" else 45
    for a, b in runs(~arr, 1 if kind == "dashed" else maxgap):
        g0, g1 = lo + a, lo + b
        if kind == "dashed":
            if g1 - g0 > maxgap:
                gaps.append({"span": [g0, g1], "explanation": "UNEXPLAINED_WIDE_DASH_GAP"})
            continue
        if crossing_hop(axis, fixed, g0, g1):
            gaps.append({"span": [g0, g1], "explanation": "HOP_CROSSING"})
            continue
        sym = symbol_beside(axis, fixed, g0, g1)
        gaps.append({"span": [g0, g1], "explanation": "SYMBOL_COMPONENT" if sym else "UNEXPLAINED_GAP", "symbol_bbox": sym})
    bad = [g for g in gaps if g["explanation"].startswith("UNEXPLAINED")]
    cov = float(arr.mean())
    return {"axis": axis, "from": list(p), "to": list(q), "coverage": round(cov, 4), "gaps": gaps,
            "confirmed": not bad and cov > (0.8 if kind == "solid" else 0.5)}


def snap_polyline(pts, kind):
    """Snap each orthogonal segment onto the real ink axis (within 10 px), keeping shared corners consistent."""
    segs = []
    for p, q in zip(pts, pts[1:]):
        axis = "h" if p[1] == q[1] else "v"
        fixed0 = p[1] if axis == "h" else p[0]
        best = None
        for off in range(-10, 11):
            f = fixed0 + off
            pp, qq = ((p[0], f), (q[0], f)) if axis == "h" else ((f, p[1]), (f, q[1]))
            cov = check_leg(pp, qq, kind, tol=2)["coverage"]
            if best is None or cov > best[0] + 1e-9:
                best = (cov, f)
        segs.append([axis, best[1]])
    out = []
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        axis, f = segs[i]
        a = list(p)
        if axis == "h":
            a[1] = f
        else:
            a[0] = f
        if i > 0:
            pa, pf = segs[i - 1]
            if pa != axis:
                if pa == "h":
                    a[1] = pf
                else:
                    a[0] = pf
        out.append(tuple(a))
    last_axis, last_f = segs[-1]
    e = list(pts[-1])
    if last_axis == "h":
        e[1] = last_f
    else:
        e[0] = last_f
    out.append(tuple(e))
    return out


# ------------------------------------------------------------------ PASS 1: topology candidates (visual)
S, D = "solid", "dashed"
EP = {}   # id -> spec


def ep(eid, category, kind, tag, window, note, status="SOURCE_REVIEWED", exclude=(), method=None, conf=0.85):
    EP[eid] = {"id": eid, "category": category, "kind": kind, "tag": tag, "window": window, "exclude": exclude,
               "note": note, "review_status": status, "confidence": conf,
               "method": method or "INK_BBOX of the symbol inside a window cut around the drawn object on the native raster (pipe strips outside the window are not included)"}


CN = {}


def cn(cid, direction, other_item, line, window, other_drawing, note):
    CN[cid] = {"id": cid, "direction": direction, "other_item": other_item, "line_identifier": line, "window": window,
               "other_drawing": other_drawing, "note": note}


# equipment / components that participate in candidates
ep("32-K-002", "equipment", "compressor", "32-K-002", (2078, 775, 2347, 928),
   "Boxed STAGE 1 casing of the light ends compressor with 20in CL300 suction (left) and 16in CL300 discharge (right) nozzles. Driver M box and nozzle flanges are outside the box.")
ep("32-E-014A/B", "equipment", "heat_exchanger", "32-E-014A/B", (2466, 2806, 2549, 3058),
   "Two exchanger shell symbols stacked and joined by 12in shell lines; one printed tag A/B, individual A/B identity is not drawn, so one endpoint covers both. Side nozzle flanges are excluded.")
ep("32-F-033", "equipment", "strainer", "32-F-033", (3268, 1869, 3382, 2024),
   "Vessel-shaped LE compressor flushing naphtha strainer (design data row 32-F-033). Window excludes the top flange double line and side nozzle stubs.")
ep("P51-PSV-211", "component", "relief_valve", "PSV-211", (2798, 1504, 2840, 1579),
   "Spring relief symbol; spec box PSV-211 4.5 kg/cm2g IN 6in CL150 ORIFICE R OUT 8in CL150 (printed). Inlet below on 10in-PG-3204445, outlet right to 18in-BD-3204411.")
ep("P51-PSV-242", "component", "relief_valve", "32-PSV-242", (3306, 1331, 3372, 1409),
   "Spring relief symbol; spec box 32-PSV-242 20.5 kg/cm2g IN 1in CL300 ORIFICE D OUT 2in CL150 (printed). Inlet below on the vertical from 32-F-033 top, outlet right to 3in(HOLD)-BD-3204490.")
ep("P51-PSV-210", "component", "relief_valve", "PSV-210", (3095, 2586, 3145, 2633),
   "Spring relief symbol; spec box PSV-210 12 kg/cm2g IN 3/4in MNPT ORIFICE D OUT 1in FNPT (printed). Outlet right to 2in-D-3204414-AA51.")
ep("P51-PV-232", "component", "control_valve", "PV-232", (538, 2310, 578, 2362),
   "Control valve body with diaphragm actuator on 20in-PG-3204201; FO printed below, 20inx14in reducers either side. Mechanical stop note 6, vendor-supplied note 12.")
ep("P51-FV-292", "component", "control_valve", "FV-292", (1975, 1941, 2015, 2004),
   "Control valve with diaphragm actuator on the 12in spill-back leg to the discharge spine; FO printed below; FV-292 bubble to the left.")
ep("P51-EBV-204", "component", "valve", "EBV-204 (EBV(D))", (1657, 2327, 1695, 2361),
   "EBV(D) valve with M actuator on the 20in suction line near x~1680 (EZT-204 initiator, notes 3,8,22).")
ep("P51-STRAINER-START-UP", "component", "strainer", "START-UP STRAINER", (1872, 2199, 1900, 2229),
   "Conical start-up strainer symbol on the suction vertical, inside the dashed START-UP STRAINER box that carries PDT-502.")
ep("P51-CTRL-PERF", "component", "controller", "PERFORMANCE CONTROLLER", (570, 1988, 871, 2075),
   "Rectangle labelled PERFORMANCE CONTROLLER.")
ep("P51-CTRL-ANTISURGE", "component", "controller", "ANTI-SURGE CONTROLLER", (987, 1988, 1271, 2075),
   "Rectangle labelled ANTI-SURGE CONTROLLER.")
# junction / manifold anchors
ep("P51-MF-PLPW", "component", "junction_manifold", "(PL/PW merge tee)", (1140, 1530, 1166, 1600),
   "Vertical merge of 3in-PL-3204302 (from the north leg) and 3in-PW-3204306 (from the south leg) with two facing reducers; the 4in-PW-3204306 line leaves east. The symbol is not tagged as the spray nozzle of note 14.",
   method="INK_BBOX of the vertical merge strip including both reducers")
ep("P51-MF-SUCTION", "component", "junction_manifold", "(suction corner / N2 purge tee)", (1872, 2300, 1892, 2352),
   "Corner where the 20in-PG-3204201 line turns up and the 2in-N-3204426-AA52 purge line meets the suction vertical from the east.",
   method="INK_BBOX of the corner/tee strip on the suction vertical")
ep("P51-MF-DISCH", "component", "junction_manifold", "(16in/18in-PG-3204402 discharge spine)", (2498, 1056, 2522, 2800),
   "Shared discharge spine x~2509: 16in line from K-002, then branches/joins for 12in spill back (FV-292), 10in to PSV-211, 1in flush line, 10in spill back in, 4in PW in, PT/TT stubs, EBV-205, check valve; continues as 18in to 32-E-014A/B. Branches are separate routes; none is serial flow.",
   method="INK_BBOX of the vertical spine strip (window 24 px wide)")
ep("P51-MF-FLUSH", "component", "junction_manifold", "(flush naphtha header after 32-F-033)", (3058, 1926, 3122, 1938),
   "Short header on the 1in/1.5in PL line west of 32-F-033 where the two grey (new line) 1in-PL-3204442/443-BA22 verticals take off.",
   method="INK_BBOX of the header strip between the two takeoff verticals")
# boundary boxes
ep("P51-BND-34-PSV211", "boundary", "utility_box", "34 (FLARE HYDROCARBON, legend)", (3222, 1517, 3262, 1555), "Boxed 34 at the end of 18in-BD-3204411-AA52 (PSV-211 outlet).")
ep("P51-BND-34-PSV242", "boundary", "utility_box", "34 (FLARE HYDROCARBON, legend)", (3928, 1346, 3968, 1386), "Boxed 34 at the end of 3in(HOLD)-BD-3204490-AA52 (PSV-242 outlet).")
ep("P51-BND-11-CWS", "boundary", "utility_box", "11 (COOLING WATER SUPPLY, legend)", (2959, 3015, 2996, 3051), "Boxed 11 at the end of 8in-CS-3204422-AA58.")
ep("P51-BND-12-CWR", "boundary", "utility_box", "12 (COOLING WATER RETURN, legend)", (3414, 2812, 3456, 2850), "Boxed 12 at the end of 8in-CR-3204413-AA58.")
ep("P51-BND-26-OWS", "boundary", "utility_box", "26 (OILY WATER SEWER, legend)", (3418, 2692, 3458, 2732), "Boxed 26 below the Y funnel at the end of 2in-D-3204414-AA51.")
ep("P51-BND-32-N2", "boundary", "utility_box", "32 (NITROGEN, legend)", (2458, 2297, 2494, 2337), "Boxed 32 at the end of 2in-N-3204427-AA21 (nitrogen supply).")

SVC_GAS = "process gas (line codes PG, suction 43C-ST & IA / discharge 110C-IA printed)"
CN_NOTE = "Off-sheet flag; partner sheet text is only the printed label, no canonical stem match asserted."
cn("P51-C-042-OVHD", "in", "OVERHEAD GAS FROM DRUM 32-V-008", "20in-PG-3204201-AA52", (183, 2330, 392, 2364), "01990-32-50-042 (printed 32-50-042)", "Left-pointing flag; line 20in-PG-3204201-AA52 leaves its flat right end. " + CN_NOTE)
cn("P51-C-042-SPILL", "out", "1ST STAGE ANTI-SURGE SPILL BACK TO 32-E-011A-B", "12in-PG-3204401-AA52", (183, 925, 392, 958), "01990-32-50-042 (printed 32-50-042)", "Left-pointing flag; 12in-PG-3204401-AA52 (110C-ST) runs east from its right end. " + CN_NOTE)
cn("P51-C-043-PL", "in", "FRACTIONATOR DISTILLATE FROM 32-P-018A/B", "3in-PL-3204302-AA52", (183, 1420, 392, 1452), "01990-32-50-043 (printed 32-50-043)", "Left-pointing flag at 3in-PL-3204302-AA52. " + CN_NOTE)
cn("P51-C-043-PW", "in", "SOUR WATER FROM 32-P-019A/B", "3in-PW-3204306-AA52", (183, 1665, 392, 1697), "01990-32-50-043 (printed 32-50-043)", "Left-pointing flag at 3in-PW-3204306-AA52. " + CN_NOTE)
cn("P51-C-045-ASIN", "in", "ANTI-SURGE SPILL BACK FROM 2ND STAGE 32-K-002", "10in-PG-3204501-AA52", (3916, 2178, 4120, 2210), "01990-32-50-045 sheet 1/2 (printed 32-50-045 1/2)", "Left-pointing flag at the east margin; 10in-PG-3204501-AA52 (109C-ST) runs west. " + CN_NOTE)
cn("P51-C-055", "in", "HEAVY NAPHTHA FROM HYDROCRACKER UNIT", "1.5in-PL-3205515-BA22", (3916, 1917, 4120, 1948), "01990-32-50-055 (printed 32-50-055)", "Left-pointing flag at the east margin; 1.5in-PL-3205515-BA22 (40C-HC) runs west past 2inx1.5in reducer. " + CN_NOTE)
cn("P51-C-045-NAPH2", "out", "HEAVY NAPHTHA TO 2ND STAGE 32-K-002", "1in-PL-3204442-BA22", (3916, 1646, 4120, 1678), "01990-32-50-045 sheet 1/2 (printed 32-50-045 1/2)", "Right-pointing flag; grey (new line) 1in-PL-3204442-BA22 arrives from the west. " + CN_NOTE)
cn("P51-C-046", "out", "HEAVY NAPHTHA TO 3RD STAGE 32-K-002", "1in-PL-3204443-BA22", (3916, 1721, 4120, 1753), "01990-32-50-046 (printed 32-50-046)", "Right-pointing flag; grey (new line) 1in-PL-3204443-BA22 arrives from the west. " + CN_NOTE)
cn("P51-C-044-V009", "out", "TO 32-V-009", "18in-PZ-3204409-AA52", (3916, 3103, 4120, 3138), "01990-32-50-044 sheet 2/2 (printed 32-50-044 2/2)", "Right-pointing flag at the south-east; 18in-PZ-3204409-AA52 (41C-NI) arrives from the west. " + CN_NOTE)

ROUTES = []


def rt(rid, kind, src, tgt, pts, line, service, evidence, comps, cand, line_kind=S, orientation=None, branch=(), off_page=False, conf=0.85, inter=()):
    ROUTES.append({"id": rid, "kind": kind, "source_endpoint": src, "target_endpoint": tgt, "pts": pts, "line_kind": line_kind,
                   "line_identifier": line, "service": service, "ordered_path_evidence": evidence, "components": comps,
                   "candidate": cand, "orientation": orientation, "branch_decisions": list(branch), "off_page": off_page,
                   "confidence": conf, "inter": list(inter)})


def shown(src, tgt, ev):
    return {"state": "SHOWN", "source_endpoint": src, "target_endpoint": tgt, "drawing_evidence": ev}


NODIR = "No flow arrowhead on this route; stored endpoint order is not direction evidence. SLOPE and FREE DRAINING arrows are annotations."
SVC_PL = "naphtha/flushing and distillate (PL), sour water (PW); line codes printed"
br = lambda loc, dec, ev: {"location": loc, "decision": dec, "evidence_note": ev}

rt("P51-RT-01-PL-IN", "process", "P51-C-043-PL", "P51-MF-PLPW", [(393, 1437), (1152, 1437), (1152, 1550)], "3in-PL-3204302-AA52", SVC_PL,
   ["Leaves the flat end of the 32-50-043 flag at y~1437 and runs east.", "Swing check and a MIN. branch stub near x~1075 (thin line, not followed).", "Turns down at x~1152 into the merge with a facing reducer."],
   "swing check near x 1060", "CONNECTED_TO", off_page=True,
   branch=[br("(1075,1450)", "MIN. thin line not followed as a route", "Thin line labelled MIN.; recorded as unresolved U-MIN-1.")])
rt("P51-RT-02-PW-IN", "process", "P51-C-043-PW", "P51-MF-PLPW", [(393, 1682), (1152, 1682), (1152, 1580)], "3in-PW-3204306-AA52", SVC_PL,
   ["Leaves the flat end of the 32-50-043 flag at y~1682 and runs east.", "Swing check and a MIN. branch stub near x~1075 (not followed).", "Turns up at x~1152 into the merge with a facing reducer."],
   "swing check near x 1060", "CONNECTED_TO", off_page=True,
   branch=[br("(1075,1640)", "MIN. thin line not followed as a route", "Thin line labelled MIN.; recorded as unresolved U-MIN-2.")])
rt("P51-RT-03-PW-TO-DISCH", "process", "P51-MF-PLPW", "P51-MF-DISCH", [(1160, 1566), (1478, 1566), (1478, 2562), (2509, 2562)], "4in-PW-3204306-AA52", SVC_PL,
   ["4in line leaves the merge east at y~1566, solid arrowhead at the corner x~1478.", "Runs down x~1478 (crosses the 20in suction line at y~2347 with a gap in the suction line).", "Turns east at y~2562 with an arrowhead and ends with an arrowhead into the discharge spine at x~2509 (15DIA MIN dimension nearby)."],
   "none", "FLOWS_TO", orientation=shown("P51-MF-PLPW", "P51-MF-DISCH", "Solid arrowheads at the corner (1478,1566), at the lower corner (1478,2562) and into the spine at (2505,2562), all pointing along the PL/PW merge to discharge-spine direction."),
   branch=[br("(1478,2347)", "Crossing of the 20in suction line is a drawn gap in the suction line, not a junction", "Suction line y~2347 has a gap either side of the vertical x~1478.")])
rt("P51-RT-04-OVHD-TO-SUCTION", "process", "P51-C-042-OVHD", "P51-MF-SUCTION", [(393, 2347), (1875, 2347)], "20in-PG-3204201-AA52", SVC_GAS,
   ["Leaves the 32-50-042 flag at y~2347; PV-232 (with FO, reducers 20inx14in), PT-229/PT-230/TT-255/TT-254 stubs, FE-241 orifice with FT-241A/B, EBV-204 on the run.", "Crosses the 4in PW vertical at x~1478 (gap in the 20in line).", "Arrives at the suction corner x~1881."],
   "PV-232, FE-241 orifice, EBV-204 valve, several instrument stub tees", "CONNECTED_TO", off_page=True, inter=["P51-PV-232", "P51-EBV-204"],
   branch=[br("(1478,2347)", "20in line has a gap at the 4in PW vertical (drawn hop)", "Vertical continuous.")])
rt("P51-RT-05-SUCTION-TO-STRAINER", "process", "P51-MF-SUCTION", "P51-STRAINER-START-UP", [(1881, 2300), (1881, 2229)], "20in-PG-3204201-AA52", SVC_GAS,
   ["Suction vertical x~1881 rises from the corner/N2 tee to the conical start-up strainer."], "none", "CONNECTED_TO")
rt("P51-RT-06-STRAINER-TO-K002", "process", "P51-STRAINER-START-UP", "32-K-002", [(1881, 2199), (1881, 1022), (2100, 1022), (2100, 940)], "20in-PG-3204201-AA52 (20in CL300 nozzle)", SVC_GAS,
   ["Vertical x~1881 up to y~1022 (AT LOW POINT, drain tee at x~2008 not followed).", "East along y~1022 to x~2100.", "Up x~2100 to the 20in CL300 suction nozzle with a solid arrowhead pointing up into the compressor."],
   "none", "FLOWS_TO", orientation=shown("P51-STRAINER-START-UP", "32-K-002", "Solid arrowhead at about (2100,945) pointing up into the 20in CL300 nozzle of 32-K-002; the line carries no other arrowhead."),
   branch=[br("(2008,1022)", "AT LOW POINT drain tee and level-gauge bridle branch not followed as a route", "Recorded as unresolved U-BRIDLE-DRAIN.")])
rt("P51-RT-07-K002-TO-DISCH", "process", "32-K-002", "P51-MF-DISCH", [(2322, 930), (2322, 1062), (2509, 1062)], "16in-PG-3204402-AA52 (16in CL300 nozzle)", SVC_GAS,
   ["From the 16in CL300 discharge nozzle a solid arrowhead points down at about (2322,1056).", "Turns east at y~1062 with an arrowhead at the corner x~2509 into the discharge spine."],
   "none", "FLOWS_TO", orientation=shown("32-K-002", "P51-MF-DISCH", "Solid arrowhead at about (2322,1056) pointing down away from the 16in CL300 nozzle and a second arrowhead at the spine corner (2505,1062) pointing east."))
rt("P51-RT-08-DISCH-TO-E014", "process", "P51-MF-DISCH", "32-E-014A/B", [(2509, 1062), (2509, 2800)], "16in/18in-PG-3204402-AA52", SVC_GAS,
   ["Spine x~2509 runs south from y~1062 through EBV-205, a check valve (NOTE 1) and the 18inx16in reducer to the top nozzle of the first shell of 32-E-014A/B.", "Tees on this run (12in spill back, 10in to PSV-211, 1in flush, 10in spill-back in, 4in PW) are separate routes."],
   "EBV-205, check valve, reducer", "CONNECTED_TO",
   branch=[br("(2509,1993)", "12in spill-back tee", "Recorded in P51-RT-09."), br("(2509,1786)", "10in PSV-211 tee", "Recorded in P51-RT-10."),
           br("(2509,1932)", "1in flush tee", "Recorded in P51-RT-16."), br("(2509,2194)", "10in spill-back in", "Recorded in P51-RT-11."), br("(2509,2562)", "4in PW in", "Recorded in P51-RT-03.")])
rt("P51-RT-09-SPILL-OUT", "process", "P51-C-042-SPILL", "P51-FV-292", [(393, 941), (1522, 941), (1522, 1993), (1970, 1993)], "12in-PG-3204401-AA52", SVC_GAS,
   ["12in line leaves the 32-50-042 flag at y~941 east, FT-240/FE-240 orifice tee at x~1130.", "Down x~1522 (dashed trace beside) to y~1993, east to FV-292 (FO)."],
   "FE-240 orifice tee, FV-292 control valve", "CONNECTED_TO", off_page=True, inter=[])
rt("P51-RT-10-FV292-TO-DISCH", "process", "P51-FV-292", "P51-MF-DISCH", [(2018, 1993), (2509, 1993)], "12in-PG-3204401-AA52", SVC_GAS,
   ["From FV-292 east along y~1993 (NO POCKETS, two check symbols NOTE 15 near x~2400-2470) to the discharge spine tee."], "check valves (NOTE 15)", "CONNECTED_TO")
rt("P51-RT-11-ASIN-TO-DISCH", "process", "P51-C-045-ASIN", "P51-MF-DISCH", [(3913, 2194), (2518, 2194)], "10in-PG-3204501-AA52", SVC_GAS,
   ["From the 32-50-045 1/2 flag west along y~2194 (dashed trace beside) to the discharge spine; solid arrowhead at the spine pointing west into the spine."],
   "none", "FLOWS_TO", off_page=True, orientation=shown("P51-C-045-ASIN", "P51-MF-DISCH", "Solid arrowhead at about (2512,2194) pointing west into the discharge spine; flag text reads ANTI-SURGE SPILL BACK FROM 2ND STAGE."))
rt("P51-RT-12-DISCH-TO-PSV211", "process", "P51-MF-DISCH", "P51-PSV-211", [(2518, 1786), (2808, 1786), (2808, 1579)], "10in-PG-3204445-AA52", SVC_GAS,
   ["10in line leaves the spine east at y~1786 (110C-PP), turns up x~2808 to the PSV-211 inlet; a 2in CSC bypass loop and 3/4in drain valves sit beside the PSV (not followed)."],
   "PSV-211 inlet block valves (CSO/FP)", "CONNECTED_TO")
rt("P51-RT-13-PSV211-TO-FLARE", "process", "P51-PSV-211", "P51-BND-34-PSV211", [(2842, 1534), (3224, 1534)], "18in-BD-3204411-AA52", "flare relief (BD)",
   ["PSV-211 outlet east along y~1534 through CSO/FP valve, 2in tee at x~2958 not followed, then a solid arrowhead into the boxed 34."], "CSO/FP valve", "FLOWS_TO",
   orientation=shown("P51-PSV-211", "P51-BND-34-PSV211", "Solid arrowhead at about (3220,1534) entering boxed 34 at the end of 18in-BD-3204411-AA52 (a thin SLOPE arrow beside it is an annotation)."))
rt("P51-RT-14-C055-TO-F033", "process", "P51-C-055", "32-F-033", [(3913, 1932), (3382, 1932)], "1.5in-PL-3205515-BA22", "heavy naphtha (PL), 40C-HC",
   ["From the 32-50-055 flag west along y~1932 through valve, swing check and the 3/4in drain tee to the right nozzle of 32-F-033."], "valve, swing check, 3/4in drain tee", "CONNECTED_TO", off_page=True)
rt("P51-RT-15-F033-TO-FLUSH", "process", "32-F-033", "P51-MF-FLUSH", [(3268, 1932), (3122, 1932)], "1in-PL-3205515-BA22", "heavy naphtha (PL), 40C-HC",
   ["From the left nozzle of 32-F-033 west through a gate valve and the PG-519 tee to the flush header."], "gate valve, PG-519 tee", "CONNECTED_TO")
rt("P51-RT-16-FLUSH-TO-DISCH", "process", "P51-MF-FLUSH", "P51-MF-DISCH", [(3058, 1932), (2518, 1932)], "1in-PL-3205515-BA22", "heavy naphtha (PL), 40C-HC",
   ["From the flush header west through 1.5inx1in reducer, 1in valve, FI-363 and HV-218 (READABLE) to a tee on the discharge spine."], "reducer, valve, FI-363, HV-218", "CONNECTED_TO")
rt("P51-RT-17-FLUSH-TO-045-2ND", "process", "P51-MF-FLUSH", "P51-C-045-NAPH2", [(3065, 1932), (3065, 1666), (3913, 1666)], "1in-PL-3204442-BA22", "heavy naphtha (PL), 40C-HC (new line, grey highlight)",
   ["Grey band vertical x~3065 up to y~1666 then east to the 32-50-045 1/2 flag."], "none", "CONNECTED_TO", off_page=True)
rt("P51-RT-18-FLUSH-TO-046", "process", "P51-MF-FLUSH", "P51-C-046", [(3115, 1932), (3115, 1735), (3913, 1735)], "1in-PL-3204443-BA22", "heavy naphtha (PL), 40C-HC (new line, grey highlight)",
   ["Grey band vertical x~3115 up to y~1735 then east to the 32-50-046 flag."], "none", "CONNECTED_TO", off_page=True)
rt("P51-RT-19-F033-TO-PSV242", "process", "32-F-033", "P51-PSV-242", [(3322, 1866), (3322, 1409)], "1in (CL300) relief branch", "relief branch on strainer top",
   ["From the top flange of 32-F-033 up x~3322 through CSO/FP valves to the 32-PSV-242 inlet; the 2in-PL-3204489 label arrow and the 3/4in drain are branches (not followed)."], "CSO/FP valves", "CONNECTED_TO",
   branch=[br("(3322,1627)", "2in-PL-3204489-BA22 tee/arrow not followed", "Recorded as unresolved U-PL-3204489.")])
rt("P51-RT-20-PSV242-TO-FLARE", "process", "P51-PSV-242", "P51-BND-34-PSV242", [(3372, 1364), (3930, 1364)], "3in(HOLD)-BD-3204490-AA52", "flare relief (BD)",
   ["PSV-242 outlet east along y~1364 through FP/CSO valve and 3/4in tee to a solid arrowhead into the boxed 34."], "FP/CSO valve", "FLOWS_TO",
   orientation=shown("P51-PSV-242", "P51-BND-34-PSV242", "Solid arrowhead entering boxed 34 at about (3930,1364); a thin SLOPE arrow is an annotation."))
rt("P51-RT-21-CWS-TO-E014", "utility", "P51-BND-11-CWS", "32-E-014A/B", [(2962, 3033), (2557, 3033)], "8in-CS-3204422-AA58", "cooling water supply (box 11)",
   ["From boxed 11 west along y~3033 with a solid arrowhead at the box end, butterfly valve at x~2700, to the lower tube-side nozzle."], "butterfly valve", "FLOWS_TO",
   orientation=shown("P51-BND-11-CWS", "32-E-014A/B", "Solid arrowhead at about (2958,3033) pointing west on the 8in-CS-3204422-AA58 line leaving boxed 11 toward the exchanger."))
rt("P51-RT-22-E014-TO-CWR", "utility", "32-E-014A/B", "P51-BND-12-CWR", [(2557, 2828), (3414, 2828)], "8in-CR-3204413-AA58", "cooling water return (box 12)",
   ["From the upper tube-side nozzle east along y~2828 with TG-122 tee, PSV-210 vertical tee at x~3105 and butterfly valve to boxed 12."], "TG-122 tee, butterfly valve", "CONNECTED_TO",
   branch=[br("(3105,2828)", "PSV-210 vertical tee recorded as P51-RT-23", "Vertical to the PSV-210 inlet.")])
rt("P51-RT-23-PSV210-TO-SEWER", "utility", "P51-PSV-210", "P51-BND-26-OWS", [(3160, 2608), (3438, 2608), (3438, 2650)], "2in-D-3204414-AA51", "drain to oily water sewer (box 26)",
   ["PSV-210 outlet east along y~2608 to x~3438, then down with a solid arrowhead toward the Y funnel and boxed 26."], "none", "FLOWS_TO",
   orientation=shown("P51-PSV-210", "P51-BND-26-OWS", "Solid arrowhead at about (3438,2640) pointing down toward the Y funnel above boxed 26."))
rt("P51-RT-24-E014-TO-V009", "process", "32-E-014A/B", "P51-C-044-V009", [(2510, 3056), (2510, 3120), (3913, 3120)], "18in-PZ-3204409-AA52", "process gas (PZ), 41C-NI",
   ["From the bottom nozzle of the lower shell down x~2510 to y~3120 then east to the 32-50-044 2/2 TO 32-V-009 flag."], "none", "CONNECTED_TO", off_page=True)
rt("P51-RT-25-N2-TO-SUCTION", "utility", "P51-BND-32-N2", "P51-MF-SUCTION", [(2455, 2318), (1888, 2318)], "2in-N-3204427-AA21 / 2in-N-3204426-AA52", "nitrogen purge (box 32)",
   ["From boxed 32 west through gate valve, swing check, spectacle blind with 3/4in drains, ST/NI spec break (AA21 to AA52) to a solid arrowhead on the suction vertical at x~1885."],
   "valve, check, blind, spec break", "FLOWS_TO",
   orientation=shown("P51-BND-32-N2", "P51-MF-SUCTION", "Solid arrowhead at about (1888,2318) pointing west into the suction vertical on 2in-N-3204426-AA52."))
rt("P51-RT-26-PERF-ASC", "signal", "P51-CTRL-PERF", "P51-CTRL-ANTISURGE", [(868, 2031), (990, 2031)], "(dashed signal)", "dashed signal between controllers (type not printed)",
   ["Dashed line between PERFORMANCE CONTROLLER and ANTI-SURGE CONTROLLER at y~2031 with arrowheads at both ends."], "none", "CONNECTED_TO", line_kind=D, conf=0.8)

# signal / control paths traced but not promoted (no measured candidate endpoint)
UNRESOLVED = [
    ("P51-UR-SIG-01", "signal", "Compressor driver and trip network: HS-1500 (EMERGENCY S/P), IP interlock diamond, XA-201 (COMMON PROCESS TRIP FROM ESD), HS-1503 RESET, HS-1501 STOP, EMMS diamond, driver M box, YL-1501 RUNNING, YA-1500 FAULT, XS-201-1E/2E/3E dashed line east.",
     "Directional arrowheads exist on several dashed legs but instrument endpoints and the interlock diamond were not natively measured (topology-first); the XS-201 dashed line leaves the area to the east and is not traced to a measured endpoint.", [1]),
    ("P51-UR-SIG-02", "signal", "Instrument-to-controller bus: PI-225/FZLH/FZLL/FZI-232/FI-241A/B/TI-254/PI-229/TI-253/PI-228/TAH-253/FAL-241B/A indicator row on a dashed/circle bus to PERFORMANCE and ANTI-SURGE CONTROLLERs.",
     "Dotted-circle bus with many taps; endpoints not natively measured; bus junction semantics unresolved.", [1]),
    ("P51-UR-SIG-03", "signal", "Transmitters FT-241A/B, TT-254, PT-229 with arrowheads up into ANTI-SURGE CONTROLLER; TT-255/PT-230 to TI-255/PI-230.",
     "Arrowheads seen but transmitter bubbles were not natively measured; signal type not printed.", [1]),
    ("P51-UR-SIG-04", "signal", "PV-232 solenoid/trip: FZSH/FZSL/FZT-232 to PERFORMANCE CONTROLLER, XA-1500T, S solenoid, instrument air 19 to the three-way valve (NOTE 23).",
     "Instrument endpoints and solenoid valve not natively measured.", [1]),
    ("P51-UR-SIG-05", "signal", "FV-292 group: FZLH/FZLL/FZI/FZSH/FZSL/FZT-292, three-way valve, XA-1500T, FHC-1540 dashed from ANTI-SURGE CONTROLLER, instrument air 19.",
     "Instrument endpoints not natively measured.", [1]),
    ("P51-UR-SIG-06", "signal", "IS-201 dashed connectors: 32-50-044 2/2 TO IS-201, 32-50-045 2/2 FROM IS-201 (x2 at east), 32-50-044 2/2 dashed flag, 32-50-042 FROM IS-201 (south-west) and their long dashed runs; SIGNAL FROM PT-225 (32-50-042).",
     "Dashed legs are long and meander; connector flags not natively measured; destinations beyond the flags are off sheet.", [1, 2]),
    ("P51-UR-SIG-07", "signal", "EZT-204/EBV-204 and EZT-205/EBV-205 ESD valve initiators (dashed to the IS-201 network).",
     "Initiator bubbles and EBV-205 not natively measured.", [1, 2]),
    ("P51-UR-SIG-08", "signal", "Impulse/hybrid lines: PT-228, TT-253, PT-227/PI-227/PG-770, PDT-502/PDI-502 across the start-up strainer, PG-519, PDG-520 on 32-F-033, LT-444/LI-444/LG-445 on the level bridle.",
     "Instrument endpoints not natively measured; connection type (impulse vs signal) not printed.", [1, 2]),
    ("P51-UR-PRC-01", "process", "Level bridle and drain: 1.5in/2in valves around LG-445/LT-444 (D=20in L=1000mm), free-draining 1in-CD-3204468-AA51 to boxed 59.",
     "Branch from the 20in low point was traced visually only; bridle vessel identity is not tagged.", [1]),
    ("P51-UR-PRC-02", "process", "3/4in-CD-3204480-BA52 long horizontal to 32-50-093 TO CLOSED DRAIN flag and its tee to the 16in line.",
     "Origin tee not isolated; connector not measured.", [1, 2]),
    ("P51-UR-PRC-03", "process", "1in line (NOTE 13) beside the discharge spine, 2in CSC bypass of PSV-211, 2in-PL-3204489-BA22, 3/4in-CD-3204488-AA51 to boxed 59, 3/4in-PL-3204487-BA22 from tie-in diamond 32/44-04 to 32-F-033 bottom.",
     "Branch/bypass legs and the tie-in point were not traced to measured endpoints.", [2]),
    ("P51-UR-PRC-04", "process", "Shell-side 12in interconnect and tube-side 8in cross-over between the two shells of 32-E-014A/B; 1.5in-CR-3204458-AA58 and PSV-210 inlet; TG-122.",
     "A/B shell identities are not drawn; cross-over arrow direction not recorded.", [3]),
    ("P51-UR-PRC-05", "process", "MIN. thin lines at the PL/PW merge and the PL/PW check valves.",
     "Thin lines ending at the merge centre; type and role not printed.", [1]),
]

# ---- inventory of everything not measured (approximate, from tile reading; NOT native geometry)
INVENTORY_SPEC = [
    ("FI-240", "instrument", "r1c1", (1130, 745)), ("FT-240", "instrument", "r1c1", (1130, 850)), ("FE-240", "instrument", "r1c1", (1210, 870)),
    ("YA-1500", "instrument", "r1c2", (1922, 500)), ("YL-1501", "instrument", "r1c2", (1802, 625)), ("XA-201", "instrument", "r1c2", (1695, 708)),
    ("HS-1500", "instrument", "r1c2", (1583, 840)), ("IP (interlock diamond)", "component", "r1c2", (1797, 840)), ("EMMS (diamond)", "component", "r1c2", (1998, 625)),
    ("M (driver box)", "component", "r1c2", (1998, 840)), ("HS-1503", "instrument", "r1c2", (1688, 970)), ("HS-1501", "instrument", "r1c2", (1797, 970)),
    ("LG-445", "instrument", "r1c2", (1932, 1130)), ("LT-444", "instrument", "r1c2", (2156, 1130)), ("LI-444", "instrument", "r1c2", (2253, 1130)),
    ("TI-252", "instrument", "r1c2", (1695, 1195)), ("TT-252", "instrument", "r1c2", (1805, 1195)), ("PG-770", "instrument", "r1c2", (1779, 1395)),
    ("PT-228", "instrument", "r1c2", (2575, 1250)), ("TT-253", "instrument", "r1c2", (2575, 1365)), ("PT-227", "instrument", "r2c2", (1779, 1494)),
    ("PI-227", "instrument", "r2c2", (1658, 1494)), ("PDT-502", "instrument", "r2c2", (1753, 2206)), ("PDI-502", "instrument", "r2c2", (1643, 2206)),
    ("EZT-204", "instrument", "r2c2", (1565, 2232)), ("EZT-205", "instrument", "r2c2", (2434, 1782)), ("EBV-205", "component", "r2c2", (2417, 1888)),
    ("PI-225", "instrument", "r2c1", (301, 1795)), ("FZLH-232", "instrument", "r2c1", (385, 1795)), ("FZLL-232", "instrument", "r2c1", (467, 1795)),
    ("FZI-232", "instrument", "r2c1", (548, 1795)), ("FI-241A", "instrument", "r2c1", (641, 1795)), ("FI-241B", "instrument", "r2c1", (729, 1795)),
    ("TI-254", "instrument", "r2c1", (817, 1795)), ("PI-229", "instrument", "r2c1", (905, 1795)), ("TI-253", "instrument", "r2c1", (985, 1795)),
    ("PI-228", "instrument", "r2c1", (1072, 1795)), ("TAH-253", "instrument", "r2c1", (1160, 1795)), ("FAL-241B", "instrument", "r2c1", (1247, 1795)),
    ("FAL-241A", "instrument", "r2c1", (1334, 1795)), ("PY-225", "instrument", "r2c1", (892, 2162)), ("PHC-1530", "instrument", "r2c1", (971, 2162)),
    ("FZSH-232", "instrument", "r2c1", (698, 2284)), ("FZSL-232", "instrument", "r2c1", (769, 2284)), ("FZT-232", "instrument", "r2c1", (841, 2284)),
    ("XA-1500T", "instrument", "r2c1", (627, 2178)), ("PV-232 bubble", "instrument", "r2c1", (605, 2282)), ("FT-241A", "instrument", "r2c1", (1056, 2278)),
    ("TT-254", "instrument", "r2c1", (1139, 2278)), ("PT-229", "instrument", "r2c1", (1229, 2278)), ("FT-241B", "instrument", "r3c1", (1056, 2415)),
    ("FE-241", "instrument", "r3c1", (1122, 2400)), ("TI-255", "instrument", "r2c1", (1330, 2175)), ("TT-255", "instrument", "r2c1", (1330, 2278)),
    ("PI-230", "instrument", "r2c2", (1411, 2175)), ("PT-230", "instrument", "r2c2", (1411, 2278)), ("FHC-1540", "instrument", "r2c2", (1405, 1920)),
    ("FV-292 bubble", "instrument", "r2c2", (1920, 1918)), ("FZLH-292", "instrument", "r2c2", (2130, 1822)), ("FZLL-292", "instrument", "r2c2", (2200, 1822)),
    ("FZI-292", "instrument", "r2c2", (2271, 1822)), ("FZSH-292", "instrument", "r2c2", (2130, 1925)), ("FZSL-292", "instrument", "r2c2", (2200, 1925)),
    ("FZT-292", "instrument", "r2c2", (2271, 1925)), ("HV-218", "component", "r2c3", (2761, 1873)), ("FI-363", "instrument", "r2c3", (2912, 1933)),
    ("PG-519", "instrument", "r2c3", (3225, 1894)), ("PDG-520", "instrument", "r2c3", (3323, 2119)), ("TI-636", "instrument", "r3c2", (1337, 2767)),
    ("TT-636", "instrument", "r3c2", (1425, 2767)), ("TG-122", "instrument", "r3c3", (2814, 2751)), ("S-001 (spectacle blind symbol)", "component", "r3c2", (1310, 2455)),
    ("tie-in diamond 32/44-04", "component", "r2c3", (3150, 2154)),
]
INVENTORY = [{"tag": t, "category": c, "source_tile": tl, "approx_center_px": list(p), "geometry_status": "APPROXIMATE_FROM_TILE_READING_NOT_NATIVE_MEASURED",
              "status": "RETAINED_UNMEASURED_UNRESOLVED", "p_and_id_provenance": f"{DRAWING} PDF page 1, tile {tl}"} for t, c, tl, p in INVENTORY_SPEC]


def region_of_pt(p):
    return region_of_point(p[0], p[1])


def route_regions(r):
    regs = []
    for p, q in zip(r["pts"], r["pts"][1:]):
        n = max(abs(q[0] - p[0]), abs(q[1] - p[1])) // 20 + 1
        for i in range(n + 1):
            x, y = p[0] + (q[0] - p[0]) * i // n, p[1] + (q[1] - p[1]) * i // n
            g = region_of_point(x, y)
            if g and g not in regs:
                regs.append(g)
    return regs or [1]


def candidates_artifact():
    return {
        "schema_version": "1.0", "page": PAGE, "drawing_number": DRAWING, "phase": "PASS1_TOPOLOGY_CANDIDATES_BEFORE_MEASUREMENT",
        "native_image": NATIVE_IMAGE, "graph_approved": False, "topology_approved": False,
        "tiles_reviewed": {"total": 12, "nonblank": 12, "reviewed": TILES, "reviewed_by": "primary reviewer (all 12 viewed visually)"},
        "equipment_and_components_in_candidates": sorted(k for k, v in EP.items() if v["category"] != "boundary"),
        "boundary_endpoints_in_candidates": sorted(k for k, v in EP.items() if v["category"] == "boundary"),
        "connectors_in_candidates": sorted(CN),
        "routes": [{"id": r["id"], "kind": r["kind"], "from": r["source_endpoint"], "to": r["target_endpoint"], "line": r["line_identifier"],
                    "approx_pts": [list(p) for p in r["pts"]], "candidate": r["candidate"], "orientation": r["orientation"]["state"] if r["orientation"] else "UNKNOWN",
                    "evidence": r["ordered_path_evidence"]} for r in ROUTES],
        "traced_not_promoted": [{"id": u[0], "kind": u[1], "description": u[2], "blocking_reason": u[3]} for u in UNRESOLVED],
        "note": "Approximate path points are read from tiles; nothing here is native-measured. Measurement (pass 2) is limited to the endpoints, connectors and legs listed here.",
    }


# ------------------------------------------------------------------ PASS 2: selective native measurement
def measure():
    for e in EP.values():
        e["bbox"] = ink_bbox(e["window"], e["exclude"])
        if e["bbox"] is None:
            raise SystemExit(f"{e['id']}: no ink in window")
    for c in CN.values():
        c["bbox"] = ink_bbox(c["window"])
        if c["bbox"] is None:
            raise SystemExit(f"{c['id']}: no ink in window")
    for r in ROUTES:
        pts = snap_polyline(r["pts"], r["line_kind"])
        r["legs"] = [(p, q, r["line_kind"]) for p, q in zip(pts, pts[1:])]
        r["leg_checks"] = [check_leg(p, q, k, tol=4 if k == "solid" else 2) for p, q, k in r["legs"]]
        r["continuity"] = "CONFIRMED" if all(c["confirmed"] for c in r["leg_checks"]) else "UNCONFIRMED_GAPS"


RAST = {"width_px": W, "height_px": H, "coordinate_space": "native_px", "coordinate_order": "[x0, y0, x1, y1]", "path": NATIVE_IMAGE, "sha256": SHA,
        "regenerated_with": "skills/pid-to-kg/scripts/probe_pdf.py + render_pages.py (vector_text probe class, vector render 5000x3538, 1400 px tiles, 200 px overlap, no OCR); page text is outlined, so the 10 text-layer runs are hints only"}
SOURCE_IDENTITY = {"canonical_source": SOURCE_PDF, "pdf_page": 1, "title_block_drawing_number": TITLE_BLOCK,
                   "title_block_evidence": "AF DWG N 222-32-50-044-01 REV 8; REPLACEMENT 01990-32-50-044 SHEET 1 OF 2; CONTRACT AF-14-4232; UNIT 32 FLEXICOKING LIGHT ENDS SECTION LE COMPRESSOR FIRST STAGE P&ID read on tiles r3c4/r1c4.",
                   "equivalence_asserted": False}


def ep_regions(e):
    b = e["bbox"]
    return [f"P51_R{region_of_point((b[0] + b[2]) // 2, (b[1] + b[3]) // 2) or 1}"]


def canonical_review():
    eps = []
    for e in EP.values():
        eps.append({"id": e["id"], "category": e["category"], "kind": e["kind"], "tag": e["tag"], "source_regions": ep_regions(e),
                    "bbox": norm(e["bbox"]), "confidence": e["confidence"], "review_status": e["review_status"], "evidence_note": e["note"]})
    conns = [{"id": c["id"], "direction": c["direction"], "other_drawing": c["other_drawing"], "other_item": c["other_item"],
              "line_identifier": c["line_identifier"], "source_regions": ep_regions(c), "bbox": norm(c["bbox"]), "confidence": 0.85,
              "review_status": "SOURCE_REVIEWED", "evidence_note": c["note"]} for c in CN.values()]
    routes = []
    for r in ROUTES:
        item = {"id": r["id"], "kind": r["kind"], "source_endpoint": r["source_endpoint"], "target_endpoint": r["target_endpoint"],
                "intermediate_components": r["inter"], "ordered_path_evidence": r["ordered_path_evidence"], "branch_decisions": r["branch_decisions"],
                "source_regions": [f"P51_R{n}" for n in route_regions(r)], "line_identifier": r["line_identifier"], "service": r["service"],
                "direction": "shown" if r["orientation"] else "unknown",
                "direction_evidence": r["orientation"]["drawing_evidence"] if r["orientation"] else NODIR,
                "off_page_flag": r["off_page"], "confidence": r["confidence"], "review_status": "SOURCE_REVIEWED",
                "evidence_note": f"Visual topology trace first; continuity {r['continuity']} by native axis ink scan over {len(r['legs'])} leg(s). Components on the run: {r['components']}.",
                "semantic_edge_candidate": {"type": r["candidate"], "from": r["source_endpoint"], "to": r["target_endpoint"], "confidence": r["confidence"]}}
        if r["orientation"]:
            item["orientation"] = r["orientation"]
        routes.append(item)
    return {
        "page": PAGE, "drawing_number": DRAWING, "native_image": NATIVE_IMAGE,
        "title_block_identifiers": {"title_block_drawing_number": TITLE_BLOCK, "sheet": "1 OF 2", "rev": "8", "evidence": SOURCE_IDENTITY["title_block_evidence"]},
        "source_identity": SOURCE_IDENTITY,
        "targeted_regions": [{"id": f"P51_R{n}", "purpose": l, "bbox": norm(b)} for n, (l, b) in REGION_DEFS.items()],
        "discovered_endpoints": eps, "routes": routes, "off_page_connectors": conns,
        "unresolved_routes": [{"id": u[0], "kind": u[1], "visible_path_evidence": u[2], "source_regions": [f"P51_R{n}" for n in u[4]], "blocking_reason": u[3]} for u in UNRESOLVED],
    }


def qa_sidecar():
    return {
        "schema_version": "region-measurement-sidecar-v1", "page": PAGE, "source_identity": SOURCE_IDENTITY, "native_raster": RAST,
        "measurement_method": "Selective native-pixel measurement (ink<128): ink bbox inside a window per candidate endpoint, connector or anchor; axis ink-coverage scan per candidate route leg with gaps attributed to symbols or hops. Only objects in semantic candidates were measured; the rest of the sheet is in page_051_unmeasured_inventory.json with approximate positions.",
        "endpoints": [{"id": e["id"], "measurement_status": "NATIVE_MEASURED", "binding": "UNIQUE", "object_bbox": e["bbox"], "tag_bbox_px": None, "method": e["method"], "note": e["note"]} for e in EP.values()],
        "connector_measurements": [{"id": c["id"], "measurement_status": "NATIVE_MEASURED", "direction": c["direction"], "other_drawing": c["other_drawing"],
                                    "object_bbox": c["bbox"], "method": "INK_BBOX of the flag pentagon inside a window that stops at the flag edge (leaving line excluded)"} for c in CN.values()],
        "route_geometry": [{"id": r["id"], "route_id": r["id"], "measurement_status": "NATIVE_MEASURED_SEGMENTS",
                            "segment_bbox_px": [min(min(p[0], q[0]) for p, q, _ in r["legs"]), min(min(p[1], q[1]) for p, q, _ in r["legs"]),
                                                max(max(p[0], q[0]) for p, q, _ in r["legs"]), max(max(p[1], q[1]) for p, q, _ in r["legs"])],
                            "note": r["line_identifier"], "continuity": r["continuity"], "crossings": [], "legs": r["leg_checks"]} for r in ROUTES],
        "off_sheet_partners": [],
    }


def check_region(parsed):
    assert parsed["page"] == PAGE and parsed["graph_approved"] is False and parsed["topology_approved"] is False


def region_artifacts(n):
    label, bounds = REGION_DEFS[n]
    eps = [e for e in EP.values() if ep_regions(e) == [f"P51_R{n}"]]
    conns = [c for c in CN.values() if ep_regions(c) == [f"P51_R{n}"]]
    routes = [r for r in ROUTES if n in route_regions(r)]
    unr = [u for u in UNRESOLVED if n in u[4]]
    review = {
        "schema_version": "1.0", "page": PAGE, "region": n, "region_label": label, "drawing_number": DRAWING, "title_block_drawing_number": TITLE_BLOCK,
        "native_image": NATIVE_IMAGE, "native_region_px": bounds, "artifact_scope": "REGION_PROVISIONAL", "graph_approved": False, "topology_approved": False,
        "review_method": "Topology-first: all 12 nonblank tiles reviewed, candidates persisted (page_051_topology_candidates.json) before any measurement; then selective native measurement of candidate endpoints/connectors/anchors and axis scans of candidate legs.",
        "discovered_endpoints": [{"endpoint_id": e["id"], "kind": e["kind"], "tag": e["tag"], "bbox_px": e["bbox"], "measurement_status": "NATIVE_MEASURED", "method": e["method"], "note": e["note"]} for e in eps],
        "off_page_connectors": [{"connector_id": c["id"], "direction": c["direction"], "bbox_px": c["bbox"], "label": c["other_item"], "note": c["note"]} for c in conns],
        "routes": [{"route_id": r["id"], "kind": r["kind"], "from": r["source_endpoint"], "to": r["target_endpoint"], "line": r["line_identifier"], "regions": route_regions(r),
                    "continuity": r["continuity"], "legs": [{"from": list(p), "to": list(q), "kind": k} for p, q, k in r["legs"]], "semantic_candidate": r["candidate"],
                    "direction": "shown" if r["orientation"] else "unknown"} for r in routes],
        "unresolved_routes": [{"id": u[0], "kind": u[1], "visible_path_evidence": u[2], "blocking_reason": u[3]} for u in unr],
        "restart_point": "Region persisted after validate, rename and readback.",
    }
    sidecar = {"schema_version": "region-measurement-sidecar-v1", "page": PAGE, "region": n, "native_image": NATIVE_IMAGE, "native_region_px": bounds,
               "endpoints": [{"endpoint_id": e["id"], "measurement_status": "NATIVE_MEASURED", "bbox_px": e["bbox"], "method": e["method"]} for e in eps],
               "connectors": [{"connector_id": c["id"], "measurement_status": "NATIVE_MEASURED", "bbox_px": c["bbox"]} for c in conns],
               "leg_checks": [{"route_id": r["id"], "continuity": r["continuity"], "legs": r["leg_checks"]} for r in routes]}
    return review, sidecar


def main():
    started = time.time()
    written = []

    def w(path, obj, check=None):
        atomic_write(path, obj, check)
        written.append(str(path.relative_to(ROOT)))

    # PASS 1 artifact first: candidates exist before a single measurement is taken
    w(REGIONS / "page_051_topology_candidates.json", candidates_artifact())
    t_measure = time.time()
    measure()
    t_measure = time.time() - t_measure

    w(REGIONS / "page_051_region_plan.json", {"schema_version": "1.0", "page": PAGE, "drawing_number": DRAWING, "native_size_px": [W, H],
                                              "regions": [{"region": n, "label": l, "native_region_px": b} for n, (l, b) in REGION_DEFS.items()]})
    for n in REGION_DEFS:
        review, sidecar = region_artifacts(n)
        w(REGIONS / f"page_051_region{n:02d}_review.json", review, check_region)
        w(REGIONS / f"page_051_region{n:02d}_measurements.json", sidecar, lambda p: None)
    review = canonical_review()
    workflow.validate_review(copy.deepcopy(review), workflow.source_rows())
    w(REVIEWS / "page_051.json", review)
    w(BATCH_B / "qa" / "page_051_endpoint_measurements.json", qa_sidecar())
    w(REGIONS / "page_051_unmeasured_inventory.json", {
        "schema_version": "1.0", "page": PAGE, "drawing_number": DRAWING, "graph_approved": False,
        "policy": "Topology-first: objects not in a semantic candidate keep tag/identity, tile and approximate location only. Approximate positions are NOT native-measured evidence.",
        "items": INVENTORY})

    gate.REVIEW_DIR = REVIEWS
    gate.QA_DIR = BATCH_B / "qa"
    report = gate.run([PAGE])
    report.update({"batch_b_started": True, "topology_approved": False})
    report["gate_basis"] = "Unchanged route_first_gate.py evaluated reviews/page_051.json and qa/page_051_endpoint_measurements.json. Production records, graph JSON, DuckDB and explorer outputs were not touched."
    result = report["page_results"][0]
    w(BATCH_B / "gate_batch_b_051_route_first.json", report)

    queue_items = [{"queue_id": f"P51-XS-{i:03d}", "source_endpoint_id": c["id"], "printed_label": c["other_item"], "printed_other_drawing": c["other_drawing"],
                    "direction": c["direction"], "line": c["line_identifier"], "bbox_px": c["bbox"], "status": "DEFERRED",
                    "reason": "Partner sheet not reviewed in this run; no reciprocal measured flag; printed sheet text is not a canonical stem."}
                   for i, c in enumerate(CN.values(), 1)]
    queue_items += [{"queue_id": f"P51-XS-D{i}", "printed_label": t, "status": "DEFERRED_NOT_MEASURED",
                     "reason": "Dashed IS-201/42 signal flag not in a semantic candidate; not natively measured (topology-first)."}
                    for i, t in enumerate(["32-50-044 2/2 TO IS-201 (east, y~692)", "32-50-045 2/2 FROM IS-201 (east, y~805)", "32-50-044 2/2 FROM IS-201 (east, y~927)",
                                           "32-50-044 2/2 dashed flag (south-east, y~2452)", "32-50-042 FROM IS-201 (south-west, y~3288)", "32-50-042 SIGNAL FROM PT-225 (west, y~2031)",
                                           "32-50-093 TO CLOSED DRAIN (east, y~1152)"], 1)]
    w(REGIONS / "page_051_cross_sheet_resolution_queue.json", {"schema_version": "1.0", "source_page": PAGE, "drawing_number": DRAWING,
                                                              "queue_status": "DEFERRED_ALL_NO_CROSS_PAGE_EDGES_ADMITTED",
                                                              "policy": "Cross-page relationships are created only when identity is supported from both sides, both sides are native measured and no discrepancy is open.",
                                                              "items": queue_items})
    w(REGIONS / "page_051_unresolved_evidence.json", {"schema_version": "1.0", "source_page": PAGE, "drawing_number": DRAWING, "topology_approved": False, "graph_approved": False,
                                                      "items": [{"id": f"U51-{i:02d}", "category": c, "description": d, "status": "OPEN"} for i, (c, d) in enumerate([
                                                          ("topology", "13 signal/process groups traced visually but not promoted (see review unresolved_routes); topology_review_complete is false."),
                                                          ("spatial", "73 inventoried instruments/components keep approximate tile positions only; not native-measured and not in any candidate."),
                                                          ("connector", "9 candidate connectors and 7 dashed/drain flags unpaired; connector_reconciliation_complete is false."),
                                                          ("identity", "32-E-014A/B A vs B shell identity is not drawn; one endpoint covers both shells."),
                                                          ("identity", "PL/PW merge tee is not tagged as the spray nozzle of note 14; kept as an untyped junction anchor."),
                                                          ("source", "Page text is outlined (probe class vector_text but only 10 text runs); no OCR hints were available; tags read visually."),
                                                          ("title_block", "AF DWG 222-32-50-044-01 REV 8 and replacement number 01990-32-50-044 SHEET 1 OF 2 recorded separately; equivalence not asserted.")], 1)]})
    st = {}
    for e in result.get("edges", []):
        st[e["status"]] = st.get(e["status"], 0) + 1
    by_type = {}
    for r in ROUTES:
        by_type[r["candidate"]] = by_type.get(r["candidate"], 0) + 1
    conf = sum(r["continuity"] == "CONFIRMED" for r in ROUTES)
    summary = {"routes_candidates": len(ROUTES), "routes_continuity_confirmed": conf, "unresolved_traced_not_promoted": len(UNRESOLVED),
               "endpoints_measured": len(EP), "connectors_measured": len(CN), "inventory_unmeasured": len(INVENTORY),
               "semantic_candidates_by_type": by_type, "gate_edge_status": st, "derived_edges": len(result.get("derived_edges", [])),
               "gate_state": result["page_state"], "measure_seconds": round(t_measure, 1), "build_seconds": round(time.time() - started, 1)}
    print(json.dumps({"written": written, "summary": summary, "gate_metrics": result["metrics"], "decisions": result["decisions"]}, indent=1))
    unconf = [(r["id"], [c for c in r["leg_checks"] if not c["confirmed"]]) for r in ROUTES if r["continuity"] != "CONFIRMED"]
    print("UNCONFIRMED:", json.dumps(unconf)[:3500])
    for e in result.get("edges", []):
        if e["status"] != "ADMITTED":
            print(e["route_id"], e["status"], e["unresolved_reasons"], e["rejected_reasons"])
    return summary


if __name__ == "__main__":
    main()
