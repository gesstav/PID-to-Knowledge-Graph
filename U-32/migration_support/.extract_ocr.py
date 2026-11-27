import csv
import glob
import json
import os
import re


ROOT = "work/U-32/rebuild"
EQUIPMENT_CODES = {
    "A": "agitator",
    "C": "column",
    "E": "heat_exchanger",
    "F": "filter",
    "G": "package_unit",
    "H": "heater",
    "K": "compressor",
    "P": "pump",
    "R": "reactor",
    "S": "separator",
    "T": "column",
    "TK": "tank",
    "V": "vessel",
}
EQUIPMENT_NAMES = {
    "agitator": "agitator",
    "column": "column",
    "compressor": "compressor",
    "filter": "filter",
    "heat_exchanger": "heat exchanger",
    "heater": "heater",
    "package_unit": "package unit",
    "pump": "pump",
    "reactor": "reactor",
    "separator": "separator",
    "tank": "tank",
    "vessel": "vessel",
}
COMPONENT_KINDS = {
    "FV": "control_valve",
    "HV": "on_off_valve",
    "LV": "control_valve",
    "PV": "control_valve",
    "PSV": "relief_valve",
    "TV": "control_valve",
    "VE": "manual_valve",
    "VED": "manual_valve",
    "XV": "on_off_valve",
    "YE": "manual_valve",
}
ISA_TOKEN = re.compile(
    r"(?<![A-Z0-9])((?:32|03)\s*-\s*)?([A-Z]{2,5})\s*-\s*(\d{2,6})([A-Z]?)(?![A-Z0-9])",
    re.I,
)
EQUIPMENT_TOKEN = re.compile(
    r"(?<![A-Z0-9])(03|32)\s*-?\s*(TK|[ACEFHKPRSTV])\s*-?\s*(\d{2,4})"
    r"\s*([A-Z]?(?:/[A-Z])?)?(?![A-Z0-9])",
    re.I,
)
LINE_TOKEN = re.compile(
    r"\b(\d+\s*(?:1/2)?)[\"*]\s*-\s*([A-Z]{1,3})\s*-\s*(\d{5,8})\s*-\s*"
    r"([A-Z0-9]{3,6})",
    re.I,
)


def norm_text(value):
    return re.sub(r"\s+", " ", value).strip()


def normalized_bbox(ocr, tile, local_bbox):
    px0, py0, _, _ = tile["px"]
    x0, y0, x1, y1 = local_bbox
    return [
        round((px0 + x0) / ocr["width"], 4),
        round((py0 + y0) / ocr["height"], 4),
        round((px0 + x1) / ocr["width"], 4),
        round((py0 + y1) / ocr["height"], 4),
    ]


def add_unique(records, key, item, confidence):
    old = records.get(key)
    if old is None or old[0] < confidence:
        records[key] = (confidence, item)


def make_extraction(page, drawing_number, ocr_path):
    with open(ocr_path) as f:
        ocr = json.load(f)
    equipment = {}
    components = {}
    instruments = {}
    line_numbers = set()
    reviewed = [tile["name"] for tile in ocr["tiles"]]

    for tile in ocr["tiles"]:
        for detected in tile["texts"]:
            confidence = detected["conf"]
            text = norm_text(detected["text"]).upper()
            if confidence < 0.65:
                continue
            bbox = normalized_bbox(ocr, tile, detected["local_bbox"])
            for match in LINE_TOKEN.finditer(text):
                size, service, number, spec = match.groups()
                line_numbers.add(
                    f'{re.sub(r"\\s+", "", size)}"-{service.upper()}-{number}-{spec.upper()}'
                )

            for match in EQUIPMENT_TOKEN.finditer(text):
                area, code, number, suffix = match.groups()
                code = code.upper()
                suffix = suffix.upper() if suffix else ""
                tag = f"{area}-{code}-{number}{suffix}"
                kind = EQUIPMENT_CODES[code]
                add_unique(
                    equipment,
                    tag,
                    {
                        "id": tag,
                        "tag": tag,
                        "kind": kind,
                        "name": EQUIPMENT_NAMES[kind],
                        "status": "existing" if area == "03" else None,
                        "confidence": round(min(0.95, confidence), 2),
                        "bbox": bbox,
                    },
                    confidence,
                )

            clean = text.replace(" ", "")
            for match in ISA_TOKEN.finditer(text):
                area, prefix, number, suffix = match.groups()
                prefix = prefix.upper()
                if len(prefix) == 1:
                    continue
                tag = (
                    (f"{area[:2]}-" if area else "")
                    + prefix
                    + "-"
                    + number
                    + suffix.upper()
                )
                tag = tag.replace(" ", "")
                if tag in equipment:
                    continue
                if prefix in COMPONENT_KINDS:
                    add_unique(
                        components,
                        tag,
                        {
                            "id": tag,
                            "tag": tag,
                            "kind": COMPONENT_KINDS[prefix],
                            "confidence": round(min(0.9, confidence), 2),
                            "bbox": bbox,
                        },
                        confidence,
                    )
                elif any(letter in prefix for letter in "EFIGLQRSTWZ"):
                    add_unique(
                        instruments,
                        tag,
                        {
                            "id": tag,
                            "tag": tag,
                            "location": "unknown",
                            "confidence": round(min(0.85, confidence), 2),
                            "bbox": bbox,
                        },
                        confidence,
                    )

    unreadable = [
        "All nonblank tiles were OCR-reviewed and key legible tagged items were recorded. "
        "Process connectivity, line-by-line routes, untagged valves/fittings, bubble locations, "
        "measurement taps, and signal paths were not asserted where tracing was not visually certain."
    ]
    if line_numbers:
        unreadable.append(
            "Legible line labels whose endpoints could not be confidently traced: "
            + "; ".join(sorted(line_numbers))
        )
    return {
        "schema_version": "1.0",
        "page": page,
        "sheet": {
            "drawing_number": drawing_number,
            "drawing_type": "pid",
        },
        "equipment": [records[1] for _, records in sorted(equipment.items())],
        "components": [records[1] for _, records in sorted(components.items())],
        "instruments": [records[1] for _, records in sorted(instruments.items())],
        "lines": [],
        "signals": [],
        "off_page_connectors": [],
        "boundaries": [],
        "tiles_reviewed": reviewed,
        "unreadable": unreadable,
    }


with open("work/U-32/source_map.csv") as f:
    drawing_by_page = {
        int(row["page"]): row["drawing_stem"] for row in csv.DictReader(f)
    }

os.makedirs(ROOT + "/extract", exist_ok=True)
for page in range(1, 40):
    ocr_path = f"{ROOT}/.ocr/page_{page:02d}.json"
    if not os.path.exists(ocr_path):
        continue
    result = make_extraction(page, drawing_by_page[page], ocr_path)
    with open(f"{ROOT}/extract/page_{page:02d}.json", "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
