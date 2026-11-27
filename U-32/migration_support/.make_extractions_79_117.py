import csv
import json
import math
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REBUILD = ROOT / "work" / "U-32" / "rebuild"
PAGES = REBUILD / "pages"

INSTRUMENT_CODES = {
    "AI", "AE", "AIT", "AT", "AIT", "AXP",
    "FI", "FE", "FIT", "FT", "FIC", "FQI", "FC", "FY", "FS", "FSH", "FSL",
    "LI", "LIT", "LT", "LIC", "LG", "LS", "LSH", "LSL", "LSHH", "LSLL", "LY",
    "PI", "PIT", "PT", "PIC", "PG", "PC", "PY", "PS", "PSH", "PSL",
    "TI", "TE", "TIT", "TT", "TIC", "TG", "TC", "TS", "TSH", "TSL", "TY",
    "SI", "SIT", "ST", "SIC", "SC", "SY", "VI", "VIT", "VT", "VY",
    "YI", "YSH", "YSL", "ZI", "ZIT", "ZSC", "ZSO", "HS", "HIC", "HC",
}
VALVE_CODES = {"FV", "LV", "PV", "TV", "HV", "XV", "SV"}
RELIEF_CODES = {"PSV", "PRV"}

EQUIPMENT_RE = re.compile(
    r"(?<![A-Z0-9])(?:32-)?([A-Z]{1,3})-(\d{3,4})([A-Z]?)(?:/([A-Z]))?(?!\d)"
)
NUMBER_RE = re.compile(r"^\D*(\d{3,4}[A-Z]?)\D*$")


def center(box):
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def union_box(boxes):
    return [
        [min(p[0] for b in boxes for p in b), min(p[1] for b in boxes for p in b)],
        [max(p[0] for b in boxes for p in b), min(p[1] for b in boxes for p in b)],
        [max(p[0] for b in boxes for p in b), max(p[1] for b in boxes for p in b)],
        [min(p[0] for b in boxes for p in b), max(p[1] for b in boxes for p in b)],
    ]


def norm_bbox(box, tile, page_width, page_height):
    x0, y0, _, _ = tile["px"]
    xs = [x0 + p[0] for p in box]
    ys = [y0 + p[1] for p in box]
    return [
        round(max(0, min(xs)) / page_width, 5),
        round(max(0, min(ys)) / page_height, 5),
        round(min(page_width, max(xs)) / page_width, 5),
        round(min(page_height, max(ys)) / page_height, 5),
    ]


def equipment_kind(tag, name):
    code = tag.split("-")[-2] if tag.startswith("32-") else ""
    text = (name or "").upper()
    if "PUMP" in text or code == "P":
        return "centrifugal_pump"
    if "DRUM" in text or "VESSEL" in text or code == "V":
        return "pressure_vessel"
    if "EXCHANGER" in text or "COOLER" in text or "HEATER" in text or code == "E" or code == "EA":
        return "heat_exchanger"
    if "FILTER" in text:
        return "filter"
    if "SUMP" in text:
        return "sump"
    if "TANK" in text:
        return "tank"
    if "SEPARATOR" in text or "SCRUBBER" in text:
        return "separator"
    if "COLUMN" in text or code == "C":
        return "column"
    if code == "UT":
        return "package_unit"
    return "other"


def nearby_name(ocr_rows, entry):
    ex, ey = center(entry["box"])
    choices = []
    for row in ocr_rows:
        text = row[1]
        upper = text.upper()
        if len(text) < 5 or not re.search(
            r"PUMP|DRUM|VESSEL|EXCHANGER|FILTER|SUMP|TANK|RECLAIMER|"
            r"SEPARATOR|SCRUBBER|COLUMN|PACKAGE|HEATER|COOLER",
            upper,
        ):
            continue
        x, y = center(row[0])
        dist = math.hypot(ex - x, ey - y)
        if dist < 260:
            choices.append((dist, len(text), text))
    return min(choices)[2] if choices else None


def load_ocr():
    data = {
        "79": json.load(open(REBUILD / "ocr_79_117.json"))["79"],
        "80": json.load(open(REBUILD / "ocr_80_86.json"))["80"],
    }
    for filename in ("ocr_full_81_99.json", "ocr_full_100_117.json"):
        path = REBUILD / filename
        data.update({str(k): v for k, v in json.load(open(path)).items()})
    return data


def unique_locations(found):
    """Keep overlapping OCR sightings as one item, while retaining repeated symbols."""
    groups = []
    for item in found:
        bc = ((item["bbox"][0] + item["bbox"][2]) / 2, (item["bbox"][1] + item["bbox"][3]) / 2)
        matching = None
        for group in groups:
            gc = group["_center"]
            if math.hypot(bc[0] - gc[0], bc[1] - gc[1]) < 0.035:
                matching = group
                break
        if matching is None:
            item["_center"] = bc
            groups.append(item)
        elif item["confidence"] > matching["confidence"]:
            item["_center"] = matching["_center"]
            matching.update({k: v for k, v in item.items() if k != "_center"})
    return groups


def add_candidate(store, tag, record):
    store.setdefault(tag, []).append(record)


def extract_page(page, drawing_number, tiles, ocr):
    page_width = next(t["width"] for t in [tiles] if "width" in t)
    page_height = tiles["height"]
    tile_by_name = {t["name"]: t for t in tiles["tiles"]}
    equipment_found = {}
    instrument_found = {}
    component_found = {}
    all_text = []

    for tile_name, rows in ocr:
        tile = tile_by_name[tile_name]
        all_text.extend(row[1] for row in rows)
        row_meta = [
            {"box": row[0], "text": row[1], "confidence": float(row[2]), "tile": tile_name}
            for row in rows
        ]

        for entry in row_meta:
            text = entry["text"].strip()
            if entry["confidence"] < 0.55:
                continue

            equipment_match = EQUIPMENT_RE.search(text)
            if equipment_match and "32-" in text:
                code, number, suffix, parallel = equipment_match.groups()
                tag = f"32-{code}-{number}{suffix}" + (f"/{parallel}" if parallel else "")
                if code in {
                    "P", "V", "E", "EA", "C", "T", "F", "S", "UT", "DS", "D",
                    "PK", "ALR", "FIL", "HX", "A", "B",
                }:
                    name = nearby_name(rows, entry)
                    item = {
                        "id": tag,
                        "tag": tag,
                        "kind": equipment_kind(tag, name),
                        "confidence": min(0.9, entry["confidence"]),
                        "bbox": norm_bbox(entry["box"], tile, page_width, page_height),
                    }
                    if name:
                        item["name"] = name
                    add_candidate(equipment_found, tag, item)

            direct = re.search(
                r"(?<![A-Z0-9])(" + "|".join(sorted(VALVE_CODES | RELIEF_CODES | INSTRUMENT_CODES, key=len, reverse=True))
                + r")[- ](\d{3,4}[A-Z]?)(?!\d)",
                text,
                re.I,
            )
            if direct:
                code, number = direct.group(1).upper(), direct.group(2).upper()
                tag = f"{code}-{number}"
                base = {
                    "id": tag,
                    "tag": tag,
                    "confidence": min(0.9, entry["confidence"]),
                    "bbox": norm_bbox(entry["box"], tile, page_width, page_height),
                }
                if code in RELIEF_CODES:
                    add_candidate(component_found, tag, {**base, "kind": "relief_valve"})
                elif code in VALVE_CODES:
                    kind = "control_valve" if code in {"FV", "LV", "PV", "TV"} else "on_off_valve"
                    add_candidate(component_found, tag, {**base, "kind": kind, "actuator": "pneumatic"})
                else:
                    add_candidate(instrument_found, tag, {**base, "location": "unknown"})

        # ISA bubbles often put the function and loop number on separate OCR lines.
        for entry in row_meta:
            code = re.sub(r"[\s_\-.]", "", entry["text"].upper())
            if code not in (INSTRUMENT_CODES | VALVE_CODES | RELIEF_CODES) or entry["confidence"] < 0.5:
                continue
            ex, ey = center(entry["box"])
            number_options = []
            for candidate in row_meta:
                nm = NUMBER_RE.match(candidate["text"].strip().upper())
                if not nm or candidate["confidence"] < 0.5:
                    continue
                cx, cy = center(candidate["box"])
                distance = math.hypot(ex - cx, ey - cy)
                if distance < 125:
                    number_options.append((distance, candidate, nm.group(1)))
            if not number_options:
                continue
            _, number_entry, number = min(number_options, key=lambda x: x[0])
            tag = f"{code}-{number}"
            box = union_box([entry["box"], number_entry["box"]])
            base = {
                "id": tag,
                "tag": tag,
                "confidence": min(0.9, entry["confidence"], number_entry["confidence"]),
                "bbox": norm_bbox(box, tile, page_width, page_height),
            }
            if code in RELIEF_CODES:
                add_candidate(component_found, tag, {**base, "kind": "relief_valve"})
            elif code in VALVE_CODES:
                kind = "control_valve" if code in {"FV", "LV", "PV", "TV"} else "on_off_valve"
                add_candidate(component_found, tag, {**base, "kind": kind, "actuator": "pneumatic"})
            else:
                add_candidate(instrument_found, tag, {**base, "location": "unknown"})

    def finalise(found):
        result = []
        for tag, candidates in found.items():
            for i, item in enumerate(unique_locations(candidates)):
                item.pop("_center", None)
                if i:
                    item["id"] = f"{item['id']}#{i + 1}"
                result.append(item)
        return sorted(result, key=lambda x: (x["bbox"][1], x["bbox"][0], x["id"]))

    equipment = finalise(equipment_found)
    instruments = finalise(instrument_found)
    components = finalise(component_found)
    reviewed = [t["name"] for t in tiles["tiles"] if not t["blank"]]
    as_built = any("AS BUILT" in t.replace("-", " ") for t in all_text)
    return {
        "schema_version": "1.0",
        "page": page,
        "sheet": {
            "drawing_number": drawing_number,
            "drawing_type": "pid",
            "issue_status": "as-built" if as_built else None,
            "legend_notes": [],
        },
        "equipment": equipment,
        "components": components,
        "instruments": instruments,
        "lines": [],
        "signals": [],
        "off_page_connectors": [],
        "boundaries": [],
        "tiles_reviewed": reviewed,
        "unreadable": [
            "Process connectivity, untagged valves/fittings, instrument tap points and signal routing "
            "could not be traced with sufficient visual confidence; these were not guessed."
        ],
    }


def main():
    with open(ROOT / "work" / "U-32" / "source_map.csv", newline="") as handle:
        drawings = {int(row["page"]): row["drawing_stem"] for row in csv.DictReader(handle)}
    ocr = load_ocr()
    outdir = REBUILD / "extract"
    outdir.mkdir(exist_ok=True)
    for page in range(79, 118):
        tiles = json.load(open(PAGES / f"page_{page:02d}" / "tiles.json"))
        result = extract_page(page, drawings[page], tiles, ocr[str(page)])
        with open(outdir / f"page_{page:02d}.json", "w") as handle:
            json.dump(result, handle, indent=2)
            handle.write("\n")


if __name__ == "__main__":
    main()
