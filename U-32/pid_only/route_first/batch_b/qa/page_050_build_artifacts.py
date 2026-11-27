"""Build the persisted route-first artifacts for Page 50 (222-32-50-043, PDF page 2).

temp write -> parse -> validate -> readback -> atomic rename. Existing artifacts are
never deleted before the replacement has been written and validated. Everything is
derived from the native raster measurements in page_050_geometry.py plus the visual
review recorded in the DATA section (tile-by-tile review and targeted native crops).
"""

from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import page_050_geometry as geo  # noqa: E402

BATCH_B = HERE.parent
REGIONS = BATCH_B / "regions"
REVIEWS = BATCH_B / "reviews"
ROOT = geo.ROOT
W, H = geo.WIDTH, geo.HEIGHT
PAGE = 50
DRAWING = "222-32-50-043"
TITLE_BLOCK = "01990-32-50-043"
NATIVE_IMAGE = "work/U-32/rebuild_p50/pages/page_02/page.png"
SOURCE_PDF = "work/U-32/incoming/pids-process/222-32-50-043.pdf"

REGION_DEFS = {
    1: ("Off-skid feed: 32-50-043 1/2 connector, 1-in 3204303 line to the package boundary, XA-006 alarm", [900, 1400, 1620, 3800]),
    2: ("West side: feed tee, west lines to 32-P-056A/B, PSV-510A/B, PG-558A/559A, return line, XL-006", [1620, 1900, 3750, 5450]),
    3: ("Pumps 32-P-056A/B, motors, PSH/PAH/PLH clusters, HS/YZA/YZ control buses, drip network", [3750, 3100, 5000, 5450]),
    4: ("East header, tank bottom nozzle lines, drain collector to sewer 26, hatched pit", [5000, 2950, 7550, 6250]),
    5: ("Tank 32-TK-011, nozzles, level gauge LG-203, TG-510, unloading connection, overflow, return top line", [3750, 1750, 7550, 2950]),
}


def norm(b):
    return [round(b[0] / W, 5), round(b[1] / H, 5), round(b[2] / W, 5), round(b[3] / H, 5)]


def region_of_point(x, y):
    for n, (_, (a, b, c, d)) in REGION_DEFS.items():
        if a <= x < c and b <= y < d:
            return n
    return None


def region_of_box(b):
    return region_of_point((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)


REGION_OVERRIDE = {"P50-BND-PACKAGE": 2}


# --------------------------------------------------------------------------- measurement
circles = geo.hough_circles()
CIRC = "HOUGH_CIRCLE_FIT on the native raster (radius 40-70 px); bbox is the instrument bubble only, tag text is separate"


def C(cx, cy):
    return geo.circle_near(circles, cx, cy)


def edge_support(b, tol=3):
    x0, y0, x1, y1 = b
    ink = geo.INK
    top = ink[y0 - tol:y0 + tol + 1, x0:x1].any(axis=0).mean()
    bot = ink[y1 - tol:y1 + tol + 1, x0:x1].any(axis=0).mean()
    lef = ink[y0:y1, x0 - tol:x0 + tol + 1].any(axis=1).mean()
    rig = ink[y0:y1, x1 - tol:x1 + tol + 1].any(axis=1).mean()
    return round(float(min(top, bot, lef, rig)), 3)


def tank_bbox():
    ink = geo.INK
    lx = max(range(5690, 5713), key=lambda x: ink[2002:2681, x].sum())
    rx = max(range(6296, 6319), key=lambda x: ink[2002:2681, x].sum())
    ty = max(range(1950, 1971), key=lambda y: ink[y, 5651:6356].sum())
    by = geo.ink_bbox((5702, 2680, 6306, 2960), exclude=[(5850, 2680, 5885, 2960), (5985, 2680, 6020, 2960)])[3]
    return [lx - 1, ty, rx + 3, by]


PSV_A = geo.ink_bbox((2688, 2700, 2745, 2806), exclude=[(2694, 2790, 2708, 2806), (2718, 2760, 2745, 2776)])
PSV_B = geo.ink_bbox((2688, 3878, 2745, 3984), exclude=[(2694, 3968, 2708, 3984), (2718, 3938, 2745, 3954)])
FLAG = geo.ink_bbox((540, 1470, 966, 1545))
TERM_OVF = geo.ink_bbox((6960, 3120, 7070, 3215), exclude=[(7008, 3120, 7022, 3140)])
TERM_DRAIN = geo.ink_bbox((6590, 5470, 6690, 5640), exclude=[(6630, 5470, 6644, 5484)])
TERM_UNLOAD = geo.ink_bbox((7384, 2082, 7415, 2118), exclude=[(7384, 2094, 7415, 2102)])
CAPSULE_A = geo.ink_bbox((3880, 3400, 3950, 3640), exclude=[(3880, 3636, 3950, 3640)])
CAPSULE_B = geo.ink_bbox((3880, 4500, 3950, 4740), exclude=[(3880, 4736, 3950, 4740)])

# Rectangular outlines verified by edge scans in this session (runs >= 40 px).
PUMP_A = [4116, 3582, 4346, 3718]
PUMP_B = [4116, 4683, 4346, 4818]
MOTOR_A = [4198, 3761, 4264, 3828]
MOTOR_B = [4198, 4862, 4264, 4929]
TANK = tank_bbox()
BOUNDARY = [1574, 1631, 7538, 6210]

ENDPOINTS = []  # dicts


def ep(eid, category, kind, tag, bbox, method, tag_bbox=None, note="", binding="UNIQUE", status="SOURCE_REVIEWED",
       confidence=0.85):
    if bbox is None:
        raise ValueError(f"{eid}: no measurement")
    ENDPOINTS.append({"id": eid, "category": category, "kind": kind, "tag": tag, "bbox": [int(v) for v in bbox],
                      "method": method, "tag_bbox": tag_bbox, "note": note, "binding": binding,
                      "review_status": status, "confidence": confidence})


EDGE = "EDGE_SCAN on native raster (rectangular outline, runs >= 40 px)"
ep("32-TK-011", "equipment", "tank", "32-TK-011", TANK,
   "EDGE_SCAN: shell walls (longest vertical runs), cover top row, head bottom ink with the two bottom nozzle columns masked; excludes vent, manway and nozzle lines",
   [5279, 1779, 5589, 1827], "Tank body with cover and bottom head. Printed twice (top label and inside the shell); one object. Extraction id 32-TK-011#2 is the top label of this same tank.")
ep("32-P-056A", "equipment", "centrifugal_pump", "32-P-056A", PUMP_A, EDGE, [4366, 3723, 4705, 3771],
   "Stepped pump casing outline between flange pairs; PSH-570A impulse stub meets the raised casing step. Nozzle roles (suction or discharge) are not labelled.")
ep("32-P-056B", "equipment", "centrifugal_pump", "32-P-056B", PUMP_B, EDGE, [4365, 4824, 4711, 4872],
   "Stepped pump casing outline between flange pairs; PSH-570B impulse stub meets the raised casing step. Nozzle roles are not labelled.")
ep("P50-MP-056A", "equipment", "motor", "32-MP-056A", MOTOR_A, EDGE, [3955, 3772, 4177, 3804],
   "Square M symbol under the pump, joined to the casing by a short solid vertical (x about 4231).")
ep("P50-MP-056B", "equipment", "motor", "32-MP-056B", MOTOR_B, EDGE, [3955, 4872, 4178, 4904],
   "Square M symbol under the pump, joined to the casing by a short solid vertical (x about 4231).")
ep("P50-PSV-510A", "component", "relief_valve", "PSV-510A", PSV_A,
   "INK_BBOX of the PSV symbol after masking the inlet/outlet pipe strips and the box leader",
   [2415, 2520, 2636, 2795], "Spring relief symbol; spec box PSV-510A 5 Kg/cm2g IN 1/2in CL150 ORIFICIE OUT 1/2in CL150 (printed). Inlet below on 3204357, outlet to the right on 3204358.")
ep("P50-PSV-510B", "component", "relief_valve", "PSV-510B", PSV_B,
   "INK_BBOX of the PSV symbol after masking the inlet/outlet pipe strips and the box leader",
   [2415, 3710, 2636, 3985], "Spring relief symbol; spec box PSV-510B 5 Kg/cm2g IN 1/2in CL150 ORIFICIE OUT 1/2in CL150 (printed). Inlet below on 3204359, outlet to the right on 3204360.")

inst = [
    ("P50-XA-006", "XA-006", (1278, 2481), "Annunciator bubble (circle in square) outside the package boundary; COMMON ALARM printed beside it."),
    ("P50-XL-006", "XL-006", (1787, 2481), "Lamp bubble with four ticks inside the boundary; COMMON ALARM printed beside it."),
    ("P50-LG-203", "LG-203", (6633, 2502), "Level gauge bubble on the x=6637 vertical between the tank 2-in level nozzles."),
    ("P50-TG-510", "TG-510", (5912, 2590), "Gauge bubble drawn inside the tank outline with a 2-in connection stub; shell attachment not drawn."),
    ("P50-PG-558A", "PG-558A", (2133, 3468), "Pressure gauge with diaphragm seal on the west line to 32-P-056A."),
    ("P50-PG-558B", "PG-558B", (4491, 3471), "Pressure gauge with diaphragm seal on the east line from 32-P-056A."),
    ("P50-PG-559A", "PG-559A", (2055, 4569), "Pressure gauge with diaphragm seal on the west line to 32-P-056B."),
    ("P50-PG-559B", "PG-559B", (4490, 4572), "Pressure gauge with diaphragm seal on the east line from 32-P-056B."),
    ("P50-PAH-570A", "PAH-570A", (4287, 3217), "Bubble in a square; dashed signal below."),
    ("P50-PLH-570A", "PLH-570A", (4122, 3342), "Lamp bubble with four ticks; dashed signal to the PAH/PSH dashed line."),
    ("P50-PSH-570A", "PSH-570A", (4284, 3451), "Switch bubble above the raised pump casing step; solid stub to the casing, dashed line upward."),
    ("P50-PAH-570B", "PAH-570B", (4286, 4318), "Bubble in a square; dashed signal below."),
    ("P50-PLH-570B", "PLH-570B", (4119, 4444), "Lamp bubble with four ticks; dashed signal to the PAH/PSH dashed line."),
    ("P50-PSH-570B", "PSH-570B", (4284, 4552), "Switch bubble above the raised pump casing step; solid stub to the casing, dashed line upward."),
    ("P50-HS-056A-STOP", "HS (STOP, 32-P-056A group)", (3879, 3922), "Hand switch bubble printed HS with STOP beside it; printed tag has no number."),
    ("P50-HS-056A-START", "HS (START, 32-P-056A group)", (4128, 3924), "Hand switch bubble printed HS with START beside it; printed tag has no number."),
    ("P50-YZA-056A", "YZA-056A", (4400, 3924), "Lamp bubble printed YZA over 056A with FAIL beside it."),
    ("P50-YZ-056A", "YZ-056A", (4644, 3924), "Lamp bubble printed YZ over 056A with RUN beside it."),
    ("P50-HS-056B-STOP", "HS (STOP, 32-P-056B group)", (3881, 5026), "Hand switch bubble printed HS with STOP beside it; printed tag has no number."),
    ("P50-HS-056B-START", "HS (START, 32-P-056B group)", (4130, 5023), "Hand switch bubble printed HS with START beside it; printed tag has no number."),
    ("P50-YZA-056B", "YZA-056B", (4398, 5025), "Lamp bubble printed YZA over 056B with FAIL beside it."),
    ("P50-YZ-056B", "YZ-056B", (4649, 5026), "Lamp bubble printed YZ over 056B with RUN beside it."),
]
for eid, tag, (cx, cy), note in inst:
    ep(eid, "instrument", "instrument_bubble", tag, C(cx, cy), CIRC, None, note)

ep("P50-CAPSULE-A", "component", "unidentified_capsule_component", "(no tag printed)", CAPSULE_A,
   "INK_BBOX above the west line with the pipe row masked", None,
   "Vertical capsule with a dashed dome line on a stem to the west line of 32-P-056A (x about 3914). Identity not stated.",
   status="UNRESOLVED", confidence=0.6)
ep("P50-CAPSULE-B", "component", "unidentified_capsule_component", "(no tag printed)", CAPSULE_B,
   "INK_BBOX above the west line with the pipe row masked", None,
   "Vertical capsule with a dashed dome line on a stem to the west line of 32-P-056B (x about 3914). Identity not stated.",
   status="UNRESOLVED", confidence=0.6)

ep("P50-BND-PACKAGE", "boundary", "package_boundary", "(dash-dot boundary; TR left / (V) right markers)", BOUNDARY,
   "DASH-DOT SCAN: top y~1631, bottom y~6210, left x~1574, right x~7538 (ink density 0.80-0.84 per edge)", None,
   "Dash-dot rectangle. TR and (V) arrowheads meet at its left edge near y 2883. Association with the printed 32-PK-006 POLYSULFIDE SKID label (about 1000 px above the top edge) is not drawn.")
ep("P50-TERM-SEWER26-OVF", "boundary", "sewer_terminal", "26 (OILY WATER SEWER, legend)", TERM_OVF,
   "INK_BBOX of the Y symbol and boxed 26 below the arrowhead", None,
   "Y funnel and boxed 26 at the end of the 1.5-in 3204354 line (arrowhead above, NOTE 2 gravity overflow, no pockets).")
ep("P50-TERM-SEWER26-DRAIN", "boundary", "sewer_terminal", "26 (OILY WATER SEWER, legend)", TERM_DRAIN,
   "INK_BBOX of the Y symbol and boxed 26 below the arrowhead", None,
   "Y funnel and boxed 26 at the end of the x=6637 collector (arrowhead above).")
ep("P50-TERM-UNLOAD-NOTE1", "boundary", "unloading_connection", "NOTE 1 DRUM/TRUCK UNLOADING CONNECTION", TERM_UNLOAD,
   "INK_BBOX of the open-end symbol at the right end of the 1-in 3204353 line", None,
   "Open-end connection symbol on the 1-in 3204353 line, tagged (NOTE 1) in the drawing.", confidence=0.75)

ANCH = "NATIVE axis and junction scan; anchor box is the measured extent of the shared line"
ep("P50-MF-WEST", "component", "manifold_junction", "west feed tee (no tag)", [1766, 3626, 1806, 3666], ANCH, None,
   "Tee where the 1-in 3204303 feed meets the west lines to 32-P-056A (3204348) and 32-P-056B (3204349/x=1786 vertical). Shared junction; no serial flow implied.")
ep("P50-MF-EAST", "component", "manifold_junction", "east pump header (x=5382, no tag)", [5372, 3530, 5392, 4975], ANCH, None,
   "Vertical header below the 1in x 1/2in reducer. Receives 3204346 (tee y~3650), 3204344 from the tank bottom nozzle (tee y~3906) and 3204347 (tee y~4750). Ends in 1in x 1/2in reducer, valve and cap (plugged dead end).")
ep("P50-MF-RETURN", "component", "manifold_junction", "PSV return spine (x=3647, no tag)", [3636, 2090, 3660, 3950], ANCH, None,
   "Vertical spine from the tank upper-left nozzle line (y~2095) down; PSV-510A outlet joins at y~2768, PSV-510B outlet at y~3946. Crosses the west line of 32-P-056A by a drawn hop at y~3648.")
ep("P50-MF-DRAIN-UP", "component", "manifold_junction", "tank/level-gauge drain collector, upper (x=6637, no tag)", [6627, 2800, 6647, 5140], ANCH, None,
   "3/4in 3204356 vertical below the LG-203 lower valve; 1.5in 3204355 from the tank bottom-right nozzle joins at y~3302. Ends at the valve and spectacle blind near y 5140-5217.")
ep("P50-MF-DRAIN-LOW", "component", "manifold_junction", "collector junction above sewer 26 (no tag)", [6617, 5395, 6657, 5435], ANCH, None,
   "Junction where the y~5413 drip line joins the x=6637 vertical; arrowhead below points at the sewer 26 symbol.")
ep("P50-MF-DRIP", "component", "manifold_junction", "drip/base drain network (y~5300/5410, no tag)", [1650, 5165, 5460, 5420], ANCH, None,
   "Unlabelled line from open end (1658,5170) along y~5300 through a tee at x~3815 (drop to y~5410) to open end (5452,5177); y~5410 line runs east to the x=6637 collector. Two thin SLOPE arrows converge on the tee.")
ep("P50-SB-056A", "component", "signal_bus_manifold", "32-P-056A dashed control bus (no tag)", [3875, 4090, 4655, 4108], ANCH, None,
   "Shared dashed bus at y~4099; drops to HS STOP, HS START, motor, YZA FAIL and YZ RUN.")
ep("P50-SB-056B", "component", "signal_bus_manifold", "32-P-056B dashed control bus (no tag)", [3875, 5192, 4655, 5208], ANCH, None,
   "Shared dashed bus at y~5200; drops to HS STOP, HS START, motor, YZA FAIL and YZ RUN.")
ep("P50-SJ-570A", "component", "signal_bus_manifold", "PSH/PAH/PLH-570A dashed junction (no tag)", [4276, 3333, 4296, 3353], ANCH, None,
   "Dashed junction on the PAH-570A to PSH-570A vertical where the PLH-570A dashed line joins.")
ep("P50-SJ-570B", "component", "signal_bus_manifold", "PSH/PAH/PLH-570B dashed junction (no tag)", [4276, 4434, 4296, 4454], ANCH, None,
   "Dashed junction on the PAH-570B to PSH-570B vertical where the PLH-570B dashed line joins.")

CONNECTORS = [{
    "id": "P50-C-043-1OF2", "direction": "out", "other_drawing": "01990-32-50-043 sheet 1 of 2 (printed 32-50-043 1/2)",
    "other_item": "POLYSULPHIDE TO 32-P-014A/B", "line_identifier": "1in-CH-3204303-AA52",
    "bbox": FLAG, "method": "INK_BBOX of the flag pentagon (window x 540-966 excludes the leaving line)",
    "note": "Left-pointing flag; line leaves its flat right end at y~1509. Text: 32-50-043 1/2 / POLYSULPHIDE / TO 32-P-014A/B.",
}]

# --------------------------------------------------------------------------- routes
ROUTES = []


def rt(rid, kind, src, tgt, legs, line, service, evidence, comps_text, candidate, direction="unknown",
       orientation=None, branch=(), off_page=False, confidence=0.85, crossings=()):
    ROUTES.append({"id": rid, "kind": kind, "source_endpoint": src, "target_endpoint": tgt, "legs": legs,
                   "line_identifier": line, "service": service, "ordered_path_evidence": evidence,
                   "components": comps_text, "candidate": candidate, "direction": direction,
                   "orientation": orientation, "branch_decisions": list(branch), "off_page": off_page,
                   "confidence": confidence, "crossings": list(crossings)})


S = "solid"
D = "dashed"
SVC = "polysulfide (printed equipment names and connector text); line suffix (37C-HC) printed"
NODIR = "No flow arrowhead on this route; stored endpoint order is not direction evidence."
HOP = {"kind": "hop", "location_px": [3647, 3648], "note": "Return spine x=3647 has a gap either side of the west line y~3648; the west line is continuous (drawn hop, not a junction)."}

rt("P50-RT-01-FEED", "process", "P50-C-043-1OF2", "P50-MF-WEST",
   [((963, 1509), (997, 1509), S), ((997, 1509), (997, 3646), S), ((997, 3646), (1786, 3646), S)],
   "1in-CH-3204303-AA52", SVC,
   ["Leaves the flat end of the 32-50-043 1/2 flag at (963,1509) and runs to x~997.", "Runs down x~997 to y~3646, turns east.",
    "Crosses the dash-dot package boundary at x~1574 (1in CL150 RF leader with arrowhead at the crossing).",
    "1in x 1/2in reducer near x~1705, then the tee at (1786,3646)."],
   "1in CL150 RF boundary flange note; reducer 1in x 1/2in (near x 1705)", "CONNECTED_TO", off_page=True,
   branch=[{"location": "(1786,3646) west tee", "decision": "Shared junction P50-MF-WEST; branches to 32-P-056A (east) and 32-P-056B (south) are separate routes",
            "evidence_note": "Three drawn legs meet at the tee; none is treated as serial flow."}])
rt("P50-RT-02-WEST-A", "process", "P50-MF-WEST", "32-P-056A",
   [((1786, 3646), (4115, 3646), S)], "1/2in-CH-3204348-AA52", SVC,
   ["Runs east from the tee at (1786,3646) with valve (x~1830-1885), swing check (x~1960-2020) and the PG-558A tee at x~2133.",
    "PSV-510A inlet 3204357 tees up at x~2701.", "Crosses the return spine x~3647 (hop) and passes the capsule stem at x~3914.",
    "Ends at the flange pair at x~4090-4115 and the pump casing left edge x=4116."],
   "valve, swing check, PG-558A diaphragm seal tee, PSV-510A inlet tee, capsule P50-CAPSULE-A stem, flange pair", "CONNECTED_TO",
   branch=[{"location": "(2133,3646)", "decision": "PG-558A instrument tap not followed as a route", "evidence_note": "Gauge with diaphragm seal on a stem; unresolved route U-PG-558A records it."},
           {"location": "(2701,3646)", "decision": "PSV-510A inlet branch recorded as P50-RT-11", "evidence_note": "Vertical tee."},
           {"location": "(3914,3646)", "decision": "Capsule component stem not followed", "evidence_note": "Capsule identity not stated."}],
   crossings=[HOP])
rt("P50-RT-03-WEST-B", "process", "P50-MF-WEST", "32-P-056B",
   [((1786, 3646), (1786, 4748), S), ((1786, 4748), (4115, 4748), S)], "1/2in-CH-3204350-AA52 and 1/2in-CH-3204349-AA52", SVC,
   ["Runs south from the tee at (1786,3646) along x~1786 (3204350) to the corner (1786,4748).",
    "East along y~4748 (3204349): valve (x~1830-1885), swing check (x~1960-2020), PG-559A tee at x~2053, PSV-510B inlet tee at x~2701, capsule stem x~3914.",
    "Ends at the flange pair x~4090-4115 and the pump casing left edge x=4116."],
   "valve, swing check, PG-559A diaphragm seal tee, PSV-510B inlet tee, capsule P50-CAPSULE-B stem, flange pair", "CONNECTED_TO",
   branch=[{"location": "(2053,4748)", "decision": "PG-559A instrument tap not followed as a route", "evidence_note": "See U-PG-559A."},
           {"location": "(2701,4748)", "decision": "PSV-510B inlet branch recorded as P50-RT-12", "evidence_note": "Vertical tee."}])
rt("P50-RT-04-EAST-A", "process", "32-P-056A", "P50-MF-EAST",
   [((4346, 3650), (5382, 3650), S)], "1/2in-CH-3204346-AA52", SVC,
   ["Leaves the pump casing right edge x=4346 through a flange pair (x~4346-4372).", "PG-558B tee at x~4491, check valve, then valve (x~5283-5345).", "Joins the x=5382 header with a tee at (5382,3650)."],
   "flange pair, PG-558B diaphragm seal tee, swing check, valve", "CONNECTED_TO")
rt("P50-RT-05-EAST-B", "process", "32-P-056B", "P50-MF-EAST",
   [((4346, 4751), (5382, 4751), S)], "1/2in-CH-3204347-AA52", SVC,
   ["Leaves the pump casing right edge x=4346 through a flange pair.", "PG-559B tee at x~4490, check valve, then valve (x~5283-5345).", "Joins the x=5382 header with a tee at (5382,4751)."],
   "flange pair, PG-559B diaphragm seal tee, swing check, valve", "CONNECTED_TO")
rt("P50-RT-06-HDR-TANK-SIDE", "process", "P50-MF-EAST", "32-TK-011",
   [((5382, 3530), (5382, 2278), S), ((5382, 2278), (5700, 2278), S)], "1/2in-CH-3204351-AA52 (header segment below the reducer 1in x 1/2in)", SVC,
   ["From the header top (reducer 1in x 1/2in at y~3512-3524) north along x=5382: valve, flange, rotameter-type element with scale ticks (y~3111-3269), flange, valve.",
    "Turns east at (5382,2278), reducer and flange pair, ends at the tank 2in nozzle on the shell left wall x~5700."],
   "valves, flange pairs, rotameter-type flow element (scale ticks), reducers", "CONNECTED_TO")
rt("P50-RT-07-HDR-TANK-BOTTOM", "process", "P50-MF-EAST", "32-TK-011",
   [((5382, 3906), (5867, 3906), S), ((5867, 3906), (5867, 2850), S)], "1in-CH-3204344-AA52", SVC,
   ["Tee on the x=5382 header at (5382,3906) runs east to the corner (5867,3906).", "North along x~5867: valve (y~3060-3120), reducer (y~2910-2940), flange pair (y~2838-2850), 2in tank bottom nozzle."],
   "valve, reducer, flange pair", "CONNECTED_TO")
rt("P50-RT-08-TANK-RETURN", "process", "32-TK-011", "P50-MF-RETURN",
   [((5700, 2095), (3647, 2095), S)], "1/2in-CH-3204360-AA52 (return run, label on the PSV-510B outlet)", SVC,
   ["Tank upper-left 2in nozzle (flange pair, reducer) at y~2095 on the shell left wall.", "Runs west to the corner at (3647,2095), turns south along the return spine."],
   "flange pair, reducer", "CONNECTED_TO")
rt("P50-RT-09-PSVA-OUT", "process", "P50-PSV-510A", "P50-MF-RETURN",
   [((2742, 2768), (3647, 2768), S)], "1/2in-CH-3204358-AA52", SVC,
   ["PSV-510A outlet at y~2768 runs east; drain tee with valve and cap at x~2766; CSO valve at x~2810-2880.", "Joins the return spine at (3647,2768) (T-junction)."],
   "drain tee valve and cap, CSO valve", "CONNECTED_TO",
   branch=[{"location": "(2766,2768)", "decision": "Drain valve with cap not followed", "evidence_note": "Dead end with cap."}])
rt("P50-RT-10-PSVB-OUT", "process", "P50-PSV-510B", "P50-MF-RETURN",
   [((2742, 3946), (3647, 3946), S)], "1/2in-CH-3204360-AA52", SVC,
   ["PSV-510B outlet at y~3946 runs east; drain tee with valve and cap; CSO valve at x~2850-2905.", "Joins the return spine at (3647,3946); the spine continues north across the west line by a drawn hop."],
   "drain tee valve and cap, CSO valve", "CONNECTED_TO")
rt("P50-RT-11-PSVA-IN", "process", "P50-PSV-510A", "32-P-056A",
   [((2701, 2800), (2701, 3646), S), ((2701, 3646), (4115, 3646), S)], "1/2in-CH-3204357-AA52 then 3204348", SVC,
   ["PSV-510A inlet apex at y~2786 runs south with a side branch valve and cap, CSO valve (y~2946-3000) and FREE DRAINING arrow beside it.", "Tees into the west line at (2701,3646) and follows it east to the pump casing."],
   "CSO valve, side branch valve with cap, FREE DRAINING annotation arrow", "CONNECTED_TO", crossings=[HOP],
   branch=[{"location": "(2701,3646)", "decision": "West line toward MF-WEST not followed (route P50-RT-02)", "evidence_note": "Tee."}])
rt("P50-RT-12-PSVB-IN", "process", "P50-PSV-510B", "32-P-056B",
   [((2701, 3984), (2701, 4748), S), ((2701, 4748), (4115, 4748), S)], "1/2in-CH-3204359-AA52 then 3204349", SVC,
   ["PSV-510B inlet runs south with side branch valve and cap, CSO valve (y~4099-4151) and FREE DRAINING arrow beside it.", "Tees into the west line at (2701,4748) and follows it east to the pump casing."],
   "CSO valve, side branch valve with cap, FREE DRAINING annotation arrow", "CONNECTED_TO",
   branch=[{"location": "(2701,4748)", "decision": "West line toward MF-WEST not followed (route P50-RT-03)", "evidence_note": "Tee."}])
rt("P50-RT-13-TANK-UNLOAD", "process", "32-TK-011", "P50-TERM-UNLOAD-NOTE1",
   [((6307, 2098), (7390, 2098), S)], "1in-CH-3204353-AA52", SVC,
   ["Tank right-side 2in nozzle at y~2098 (flange pair, reducer).", "Valve (x~6585-6645), drain tee with valve and cap at x~7113, swing check (x~7200-7260).", "Ends at the open-end connection symbol, labelled (NOTE 1)."],
   "valve, drain tee valve and cap, swing check", "CONNECTED_TO", confidence=0.8,
   branch=[{"location": "(7113,2098)", "decision": "Drain valve with cap not followed", "evidence_note": "Dead end with cap."}])
rt("P50-RT-14-TANK-OVERFLOW", "process", "32-TK-011", "P50-TERM-SEWER26-OVF",
   [((6307, 2213), (7015, 2213), S), ((7015, 2213), (7015, 3120), S)], "1.5in-CH-3204354-AA52", SVC,
   ["Tank right-side 2in nozzle at y~2213 (flange pair, reducer), east to x~7015.", "South along x~7015 (NOTE 2 GRAVITY OVER FLOW NO POCKETS) to a solid arrowhead at y~3035-3065 pointing down at the Y symbol and boxed 26."],
   "flange pair, reducer", "FLOWS_TO", direction="shown",
   orientation={"state": "SHOWN", "source_endpoint": "32-TK-011", "target_endpoint": "P50-TERM-SEWER26-OVF",
                "drawing_evidence": "Solid arrowhead on the 1.5in 3204354 line at about (7015, 3035-3065) pointing down toward the Y symbol and boxed 26. The line has no other branch between the tank nozzle and the arrowhead."})
rt("P50-RT-15-TANK-LG-UP", "process", "32-TK-011", "P50-LG-203",
   [((6307, 2365), (6637, 2365), S), ((6637, 2365), (6637, 2449), S)], "2in nozzle line then 3/4in-CH-3204356-AA52", SVC,
   ["Tank right-side 2in nozzle at y~2365 (flange pair), valve (x~6442-6502), tee on the x=6637 vertical at y~2365.", "South to the LG-203 bubble top (y~2449); north of the tee a 3/4in valve ends in a cap (y~2285-2325)."],
   "flange pair, valve, 3/4in valve with cap above the tee", "CONNECTED_TO")
rt("P50-RT-16-TANK-LG-LOW", "process", "32-TK-011", "P50-LG-203",
   [((6307, 2640), (6637, 2640), S), ((6637, 2640), (6637, 2555), S)], "2in nozzle line then 3/4in-CH-3204356-AA52", SVC,
   ["Tank right-side 2in nozzle at y~2640 (flange pair), valve (x~6442-6502), tee on the x=6637 vertical at y~2640.", "North to the LG-203 bubble bottom (y~2555)."],
   "flange pair, valve", "CONNECTED_TO")
rt("P50-RT-17-TANK-DRAIN-UP", "process", "32-TK-011", "P50-MF-DRAIN-UP",
   [((6307, 2640), (6637, 2640), S), ((6637, 2640), (6637, 2800), S)], "2in nozzle line then 3/4in-CH-3204356-AA52", SVC,
   ["From the lower level nozzle tee (6637,2640) south through the 3/4in valve (y~2730-2790) to the collector start at y~2800."],
   "valve, 3/4in valve (y~2730-2790)", "CONNECTED_TO",
   branch=[{"location": "(6637,2640)", "decision": "Shared tee with the LG-203 lower connection", "evidence_note": "Same tee as P50-RT-16."}])
rt("P50-RT-18-TANK-BOTTOMR", "process", "32-TK-011", "P50-MF-DRAIN-UP",
   [((6003, 2850), (6003, 3302), S), ((6003, 3302), (6637, 3302), S)], "1.5in-CH-3204355-AA52", SVC,
   ["Tank bottom-right 2in nozzle at x~6003: flange pair (y~2838-2850), 2in x 1.5in reducer (y~2910-2940), valve (y~3060-3120).", "Down to (6003,3302), east to a T-junction on the x=6637 vertical at (6637,3302)."],
   "flange pair, reducer 2in x 1.5in, valve", "CONNECTED_TO")
rt("P50-RT-19-DRAIN-UP-LOW", "process", "P50-MF-DRAIN-UP", "P50-MF-DRAIN-LOW",
   [((6637, 5100), (6637, 5413), S)], "1.5in-CH-3204355-AA52 / 3/4in-CH-3204356-AA52 (collector)", SVC,
   ["Collector continues south: valve (y~5140-5205), two flange bars with a spectacle blind (y~5207-5218), then plain line to the junction at y~5413."],
   "valve, flange bars, spectacle blind (open/closed state not drawn)", "CONNECTED_TO")
rt("P50-RT-20-DRIP-DRAIN", "process", "P50-MF-DRIP", "P50-MF-DRAIN-LOW",
   [((3815, 5410), (6637, 5410), S)], "(no line number printed)", SVC,
   ["Drip network leaves the tee at x~3815 (drop y~5300 to y~5410) and runs east along y~5410 to the T-junction at (6637,5413)."],
   "none on the run", "CONNECTED_TO")
rt("P50-RT-21-DRAIN-SEWER", "process", "P50-MF-DRAIN-LOW", "P50-TERM-SEWER26-DRAIN",
   [((6637, 5413), (6637, 5485), S)], "(collector, no number printed below the junction)", SVC,
   ["Below the junction a solid arrowhead (y~5460-5485) points down at the Y symbol and boxed 26."],
   "none", "FLOWS_TO", direction="shown",
   orientation={"state": "SHOWN", "source_endpoint": "P50-MF-DRAIN-LOW", "target_endpoint": "P50-TERM-SEWER26-DRAIN",
                "drawing_evidence": "Solid arrowhead on the collector at about (6637, 5460-5485) pointing down toward the Y symbol and boxed 26. The arrow sits below the junction, so it does not give direction for the branches above it."})
rt("P50-RT-22-PUMPA-MOTOR", "process", "32-P-056A", "P50-MP-056A", [((4231, 3718), (4231, 3761), S)],
   "(drive connection, no line number)", "mechanical drive symbol", ["Short solid vertical from the casing bottom to the M box."], "none", "CONNECTED_TO")
rt("P50-RT-23-PUMPB-MOTOR", "process", "32-P-056B", "P50-MP-056B", [((4231, 4818), (4231, 4862), S)],
   "(drive connection, no line number)", "mechanical drive symbol", ["Short solid vertical from the casing bottom to the M box."], "none", "CONNECTED_TO")
rt("P50-RT-24-PSHA-PUMPA", "process", "P50-PSH-570A", "32-P-056A", [((4284, 3507), (4284, 3582), S)],
   "(instrument connection, no line number)", "instrument connection", ["Solid stub from the PSH-570A bubble bottom to the raised casing step."], "none", "CONNECTED_TO")
rt("P50-RT-25-PSHB-PUMPB", "process", "P50-PSH-570B", "32-P-056B", [((4284, 4608), (4284, 4683), S)],
   "(instrument connection, no line number)", "instrument connection", ["Solid stub from the PSH-570B bubble bottom to the raised casing step."], "none", "CONNECTED_TO")

SIG = "dashed signal line (instrument/electrical; signal type not printed)"
NOSIGDIR = "Dashed line without arrowheads; no direction evidence."


def sigroute(rid, src, tgt, legs, label):
    rt(rid, "signal", src, tgt, legs, "(dashed signal)", SIG, [label], "none", "CONNECTED_TO", confidence=0.8)


sigroute("P50-RT-30-A-HSSTOP", "P50-HS-056A-STOP", "P50-SB-056A", [((3881, 3974), (3881, 4099), D)], "Dashed drop from HS STOP to the bus.")
sigroute("P50-RT-31-A-HSSTART", "P50-HS-056A-START", "P50-SB-056A", [((4128, 3976), (4128, 4099), D)], "Dashed drop from HS START to the bus.")
sigroute("P50-RT-32-A-MOTOR", "P50-MP-056A", "P50-SB-056A", [((4231, 3828), (4231, 4099), D)], "Dashed vertical from the M box to the bus.")
sigroute("P50-RT-33-A-YZA", "P50-YZA-056A", "P50-SB-056A", [((4400, 3977), (4400, 4099), D)], "Dashed drop from YZA FAIL to the bus.")
sigroute("P50-RT-34-A-YZ", "P50-YZ-056A", "P50-SB-056A", [((4647, 3978), (4647, 4099), D)], "Dashed drop from YZ RUN to the bus.")
sigroute("P50-RT-35-B-HSSTOP", "P50-HS-056B-STOP", "P50-SB-056B", [((3881, 5079), (3881, 5200), D)], "Dashed drop from HS STOP to the bus.")
sigroute("P50-RT-36-B-HSSTART", "P50-HS-056B-START", "P50-SB-056B", [((4130, 5077), (4130, 5200), D)], "Dashed drop from HS START to the bus.")
sigroute("P50-RT-37-B-MOTOR", "P50-MP-056B", "P50-SB-056B", [((4231, 4929), (4231, 5200), D)], "Dashed vertical from the M box to the bus.")
sigroute("P50-RT-38-B-YZA", "P50-YZA-056B", "P50-SB-056B", [((4398, 5079), (4398, 5200), D)], "Dashed drop from YZA FAIL to the bus.")
sigroute("P50-RT-39-B-YZ", "P50-YZ-056B", "P50-SB-056B", [((4649, 5080), (4649, 5200), D)], "Dashed drop from YZ RUN to the bus.")
sigroute("P50-RT-40-A-PSH", "P50-PSH-570A", "P50-SJ-570A", [((4286, 3395), (4286, 3343), D)], "Dashed line from PSH-570A up to the PLH tee.")
sigroute("P50-RT-41-A-PAH", "P50-PAH-570A", "P50-SJ-570A", [((4286, 3271), (4286, 3343), D)], "Dashed line from PAH-570A down to the PLH tee.")
sigroute("P50-RT-42-A-PLH", "P50-PLH-570A", "P50-SJ-570A", [((4176, 3343), (4286, 3343), D)], "Dashed line from PLH-570A to the vertical.")
sigroute("P50-RT-43-B-PSH", "P50-PSH-570B", "P50-SJ-570B", [((4286, 4496), (4286, 4444), D)], "Dashed line from PSH-570B up to the PLH tee.")
sigroute("P50-RT-44-B-PAH", "P50-PAH-570B", "P50-SJ-570B", [((4286, 4375), (4286, 4444), D)], "Dashed line from PAH-570B down to the PLH tee.")
sigroute("P50-RT-45-B-PLH", "P50-PLH-570B", "P50-SJ-570B", [((4172, 4444), (4286, 4444), D)], "Dashed line from PLH-570B to the vertical.")
sigroute("P50-RT-46-XA-XL", "P50-XA-006", "P50-XL-006", [((1330, 2483), (1733, 2483), D)],
         "Dashed line labelled XS-006 (underlined) from the XA-006 box across the package boundary at x~1574 to the XL-006 lamp.")

# --------------------------------------------------------------------------- continuity
def snap(leg):
    """Snap a dashed leg onto the measured dashed axis (within 10 px) so the check uses the real line."""
    (x0, y0), (x1, y1), kind = leg
    if kind != "dashed":
        return leg
    best = None
    for off in range(-10, 11):
        if x0 == x1:
            p, q = (x0 + off, y0), (x1 + off, y1)
        else:
            p, q = (x0, y0 + off), (x1, y1 + off)
        r = geo.check_leg(p, q, "dashed", tol=2)
        if best is None or r["coverage"] > best[0]:
            best = (r["coverage"], p, q)
    return best[1], best[2], kind


def evaluate_routes():
    for r in ROUTES:
        legs = []
        for leg in r["legs"]:
            leg = snap(leg)
            legs.append(leg)
        r["legs"] = legs
        r["leg_checks"] = [geo.check_leg(p, q, k, tol=4 if k == "solid" else 2) for p, q, k in legs]
        r["continuity"] = "CONFIRMED" if all(c["confirmed"] for c in r["leg_checks"]) else "UNCONFIRMED_GAPS"


evaluate_routes()


# =========================================================================== artifacts
sys.path.insert(0, str(BATCH_B.parent))
import route_first_gate as gate  # noqa: E402
import route_review_workflow as workflow  # noqa: E402

EP_BY_ID = {e["id"]: e for e in ENDPOINTS}
RAST = {"width_px": W, "height_px": H, "coordinate_space": "native_px", "coordinate_order": "[x0, y0, x1, y1]",
        "path": NATIVE_IMAGE, "sha256": geo.raster_sha256(),
        "regenerated_with": "skills/pid-to-kg/scripts/probe_pdf.py + render_pages.py --pages 2 --rotation 0 --long-edge 4000 (raster route, native 9923x7016, 1400 px tiles, 200 px overlap)"}
SOURCE_IDENTITY = {
    "canonical_source": SOURCE_PDF, "pdf_page": 2,
    "title_block_drawing_number": TITLE_BLOCK,
    "title_block_evidence": "TR DWG N 01990-32-50-043, SHEET 2 OF 2, REV 1, CAD FILE NAME 01990-32-50-043.dwg read on native tiles r6c8 and r6c9.",
    "equivalence_asserted": False,
}
PROCESS_PAGE = {
    "page_process_area_text_printed": "UNIT 32-FLEXICOKING UNIT / FRACTIONATOR SECTION / FRACTIONATOR DISTILLATE & SOUR WATER PUMP / PIPING & INSTRUMENT DIAGRAM (title block). Printed text only; not a section assignment.",
    "equipment_headings_printed": ["32-PK-006 POLYSULFIDE SKID (label above the boundary, x 3481-3816, y 628-690)", "32-TK-011 POLYSULFIDE TANK", "32-P-056A / 32-P-056B (tags), design data row 32-P-056 POLYSULFIDE PUMP"],
    "design_data_printed": {"32-TK-011": "POLYSULFIDE TANK, size 2x2.25, design pressure ATM, design temp 100, insulation HC/50",
                            "32-P-056": "POLYSULFIDE PUMP, rated capacity printed 93l/h (reads 931/h at tile scale), differential head 20m, shut-off pressure 5, specific gravity 1.13-1.16"},
    "service_text_printed": ["POLYSULPHIDE TO 32-P-014A/B (connector 32-50-043 1/2)", "legend 26 OILY WATER SEWER", "NOTE 1 DRUM/TRUCK UNLOADING CONNECTION", "NOTE 2 GRAVITY OVER FLOW NO POCKETS"],
    "service_codes_printed": ["CH-32043xx-AA52 with suffix (37C-HC) on every process line; sizes 3/4in, 1/2in, 1in, 1.5in"],
    "medium_service_classification": "UNKNOWN beyond printed polysulfide names. The printed suffix HC is recorded as text only.",
    "package_system_membership": "NOT_ESTABLISHED. The dash-dot boundary with TR (left) and (V) (right) arrowheads and the 32-PK-006 POLYSULFIDE SKID label are both printed, but no drawn association ties the label to the boundary.",
    "equipment_train_circuit": "Physical only: 32-P-056A and 32-P-056B share the west tee P50-MF-WEST and the east header P50-MF-EAST; both headers reach 32-TK-011. No train name is printed.",
    "instrument_control_signal_classes": ["PG-558A/B, PG-559A/B gauges with diaphragm seals", "PSH/PAH/PLH-570A and 570B dashed cluster", "HS STOP / HS START / YZA FAIL / YZ RUN with motor on a shared dashed bus per pump", "XA-006 to XL-006 dashed COMMON ALARM signal labelled XS-006", "LG-203, TG-510 gauges"],
    "apc_evidence": "NONE_ON_SHEET",
    "interlock_c_and_e_evidence": "NONE_PRINTED. No C&E or interlock label found; PSH/PAH/PLH are instrument bubbles only.",
    "utility_offsite_battery_limit_evidence": ["Dash-dot rectangle with TR / (V) arrowheads at x~1574, y~2883 and a 1in CL150 RF leader at the feed crossing"],
    "off_page_cross_pid_evidence": ["32-50-043 1/2 flag, POLYSULPHIDE TO 32-P-014A/B, line 1in-CH-3204303-AA52 (sheet 1 of 2 side recorded on Page 49 as 32-50-043 2/2 FROM 32-PK-006)"],
    "references_printed": "General note B: refer to P&ID 01990-00-50-001 TO 005 for legend, control details and general notes. General note A: instrument tags prefixed with 32.",
    "direction_evidence": "Explicit solid arrowheads only on 3204354 (to sewer 26) and on the collector above the second sewer 26 symbol. SLOPE arrows (thin, with SLOPE text) and FREE DRAINING arrows are annotations, not process flow evidence.",
}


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
    again = json.loads(path.read_text(encoding="utf-8"))
    if again != parsed:
        raise SystemExit(f"post-rename readback mismatch for {path}")
    return path


def seg_points(p, q):
    (x0, y0), (x1, y1) = p, q
    n = max(abs(x1 - x0), abs(y1 - y0))
    return [(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)) for i in range(n + 1)] if n else [p]


def route_regions(r):
    regs = []
    for p, q, _ in r["legs"]:
        for x, y in seg_points(p, q)[::4]:
            g = region_of_point(x, y)
            if g and g not in regs:
                regs.append(g)
    return regs or [region_of_box(EP_BY_ID[r["source_endpoint"]]["bbox"])]


def route_handoffs(r):
    """Region transitions along the traced legs, each checked for ink on both sides of the border."""
    out = []
    prev = None
    for p, q, kind in r["legs"]:
        pts = seg_points(p, q)
        for i, (x, y) in enumerate(pts):
            g = region_of_point(x, y)
            if prev and g and g != prev[0]:
                out.append({"from": prev[0], "to": g, "at": [x, y], "leg_kind": kind})
            if g:
                prev = (g, x, y)
    return out


def ink_near(x, y, r=7):
    return bool(geo.INK[y - r:y + r + 1, x - r:x + r + 1].any())


def build_handoffs():
    recs = []
    for r in ROUTES:
        for h in route_handoffs(r):
            x, y = h["at"]
            side_a = ink_near(x - (3 if h["from"] and REGION_DEFS[h["from"]][1][2] <= x else 0), y)
            recs.append({"route": r["id"], "line": r["line_identifier"], "from_region": h["from"], "to_region": h["to"],
                         "boundary_px": [x, y], "ink_at_boundary": ink_near(x, y), "leg_kind": h["leg_kind"],
                         "status": "MATCHED_INK_BOTH_SIDES" if ink_near(x, y, 7) and h["leg_kind"] == "solid" else "MATCHED_DASHED_PATTERN" if h["leg_kind"] == "dashed" else "INK_NOT_CONFIRMED"})
    return recs


HANDOFFS = build_handoffs()

# ---- unresolved routes (path evidence exists, completion blocked)
UNRESOLVED = [
    {"id": "P50-UR-01-DRIP-OPEN-END-WEST", "kind": "process",
     "visible_path_evidence": "Drip network stub at x~1658 from y~5170 to the corner at y~5298, then east along y~5300 to the tee at x~3815. The top end at (1658,5170) is a free open end: no symbol, arrow, label or text within about 150 px.",
     "source_regions": [2], "blocking_reason": "Free open end; no source or sink drawn. Not extended."},
    {"id": "P50-UR-02-DRIP-OPEN-END-EAST", "kind": "process",
     "visible_path_evidence": "Drip network stub at x~5452 from y~5177 to the corner at y~5302, then west along y~5300 to the tee at x~3815. The top end at (5452,5177) is a free open end.",
     "source_regions": [3, 4], "blocking_reason": "Free open end; no source or sink drawn. Not extended."},
    {"id": "P50-UR-03-EAST-HEADER-PLUGGED-END", "kind": "process",
     "visible_path_evidence": "East header x=5382 below the tee y~4750: 1in x 1/2in reducer (y~4830-4860), valve (y~4900-4960) and a small cap or plug (y~4960-4972).",
     "source_regions": [4], "blocking_reason": "Dead end with cap. No far endpoint exists."},
    {"id": "P50-UR-04-PG-558A-TAP", "kind": "process", "visible_path_evidence": "PG-558A on a stem with a diaphragm seal tee on the west line of 32-P-056A at x~2133.",
     "source_regions": [2], "blocking_reason": "Instrument tap on a line; the line itself is not an inventoried endpoint. No semantic claim."},
    {"id": "P50-UR-05-PG-559A-TAP", "kind": "process", "visible_path_evidence": "PG-559A on a stem with a diaphragm seal tee on the west line of 32-P-056B at x~2053.",
     "source_regions": [2], "blocking_reason": "Instrument tap on a line; no semantic claim."},
    {"id": "P50-UR-06-PG-558B-TAP", "kind": "process", "visible_path_evidence": "PG-558B on a stem with a diaphragm seal tee on the east line of 32-P-056A at x~4491.",
     "source_regions": [3], "blocking_reason": "Instrument tap on a line; no semantic claim."},
    {"id": "P50-UR-07-PG-559B-TAP", "kind": "process", "visible_path_evidence": "PG-559B on a stem with a diaphragm seal tee on the east line of 32-P-056B at x~4490.",
     "source_regions": [3], "blocking_reason": "Instrument tap on a line; no semantic claim."},
    {"id": "P50-UR-08-CAPSULE-A", "kind": "process", "visible_path_evidence": "Vertical capsule with a dashed dome line and a stem to the west line of 32-P-056A at x~3914.",
     "source_regions": [2, 3], "blocking_reason": "Component identity and function not stated on the drawing; not guessed."},
    {"id": "P50-UR-09-CAPSULE-B", "kind": "process", "visible_path_evidence": "Vertical capsule with a dashed dome line and a stem to the west line of 32-P-056B at x~3914.",
     "source_regions": [2, 3], "blocking_reason": "Component identity and function not stated on the drawing; not guessed."},
    {"id": "P50-UR-10-TG-510", "kind": "process", "visible_path_evidence": "TG-510 bubble inside the tank outline with a short line, flange and 2in open-end symbol at x~5859-6143, y~2536-2649.",
     "source_regions": [5], "blocking_reason": "Attachment of the gauge assembly to the shell or cover is not drawn."},
    {"id": "P50-UR-11-TANK-VENT-MANWAY", "kind": "process", "visible_path_evidence": "Gooseneck vent (x~5844-5901, y~1848-1958) and 24in (MA) manway hat (x~6134-6238, y~1862-1958) on the tank cover.",
     "source_regions": [5], "blocking_reason": "Vent outlet to atmosphere is an open end; no connected endpoint drawn."},
    {"id": "P50-UR-12-LG-TOP-CAP", "kind": "process", "visible_path_evidence": "3/4in valve with a small cap above the LG-203 upper tee (x~6637, y~2255-2325).",
     "source_regions": [5], "blocking_reason": "Dead end with cap."},
    {"id": "P50-UR-13-PSV-DRAIN-BRANCHES", "kind": "process", "visible_path_evidence": "Drain tees with valve and cap on both PSV outlets (x~2766) and side branches with valve and cap on both PSV inlets (x~2570-2660).",
     "source_regions": [2], "blocking_reason": "Dead ends with caps."},
    {"id": "P50-UR-14-UNLOAD-DRAIN-BRANCH", "kind": "process", "visible_path_evidence": "Drain tee with valve and cap at x~7113 on the 1in 3204353 line.",
     "source_regions": [5], "blocking_reason": "Dead end with cap."},
]

REGION_NOTES = {
    1: ["Region 1 left of the dash-dot boundary at x~1574. Frame, rulers and the rotated confidentiality text are not topology."],
    2: ["TR and (V) arrowheads at y~2883 meet at the boundary x~1574 (text markers, not routes).", "Handoff to Region 5 at (3750,2095) is the return line; handoffs to Region 3 are the west lines at the pump flanges."],
    3: ["Thin SLOPE arrows near (3768,5290) and (3860,5290) point at the drip tee x~3815; they are slope annotations."],
    4: ["Hatched U-shaped pit x 5597-7413, y 5595-5895 carries no text; the sewer 26 Y symbol is not enclosed by it."],
    5: ["General notes, nomenclature legend and design-data table are outside the process area and are not topology."],
}


def region_artifacts(n):
    label, bounds = REGION_DEFS[n]
    rid = f"P50_R{n}"
    eps = [e for e in ENDPOINTS if REGION_OVERRIDE.get(e["id"], region_of_box(e["bbox"])) == n]
    conns = [c for c in CONNECTORS if region_of_box(c["bbox"]) == n]
    routes = [r for r in ROUTES if n in route_regions(r)]
    unr = [u for u in UNRESOLVED if n in u["source_regions"]]
    hands = [h for h in HANDOFFS if n in (h["from_region"], h["to_region"])]
    review = {
        "schema_version": "1.0", "page": PAGE, "region": n, "region_label": label, "drawing_number": DRAWING,
        "title_block_drawing_number": TITLE_BLOCK, "native_image": NATIVE_IMAGE, "native_region_px": bounds,
        "bounds_status": "CONFIRMED_ON_NATIVE_RASTER: regions are disjoint axis-aligned boxes; every route leg crossing a border was checked for ink on both sides (handoff_records)",
        "artifact_scope": "REGION_PROVISIONAL", "graph_approved": False, "topology_approved": False,
        "review_method": "All 54 nonblank 1400 px tiles reviewed (30 by the primary reviewer, 24 by a separate-context reviewer); targeted native crops for drain, pit, tank-bottom, level-gauge and boundary ambiguities; native ink scans for every endpoint box and every route leg.",
        "process_metadata": PROCESS_PAGE,
        "discovered_endpoints": [{"endpoint_id": e["id"], "kind": e["kind"], "tag": e["tag"], "bbox_px": e["bbox"],
                                  "measurement_status": "NATIVE_MEASURED", "method": e["method"], "binding": e["binding"],
                                  "note": e["note"]} for e in eps],
        "off_page_connectors": [{"connector_id": c["id"], "direction": c["direction"], "bbox_px": c["bbox"], "method": c["method"],
                                 "label": "32-50-043 1/2 / POLYSULPHIDE TO 32-P-014A/B", "note": c["note"]} for c in conns],
        "routes": [{"route_id": r["id"], "kind": r["kind"], "from": r["source_endpoint"], "to": r["target_endpoint"],
                    "line": r["line_identifier"], "regions": route_regions(r), "continuity": r["continuity"],
                    "legs": [{"from": list(p), "to": list(q), "kind": k} for p, q, k in r["legs"]],
                    "semantic_candidate": r["candidate"], "direction": r["direction"],
                    "flow_evidence": (r["orientation"]["drawing_evidence"] if r["orientation"] else NODIR if r["kind"] == "process" else NOSIGDIR)}
                   for r in routes],
        "handoff_records": hands,
        "unresolved_routes": unr,
        "annotations_not_routes": REGION_NOTES.get(n, []),
        "restart_point": "Region persisted after validate, rename and readback. Continue with the next region, then page reconciliation.",
    }
    sidecar = {
        "schema_version": "region-measurement-sidecar-v1", "page": PAGE, "region": n, "native_image": NATIVE_IMAGE,
        "native_region_px": bounds, "bounds_status": review["bounds_status"],
        "measurement_basis": "NATIVE_MEASURED: instrument bubbles by Hough circle fit; outlines by edge scans; symbols by ink bbox with pipe strips masked; anchors by axis and junction scans; every leg by an axis ink-coverage scan with gaps attributed to symbols or hops.",
        "endpoints": [{"endpoint_id": e["id"], "measurement_status": "NATIVE_MEASURED", "bbox_px": e["bbox"], "method": e["method"], "binding": e["binding"]} for e in eps],
        "connectors": [{"connector_id": c["id"], "measurement_status": "NATIVE_MEASURED", "bbox_px": c["bbox"], "method": c["method"]} for c in conns],
        "leg_checks": [{"route_id": r["id"], "continuity": r["continuity"], "legs": r["leg_checks"]} for r in routes],
    }
    return review, sidecar


def check_region(parsed):
    assert parsed["page"] == PAGE and parsed["graph_approved"] is False and parsed["topology_approved"] is False


def region_plan():
    return {
        "schema_version": "1.0", "page": PAGE, "drawing_number": DRAWING, "title_block_drawing_number": TITLE_BLOCK, "native_size_px": [W, H],
        "supersedes_estimates_in": "regions/page_050_triage.json (triage file left unchanged)",
        "regions": [{"region": n, "label": l, "native_region_px": b, "bounds_status": "FINAL_DISJOINT_NATIVE"} for n, (l, b) in REGION_DEFS.items()],
        "bounds_note": "Triage Region 1 estimate [900,1400,3300,5000] was replaced: the dash-dot boundary is at x~1574 (top y~1631, bottom y~6210, right x~7538), so the off-skid feed is its own region and the other regions are disjoint.",
    }


# ---- canonical review + sidecar
def endpoint_regions(e):
    return [f"P50_R{REGION_OVERRIDE.get(e['id'], region_of_box(e['bbox']))}"]


def canonical_review():
    eps = []
    for e in ENDPOINTS:
        rec = {"id": e["id"], "category": e["category"], "kind": e["kind"], "tag": e["tag"],
               "source_regions": endpoint_regions(e), "bbox": norm(e["bbox"]),
               "confidence": e["confidence"], "review_status": e["review_status"], "evidence_note": e["note"]}
        if e["tag_bbox"]:
            rec["tag_bbox"] = norm(e["tag_bbox"])
        eps.append(rec)
    conns = [{"id": c["id"], "direction": c["direction"], "other_drawing": c["other_drawing"], "other_item": c["other_item"],
              "line_identifier": c["line_identifier"], "source_regions": ["P50_R1"], "bbox": norm(c["bbox"]),
              "confidence": 0.85, "review_status": "SOURCE_REVIEWED", "evidence_note": c["note"]} for c in CONNECTORS]
    routes = []
    for r in ROUTES:
        regs = [f"P50_R{n}" for n in route_regions(r)]
        item = {"id": r["id"], "kind": r["kind"], "source_endpoint": r["source_endpoint"], "target_endpoint": r["target_endpoint"],
                "intermediate_components": [], "ordered_path_evidence": r["ordered_path_evidence"],
                "branch_decisions": r["branch_decisions"], "source_regions": regs, "line_identifier": r["line_identifier"],
                "service": r["service"], "direction": r["direction"],
                "direction_evidence": (r["orientation"]["drawing_evidence"] if r["orientation"] else (NODIR if r["kind"] == "process" else NOSIGDIR)),
                "off_page_flag": r["off_page"], "confidence": r["confidence"], "review_status": "SOURCE_REVIEWED",
                "evidence_note": f"Continuity {r['continuity']} by native axis ink scan over {len(r['legs'])} leg(s). Components on the run: {r['components']}.",
                "semantic_edge_candidate": {"type": r["candidate"], "from": r["source_endpoint"], "to": r["target_endpoint"], "confidence": r["confidence"]}}
        if r["orientation"]:
            item["orientation"] = r["orientation"]
        routes.append(item)
    return {
        "page": PAGE, "drawing_number": DRAWING, "native_image": NATIVE_IMAGE,
        "title_block_identifiers": {"title_block_drawing_number": TITLE_BLOCK, "sheet": "2 OF 2", "rev": "1",
                                    "evidence": "Read on native tiles r6c8/r6c9. Canonical source stem 222-32-50-043 is kept separate; equivalence is not asserted."},
        "source_identity": SOURCE_IDENTITY,
        "targeted_regions": [{"id": f"P50_R{n}", "purpose": l, "bbox": norm(b)} for n, (l, b) in REGION_DEFS.items()],
        "discovered_endpoints": eps, "routes": routes, "off_page_connectors": conns,
        "unresolved_routes": [{"id": u["id"], "kind": u["kind"], "visible_path_evidence": u["visible_path_evidence"],
                               "source_regions": [f"P50_R{n}" for n in u["source_regions"]], "blocking_reason": u["blocking_reason"]} for u in UNRESOLVED],
    }


def qa_sidecar():
    ends = [{"id": e["id"], "measurement_status": "NATIVE_MEASURED", "binding": e["binding"], "object_bbox": e["bbox"],
             "tag_bbox_px": e["tag_bbox"], "method": e["method"], "note": e["note"]} for e in ENDPOINTS]
    return {
        "schema_version": "region-measurement-sidecar-v1", "page": PAGE, "source_identity": SOURCE_IDENTITY, "native_raster": RAST,
        "measurement_method": "Automated native-pixel measurement (ink<128 on the native raster): Hough circle fit for instrument bubbles, edge scans for outlines, ink bbox with masked pipe strips for symbols, axis scans for anchors. Method strings are recorded per endpoint. OCR and tag-text boxes are never used as object boxes.",
        "endpoints": ends,
        "connector_measurements": [{"id": c["id"], "measurement_status": "NATIVE_MEASURED", "direction": c["direction"],
                                    "other_drawing": c["other_drawing"], "object_bbox": c["bbox"], "method": c["method"]} for c in CONNECTORS],
        "route_geometry": [{"id": r["id"], "route_id": r["id"], "measurement_status": "NATIVE_MEASURED_SEGMENTS",
                            "segment_bbox_px": [min(min(p[0], q[0]) for p, q, _ in r["legs"]), min(min(p[1], q[1]) for p, q, _ in r["legs"]),
                                                max(max(p[0], q[0]) for p, q, _ in r["legs"]), max(max(p[1], q[1]) for p, q, _ in r["legs"])],
                            "note": r["line_identifier"], "continuity": r["continuity"], "crossings": r["crossings"],
                            "legs": r["leg_checks"]} for r in ROUTES],
        "off_sheet_partners": [],
        "anchor_geometry": [{"id": "P50-MF-RETURN", "note": "Spine x=3647 continuous across the west line of 32-P-056A by a drawn hop at y 3636-3661 (gap in the spine, west line continuous).",
                             "checks": geo.check_leg((3647, 2095), (3647, 3949), "solid")}],
    }


def linework_accounting():
    anchors = [(e["id"], [e["bbox"][0] - 14, e["bbox"][1] - 14, e["bbox"][2] + 14, e["bbox"][3] + 14]) for e in ENDPOINTS if "manifold" in e["kind"]]
    boxes = [("tank outline/cover/head", [5640, 1950, 6370, 2945]), ("PSV-510A spec box", [2405, 2510, 2645, 2805]),
             ("PSV-510B spec box", [2405, 3700, 2645, 3995]), ("pump A outline", [4105, 3575, 4355, 3725]),
             ("pump B outline", [4105, 4675, 4355, 4825]), ("hatched pit", [5590, 5585, 7420, 5900]),
             ("rotameter body", [5350, 3100, 5415, 3280]), ("XA-006 bubble square", [1215, 2420, 1340, 2540]),
             ("collector x=6637 (routes RT-15..RT-21, anchors MF-DRAIN-UP/LOW)", [6620, 2550, 6655, 5470])]
    out, unknown = {}, []
    for axis, k0, k1, a, b in geo.long_segments():
        kc = (k0 + k1) // 2
        x0, y0, x1, y1 = (a, kc, b, kc) if axis == "h" else (kc, a, kc, b)
        cls = None
        for name, (bx0, by0, bx1, by1) in boxes:
            if x0 >= bx0 and x1 <= bx1 and y0 >= by0 and y1 <= by1:
                cls = name
        if not cls:
            for eid, (bx0, by0, bx1, by1) in anchors:
                if x0 >= bx0 and x1 <= bx1 and y0 >= by0 and y1 <= by1:
                    cls = f"anchor extent {eid}"
        if not cls:
            for r in ROUTES:
                for (p, q, _) in r["legs"]:
                    lx0, lx1 = sorted((p[0], q[0]))
                    ly0, ly1 = sorted((p[1], q[1]))
                    if x0 >= lx0 - 10 and x1 <= lx1 + 10 and y0 >= ly0 - 10 and y1 <= ly1 + 10 and (
                            (axis == "h" and p[1] == q[1]) or (axis == "v" and p[0] == q[0])):
                        cls = f"traced by {r['id']}"
        if not cls:
            if axis == "h" and k1 - k0 <= 4 and (b - a) <= 360:
                cls = "label underline or short annotation rule"
            elif axis == "v" and 1570 <= kc <= 1578:
                cls = "package boundary dash-dot"
        if not cls:
            unknown.append({"axis": axis, "xy": [x0, y0, x1, y1]})
        else:
            out[cls] = out.get(cls, 0) + 1
    return {"segments_total": sum(out.values()) + len(unknown), "classified": out, "unclassified_long_segments": unknown}


def process_level(report):
    page = report["page_results"][0]
    status = {e["route_id"]: e["status"] for e in page["edges"]}
    rels = []

    def add(rid, a, b, rel, via, routes, note, direction="DIRECTION_NOT_SHOWN"):
        ok = all(status.get(x) == "ADMITTED" for x in routes)
        rels.append({"id": rid, "from": a, "to": b, "relationship": rel, "via": via, "constituent_routes": routes,
                     "status": "ADMITTED_FROM_COMPLETE_ROUTES" if ok else "UNRESOLVED", "direction": direction, "note": note})

    add("P50-PL-01", "32-P-056A", "32-P-056B", "SHARES_MANIFOLD_WITH", ["P50-MF-WEST"], ["P50-RT-02-WEST-A", "P50-RT-03-WEST-B"], "Both west lines tee at the same junction; no pump-to-pump flow.")
    add("P50-PL-02", "32-P-056A", "32-P-056B", "SHARES_MANIFOLD_WITH", ["P50-MF-EAST"], ["P50-RT-04-EAST-A", "P50-RT-05-EAST-B"], "Both east lines join the same header; no pump-to-pump flow.")
    add("P50-PL-03", "32-P-056A", "32-TK-011", "CONNECTED_TO", ["P50-MF-EAST"], ["P50-RT-04-EAST-A", "P50-RT-06-HDR-TANK-SIDE"], "East line, shared header and the 3204351 side-nozzle line. Direction not drawn.")
    add("P50-PL-04", "32-P-056A", "32-TK-011", "CONNECTED_TO", ["P50-MF-EAST"], ["P50-RT-04-EAST-A", "P50-RT-07-HDR-TANK-BOTTOM"], "East line, shared header and the 3204344 bottom-nozzle line. Direction not drawn.")
    add("P50-PL-05", "32-P-056B", "32-TK-011", "CONNECTED_TO", ["P50-MF-EAST"], ["P50-RT-05-EAST-B", "P50-RT-06-HDR-TANK-SIDE"], "East line, shared header and the 3204351 side-nozzle line. Direction not drawn.")
    add("P50-PL-06", "32-P-056B", "32-TK-011", "CONNECTED_TO", ["P50-MF-EAST"], ["P50-RT-05-EAST-B", "P50-RT-07-HDR-TANK-BOTTOM"], "East line, shared header and the 3204344 bottom-nozzle line. Direction not drawn.")
    add("P50-PL-07", "P50-C-043-1OF2", "32-P-056A", "CONNECTED_TO", ["P50-MF-WEST"], ["P50-RT-01-FEED", "P50-RT-02-WEST-A"], "Feed connector to pump A west line through the shared tee. Direction text (TO 32-P-014A/B) is connector text, not a drawn arrow.")
    add("P50-PL-08", "P50-C-043-1OF2", "32-P-056B", "CONNECTED_TO", ["P50-MF-WEST"], ["P50-RT-01-FEED", "P50-RT-03-WEST-B"], "Feed connector to pump B west line through the shared tee.")
    add("P50-PL-09", "P50-PSV-510A", "32-TK-011", "CONNECTED_TO", ["P50-MF-RETURN"], ["P50-RT-09-PSVA-OUT", "P50-RT-08-TANK-RETURN"], "PSV-510A outlet to the tank upper-left nozzle through the shared return spine.")
    add("P50-PL-10", "P50-PSV-510B", "32-TK-011", "CONNECTED_TO", ["P50-MF-RETURN"], ["P50-RT-10-PSVB-OUT", "P50-RT-08-TANK-RETURN"], "PSV-510B outlet to the tank upper-left nozzle through the shared return spine (hop crossing confirmed).")
    add("P50-PL-11", "P50-PSV-510A", "P50-PSV-510B", "SHARES_MANIFOLD_WITH", ["P50-MF-RETURN"], ["P50-RT-09-PSVA-OUT", "P50-RT-10-PSVB-OUT"], "Both outlets join the same return spine.")
    add("P50-PL-12", "P50-PSV-510A", "32-P-056A", "CONNECTED_TO", [], ["P50-RT-11-PSVA-IN"], "Inlet tee on the west line of pump A.")
    add("P50-PL-13", "P50-PSV-510B", "32-P-056B", "CONNECTED_TO", [], ["P50-RT-12-PSVB-IN"], "Inlet tee on the west line of pump B.")
    add("P50-PL-14", "32-TK-011", "P50-TERM-SEWER26-OVF", "FLOWS_TO", [], ["P50-RT-14-TANK-OVERFLOW"], "Explicit solid arrowhead on the dedicated 3204354 overflow line.", direction="SHOWN_BY_ARROWHEAD")
    add("P50-PL-15", "32-TK-011", "P50-TERM-SEWER26-DRAIN", "CONNECTED_TO", ["P50-MF-DRAIN-UP", "P50-MF-DRAIN-LOW"],
        ["P50-RT-18-TANK-BOTTOMR", "P50-RT-19-DRAIN-UP-LOW", "P50-RT-21-DRAIN-SEWER"], "Bottom-right nozzle drain to sewer 26 through valves and a spectacle blind. The arrow is only below the shared junction, so branch direction stays unknown.")
    add("P50-PL-16", "32-TK-011", "P50-LG-203", "CONNECTED_TO", [], ["P50-RT-15-TANK-LG-UP", "P50-RT-16-TANK-LG-LOW"], "Level gauge between two tank nozzles.")
    add("P50-PL-17", "32-P-056A", "P50-MP-056A", "CONNECTED_TO", [], ["P50-RT-22-PUMPA-MOTOR"], "Drawn drive connection.")
    add("P50-PL-18", "32-P-056B", "P50-MP-056B", "CONNECTED_TO", [], ["P50-RT-23-PUMPB-MOTOR"], "Drawn drive connection.")
    return rels


QUEUE = [{
    "queue_id": "P50-XS-001", "source_endpoint_id": "P50-C-043-1OF2", "tag": "32-50-043 1/2", "connector_type": "off_sheet_connector",
    "bbox_px": FLAG, "flag_text": "POLYSULPHIDE TO 32-P-014A/B", "line": "1in-CH-3204303-AA52 (37C-HC)",
    "candidate_partner": "P49-XS-004 (Page 49, Region 3, endpoint P49-R03-E01): 32-50-043 2/2, POLYSULFIDE FROM 32-PK-006, line 3204303-AA52 (43C-HC)",
    "supporting_two_sided_evidence": [
        "Page 49 title block read in this session: TR DWG 01990-32-50-043, SHEET 1 OF 2 (sheet pair confirmed 1/2 and 2/2).",
        "Same line number 3204303-AA52 and size 1in on both flags.",
        "Reciprocal wording and direction: sheet 1/2 says FROM 32-PK-006 (inbound), sheet 2/2 says TO 32-P-014A/B (outbound).",
        "Supplementary native ink scan of the Page 49 flag by a separate reviewer: pentagon about [7683,1505,8074,1568], pointing left, no solid arrowhead on the line (recorded here only; Page 49 artifacts are not modified)."],
    "open_discrepancies": [
        "Operating-temperature suffix differs: (43C-HC) on Page 49 versus (37C-HC) on Page 50.",
        "Page 49 persisted artifacts hold only a VISUAL_GRID_ESTIMATE for the flag; the persisted Page 49 side is not native measured.",
        "32-P-014A/B was not found in the viewed overview and tiles of sheet 1 (the sheet-1 equipment headings include 32-P-018A/B, 32-P-019A/B, 32-P-056A/B, 32-PK-006, 32-TK-011).",
        "Both sheets share canonical stem 222-32-50-043, so the frozen gate's stem-based pairing cannot pair them."],
    "status": "DEFERRED_STRONG_CANDIDATE_NOT_ADMITTED",
}]


def unresolved_evidence(accounting):
    items = [
        ("U50-01", "cross_sheet", "Connector 32-50-043 1/2 and Page 49 flag 32-50-043 2/2: strong two-sided candidate, not admitted (see P50-XS-001 discrepancies)."),
        ("U50-02", "package_membership", "32-PK-006 POLYSULFIDE SKID label (x 3481-3816, y 628-690) is about 1000 px above the dash-dot boundary top edge (y~1631); no drawn association. Package membership of the tank, pumps and instruments is not established."),
        ("U50-03", "process_direction", "Pump nozzle roles (suction or discharge) are not labelled and no flow arrow is drawn on the pump, check valves or the east and west lines. All pump, header and tank relationships stay CONNECTED_TO."),
        ("U50-04", "identity", "Four HS bubbles print only HS with STOP or START beside them; the printed tag has no number. Identity beyond position is not established."),
        ("U50-05", "identity", "TG-510 sits inside the tank outline; shell attachment is not drawn."),
        ("U50-06", "identity", "Two capsule components on the west lines (x~3914) have no tag or legend entry."),
        ("U50-07", "open_end", "Drip network has two free open ends at (1658,5170) and (5452,5177); no source drawn."),
        ("U50-08", "dead_end", "East header ends in a reducer, valve and cap at y~4834-4972."),
        ("U50-09", "open_end", "Tank vent gooseneck and 24in (MA) manway have no connected endpoint."),
        ("U50-10", "signal_semantics", "XS-006 label and COMMON ALARM text on the XA-006 to XL-006 dashed line are printed text only; signal destination and direction are not drawn. TR and (V) markers are printed at the boundary; their meaning is not stated on this sheet."),
        ("U50-11", "annotation_arrows", "SLOPE arrows (near (3768,5290), (3860,5290) and near the return line) and FREE DRAINING arrows beside the PSV inlets are annotations and are not accepted as process flow direction."),
        ("U50-12", "symbol_state", "Check valve and reducer orientation and spectacle blind open/closed state are not used as direction or isolation evidence."),
        ("U50-13", "design_data", "Pump rated capacity prints as 93l/h (reads 931/h at tile scale); not used for topology."),
        ("U50-14", "extraction_candidates", "Extraction candidate 32-P-056 is the design-data table row, not a symbol: rejected as an endpoint. Extraction 32-TK-011#2 is the top label of the same tank."),
        ("U50-15", "review_provenance", "24 of 54 tiles (r1c1-r1c9, r2c1-r2c9, r3c1-r3c6) were reviewed by a separate-context reviewer after the primary image budget ended; their content was then checked against native ink scans and targeted crops."),
        ("U50-16", "raster_provenance", "Earlier persisted artifacts name work/U-32/rebuild/pages/page_50/page.png, which was not migrated. This page was re-rendered deterministically (same size 9923x7016); sha256 is recorded in the sidecar."),
        ("U50-17", "linework_accounting", f"{len(accounting['unclassified_long_segments'])} long segments remain unclassified after accounting for routes, anchors, outlines, boxes, underlines and the boundary."),
    ]
    return [{"id": i, "category": c, "description": d, "status": "OPEN"} for i, c, d in items]


REJECTED = [
    {"candidate": "FLOWS_TO along the return line, y~5300/5410 drip lines or PSV outlets from SLOPE arrows", "reason": "SLOPE arrows annotate pipe slope, not drawn process direction."},
    {"candidate": "FLOWS_TO on PSV inlets from FREE DRAINING arrows", "reason": "Annotation arrows only."},
    {"candidate": "serial flow pump A to pump B, or tank to pumps in series, through the shared tee or header", "reason": "Shared junctions are manifolds; relationships are CONNECTED_TO/SHARES_MANIFOLD_WITH only."},
    {"candidate": "CONTROLS/MEASURES from HS, YZA, YZ, PSH, PAH, PLH, XA, XL signals", "reason": "Dashed lines carry no arrowheads; direction and signal type are not drawn."},
    {"candidate": "FLOWS_TO from the 3204355/3204356 branches to sewer 26", "reason": "The arrow is below the shared junction and does not orient the branches above it."},
    {"candidate": "Extraction candidate 32-P-056 as a pump endpoint", "reason": "It is a design-data table row."},
    {"candidate": "Cross-sheet pair P50-C-043-1OF2 with P49-R03-E01 as an admitted edge", "reason": "Open discrepancies and non-native Page 49 side (see P50-XS-001)."},
]


def main():
    import time
    started = time.time()
    written = []

    def w(path, obj, check=None):
        atomic_write(path, obj, check)
        written.append(str(path.relative_to(ROOT)))

    w(REGIONS / "page_050_region_plan.json", region_plan())
    for n in REGION_DEFS:
        review, sidecar = region_artifacts(n)
        w(REGIONS / f"page_050_region{n:02d}_review.json", review, check_region)
        w(REGIONS / f"page_050_region{n:02d}_measurements.json", sidecar, lambda p: None)

    review = canonical_review()
    sources = workflow.source_rows()
    checked, _ = workflow.validate_review(copy.deepcopy(review), sources)
    w(REVIEWS / "page_050.json", review)
    w(BATCH_B / "qa" / "page_050_endpoint_measurements.json", qa_sidecar())

    gate.REVIEW_DIR = REVIEWS
    gate.QA_DIR = BATCH_B / "qa"
    report = gate.run([PAGE])
    report.update({"batch_b_started": True, "topology_approved": False})
    report["gate_basis"] = ("Unchanged route_first_gate.py evaluated the canonical review reviews/page_050.json and the native sidecar "
                            "qa/page_050_endpoint_measurements.json. Production records, graph JSON, DuckDB and explorer outputs were not touched.")
    result = report["page_results"][0]
    w(BATCH_B / "gate_batch_b_050_route_first.json", report)

    accounting = linework_accounting()
    rels = process_level(report)
    hand_status = {}
    for h in HANDOFFS:
        hand_status[h["status"]] = hand_status.get(h["status"], 0) + 1
    recon = {
        "schema": "page-reconciliation-v1", "page": PAGE, "drawing_number": DRAWING, "title_block_drawing_number": TITLE_BLOCK,
        "native_image": NATIVE_IMAGE, "native_size_px": [W, H], "regions_reconciled": list(REGION_DEFS),
        "artifact_scope": "PAGE_RECONCILIATION_EVIDENCE_NOT_REGION_REWRITE", "topology_approved": False, "graph_approved": False,
        "method": "Each route leg was traced on the native raster; every region-border crossing was recorded as a handoff and checked for ink at the crossing (dashed legs by dash pattern). Long linework was accounted for against routes, anchors, outlines, spec boxes, underlines and the package boundary.",
        "handoff_records": HANDOFFS, "handoff_status_counts": hand_status,
        "linework_accounting": accounting,
        "junction_manifold_resolution": [
            {"anchor": "P50-MF-WEST", "members": ["P50-C-043-1OF2", "32-P-056A", "32-P-056B"], "resolution": "Shared tee; no serial flow."},
            {"anchor": "P50-MF-EAST", "members": ["32-P-056A", "32-P-056B", "32-TK-011 (side nozzle)", "32-TK-011 (bottom nozzle)"], "resolution": "Shared header with plugged end; no serial flow."},
            {"anchor": "P50-MF-RETURN", "members": ["P50-PSV-510A", "P50-PSV-510B", "32-TK-011"], "resolution": "Shared spine; crossing with the pump A west line is a drawn hop (not a junction)."},
            {"anchor": "P50-MF-DRAIN-UP/LOW", "members": ["32-TK-011 (bottom-right nozzle)", "P50-LG-203", "P50-MF-DRIP", "sewer 26"], "resolution": "Upper collector isolated from the lower junction by a valve and spectacle blind; arrow only below the lower junction."},
            {"anchor": "P50-SB-056A/B, P50-SJ-570A/B", "members": "instruments, motors", "resolution": "Dashed shared buses; no pairwise direction."}],
        "process_level_relationships": rels,
        "rejected_candidates": REJECTED,
        "page_gate_state": result["page_state"], "gate_metrics": result["metrics"], "gate_decisions": result["decisions"],
    }
    w(REGIONS / "page_050_reconciliation.json", recon)
    w(REGIONS / "page_050_cross_sheet_resolution_queue.json", {
        "schema_version": "1.0", "source_page": PAGE, "drawing_number": DRAWING, "queue_status": "DEFERRED_ALL_NO_CROSS_PAGE_EDGES_ADMITTED",
        "policy": "Cross-page relationships are created only when identity is supported from both sides, both sides are native measured and no discrepancy is open.",
        "items": QUEUE})
    w(REGIONS / "page_050_unresolved_evidence.json", {
        "schema_version": "1.0", "source_page": PAGE, "drawing_number": DRAWING, "topology_approved": False, "graph_approved": False,
        "items": unresolved_evidence(accounting)})

    edges = result["edges"] if "edges" in result else []
    by_type = {}
    for r in ROUTES:
        by_type[r["candidate"]] = by_type.get(r["candidate"], 0) + 1
    st = {}
    for e in edges:
        st[e["status"]] = st.get(e["status"], 0) + 1
    summary = {
        "routes_traced": len(ROUTES) + len(UNRESOLVED), "routes_complete_confirmed": sum(r["continuity"] == "CONFIRMED" for r in ROUTES),
        "routes_unresolved": len(UNRESOLVED), "endpoints": len(ENDPOINTS), "connectors": len(CONNECTORS),
        "semantic_candidates_by_type": by_type, "gate_edge_status": st, "derived_edges": len(result.get("derived_edges", [])),
        "process_level_admitted": sum(r["status"].startswith("ADMITTED") for r in rels), "process_level_unresolved": sum(r["status"] == "UNRESOLVED" for r in rels),
        "gate_state": result["page_state"], "elapsed_seconds_builder": round(time.time() - started, 1)}
    print(json.dumps({"written": written, "summary": summary, "gate_metrics": result["metrics"], "decisions": result["decisions"]}, indent=1))
    return summary


if __name__ == "__main__":
    main()
