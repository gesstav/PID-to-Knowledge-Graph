#!/usr/bin/env python3
"""Restart-safe deterministic U-32 P&ID page extraction.

This tool creates source-backed candidates, not engineering-approved topology.
It intentionally never calls the frozen gate with fabricated native evidence.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[4]
BULK = Path(__file__).resolve().parent
CONFIG_PATH = BULK / "config.json"
AUTO_STATE = "AUTO_PROCESSED_REVIEW_REQUIRED"
NOT_PROCESSED = "NOT_PROCESSED"
STATES = {
    "FULLY_REVIEWED",
    "AUTO_PROCESSED_HIGH_CONFIDENCE",
    AUTO_STATE,
    "PARTIAL",
    "UNRESOLVED",
    "NOT_PROCESSED",
}
EQUIPMENT_RE = re.compile(
    r"\b\d{1,2}[- ](?:K|P|E|V|TK|F|PK|M|C|D|T)-\d{2,4}[A-Z]?(?:\s*/\s*[A-Z])?\b",
    re.I,
)
INSTRUMENT_RE = re.compile(r"\b(?:[A-Z]{1,5})[- ]?\d{2,4}[A-Z]?\b", re.I)
LINE_RE = re.compile(
    r"\b(?:\d{1,3}(?:/\d{1,3})?)[ ]*(?:IN|\"|”)?[- ]"
    r"(?:PG|PL|PW|CH|CS|CR|CD|BD|D|N|PZ|ST|IA|CW|LS|FG|FO|FL|"
    r"MP|HP|LP|SW|FW|VC|VE|VT|TI|GI|HC|UT)[- ]\d{5,7}[- ]"
    r"[A-Z0-9]{3,5}\b",
    re.I,
)
DRAWING_RE = re.compile(r"\b(?:\d{3}-\d{2}-\d{2}-\d{3}(?:-\d{2})?|01990-\d{2}-\d{2}-\d{3})\b")
OFFPAGE_RE = re.compile(r"\b\d{2}-\d{2}-\d{3}(?:\s+\d/\d)?\b")


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    tmp.write_text(text, encoding="utf-8")
    check = json.loads(tmp.read_text(encoding="utf-8"))
    if check != value:
        raise RuntimeError(f"JSON readback mismatch for {path}")
    os.replace(tmp, path)
    if json.loads(path.read_text(encoding="utf-8")) != value:
        raise RuntimeError(f"post-rename JSON readback mismatch for {path}")


def atomic_bytes(path: Path, value: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(value)
    os.replace(tmp, path)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve(root: Path, path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else root / p


def read_sources(root: Path, config: dict[str, Any]) -> list[dict[str, str]]:
    with resolve(root, config["source_map"]).open(newline="", encoding="utf-8") as f:
        records = [
            row
            for row in csv.DictReader(f)
            if row.get("category") in {"pids-process", "pids-utilities"}
        ]
    seen_pages: set[int] = set()
    for row in records:
        row["page"] = str(int(row["page"]))
        row["pdf_page"] = str(int(row["pdf_page"]))
        page = int(row["page"])
        if page in seen_pages:
            raise ValueError(f"duplicate P&ID page {page} in source map")
        seen_pages.add(page)
        expected_category = row["category"]
        if expected_category not in Path(row["source_pdf"]).parts:
            raise ValueError(f"non-P&ID source mapped to page {page}: {row['source_pdf']}")
        if "u-34" in row["source_pdf"].lower():
            raise ValueError(f"out-of-scope U-34 source mapped to page {page}: {row['source_pdf']}")
    return sorted(records, key=lambda x: int(x["page"]))


def parse_page_spec(spec: str) -> set[int]:
    result: set[int] = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = map(int, part.split("-", 1))
            result.update(range(a, b + 1))
        else:
            result.add(int(part))
    return result


def normalized_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_entities(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract tag/line candidates while preserving OCR confidence and source coordinates."""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    patterns = (
        ("equipment", EQUIPMENT_RE),
        ("line_number", LINE_RE),
        ("drawing_reference", DRAWING_RE),
        ("instrument_or_component_tag", INSTRUMENT_RE),
        ("off_page_reference", OFFPAGE_RE),
    )
    for run in runs:
        text = normalized_text(str(run.get("text", "")))
        if not text:
            continue
        confidence = float(run.get("conf", run.get("confidence", 1.0 if run.get("source") == "text_layer" else 0)))
        bbox = run.get("bbox")
        for kind, pattern in patterns:
            for match in pattern.finditer(text):
                tag = normalized_text(match.group(0)).upper()
                key = (kind, tag)
                item = {
                    "kind": kind,
                    "text": tag,
                    "confidence": round(confidence, 4),
                    "evidence_method": run.get("source", "unknown"),
                    "bbox_norm": bbox,
                    "geometry_status": "APPROXIMATE",
                    "tiles": run.get("tiles", []),
                }
                item["occurrences"] = [{"bbox_norm": bbox, "tile": run.get("tile"),
                                        "evidence_method": run.get("source", "unknown")}]
                previous = found.get(key)
                if previous is None:
                    found[key] = item
                else:
                    previous["occurrences"].extend(item["occurrences"])
                    if item["confidence"] > previous["confidence"]:
                        previous["confidence"] = item["confidence"]
                        previous["bbox_norm"] = bbox
    return sorted(found.values(), key=lambda x: (x["kind"], x["text"], -x["confidence"]))


def source_text_candidates(text_runs: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    title_candidates: dict[tuple[str, str, str], dict[str, Any]] = {}
    sections, services, boundaries, notes_interlocks = [], [], [], []
    for run in text_runs:
        text = str(run.get("text", ""))
        method = run.get("evidence_method", run.get("source", "unknown"))
        confidence = round(float(run.get("confidence", run.get("conf", 0.0))), 4)
        candidate = {
            **run,
            "confidence": confidence,
            "evidence_method": method,
            "bbox_norm": run.get("bbox"),
            "tile": run.get("tile"),
        }
        for match in DRAWING_RE.finditer(text):
            titled = {**candidate, "text": match.group(0), "status": "CANDIDATE"}
            key = (titled["text"], str(titled["bbox_norm"]), str(titled["tile"]))
            title_candidates[key] = titled
        if re.search(r"\b(?:UNIT|SECTION|AREA|SUBSECTION)\b", text, re.I):
            sections.append(candidate)
        if re.search(r"\b(?:COOLING WATER|STEAM|NITROGEN|AIR|GAS|OIL|AMINE|SOUR WATER|CONDENSATE|FLARE|SEWER)\b", text, re.I):
            services.append(candidate)
        if re.search(r"\b(?:BATTERY LIMIT|UNIT BOUNDARY|PLOT LIMIT|TIE[- ]IN|OFF[- ]PLOT|FROM|TO)\b", text, re.I):
            boundaries.append(candidate)
        if re.search(r"\b(?:NOTE|INTERLOCK|TRIP|SHUTDOWN|CAUSE AND EFFECT|C&E)\b", text, re.I):
            notes_interlocks.append(candidate)
    return {
        "title_block_candidates": list(title_candidates.values()),
        "section_subsection_candidates": sections,
        "service_legend_candidates": services,
        "boundary_service_candidates": boundaries,
        "notes_interlock_candidates": notes_interlocks,
        "flow_arrow_candidates": [],
    }


def upgrade_page_record(page: dict[str, Any]) -> dict[str, Any]:
    extraction = page.setdefault("extraction", {})
    text_runs = extraction.get("text_runs", [])
    extraction.update(source_text_candidates(text_runs))
    issues = page.setdefault("review_issues", [])
    known_duplicates = {item.get("candidate") for item in issues if item.get("type") == "duplicate_tag"}
    for entity in extraction.get("entities", []):
        if len(entity.get("occurrences", [])) > 1 and entity["text"] not in known_duplicates:
            issues.append({
                "type": "duplicate_tag",
                "candidate": entity["text"],
                "occurrences": entity["occurrences"],
                "confidence": entity["confidence"],
            })
    if extraction.get("unreadable_text_run_count", 0) and not any(
        item.get("type") == "unreadable_text" for item in issues
    ):
        issues.append({
            "type": "unreadable_text",
            "count": extraction["unreadable_text_run_count"],
            "detail": "Some source text runs were not readable or had invalid coordinates.",
        })
    if page.get("topology", {}).get("route_candidates") and not any(
        item.get("type") == "unclear_arrow_direction" for item in issues
    ):
        issues.append({
            "type": "unclear_arrow_direction",
            "detail": "Arrowheads and source direction are not established by OCR line-label or coarse geometry candidates.",
            "confidence": 0.0,
        })
    return page


def classify_line(text: str) -> str:
    value = text.upper()
    if re.search(r"\b(?:CONTROL|SIGNAL|IS-201|XS[- ]?\d+)\b", value):
        return "signal_or_control_hint"
    if re.search(r"\b(?:PG|PL|PW|CH|PZ|BD|D|N|CS|CR|CD)-", value):
        return "process_or_utility_line_hint"
    return "unclassified_line_hint"


def topology_candidates(entities: list[dict[str, Any]], page: int, drawing: str) -> list[dict[str, Any]]:
    """Make route hypotheses from line-label evidence; do not infer endpoint connectivity."""
    candidates = []
    for i, entity in enumerate((x for x in entities if x["kind"] == "line_number"), 1):
        candidates.append({
            "id": f"P{page}-AUTO-RT-{i:04d}",
            "page": page,
            "drawing_number": drawing,
            "line_identifier_candidate": entity["text"],
            "line_class_hint": classify_line(entity["text"]),
            "source": {"page": page, "tile": entity["tiles"], "bbox_norm": entity["bbox_norm"],
                       "source_pdf_drawing": drawing, "evidence_method": entity["evidence_method"]},
            "confidence": entity["confidence"],
            "from": None,
            "to": None,
            "semantic_edge_candidate": None,
            "classification": "REVIEW_REQUIRED",
            "blockers": ["No deterministic symbol-to-line endpoint binding or continuity proof."],
            "gate_admitted": False,
        })
    return candidates


def geometry_hints(image_path: Path) -> dict[str, Any]:
    """Return coarse line-run hints, explicitly approximate and never semantic edges."""
    try:
        import cv2
        import numpy as np

        image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
        if image is None:
            return {"status": "UNAVAILABLE", "reason": "render not readable"}
        h, w = image.shape
        # Work on an overview-scale copy; this is deliberately not native metrology.
        scale = min(1.0, 1800 / max(h, w))
        if scale < 1:
            image = cv2.resize(image, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
        hh, ww = image.shape
        mask = cv2.threshold(image, 150, 255, cv2.THRESH_BINARY_INV)[1]
        found = []
        for orientation, kernel in (
            ("horizontal", cv2.getStructuringElement(cv2.MORPH_RECT, (45, 1))),
            ("vertical", cv2.getStructuringElement(cv2.MORPH_RECT, (1, 45))),
        ):
            line_mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            count, labels, stats, _ = cv2.connectedComponentsWithStats(line_mask, 8)
            for x, y, bw, bh, area in stats[1:]:
                length = bw if orientation == "horizontal" else bh
                if length < 70 or area < 90:
                    continue
                # Exclude drawing-frame and page-grid artifacts near the outer edge.
                if x < ww * 0.025 or y < hh * 0.025 or x + bw > ww * 0.975 or y + bh > hh * 0.975:
                    continue
                found.append({
                    "orientation": orientation,
                    "bbox_norm": [round(x / ww, 5), round(y / hh, 5), round((x + bw) / ww, 5), round((y + bh) / hh, 5)],
                    "approx_length_px": int(length),
                    "evidence_method": "overview-scale binary morphology; coarse line-run hint",
                    "confidence": 0.3,
                    "classification": "UNRESOLVED_ROUTE_GEOMETRY_HINT",
                    "gate_admitted": False,
                })
        return {"status": "COARSE_CANDIDATES_ONLY", "scale_from_render": round(scale, 6), "hints": found}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": f"geometry hint extraction failed: {type(exc).__name__}: {exc}"}


def run_command(args: list[str], timeout: int = 600) -> None:
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {' '.join(args)}\n{result.stderr[-2000:]}")


def retain_overview(
    root: Path,
    config: dict[str, Any],
    row: dict[str, str],
    overview_path: Path,
    tiles_path: Path,
    pdf_hash: str,
) -> dict[str, Any]:
    overview_png = overview_path.read_bytes()
    tile_bytes = tiles_path.read_bytes()
    overview_dir = resolve(root, config.get("overview_dir", f"{config['output_dir']}/evidence/overview"))
    image_path = overview_dir / f"page_{int(row['page']):03d}.jpg"
    from PIL import Image

    with Image.open(io.BytesIO(overview_png)) as image:
        width, height = image.size
        compressed = io.BytesIO()
        image.convert("RGB").save(compressed, format="JPEG", quality=82, optimize=True)
    overview_bytes = compressed.getvalue()
    atomic_bytes(image_path, overview_bytes)
    tile_manifest = json.loads(tile_bytes)
    metadata = {
        "page": int(row["page"]),
        "drawing_number": row["drawing_stem"],
        "source_pdf": row["source_pdf"],
        "pdf_page": int(row["pdf_page"]),
        "source_pdf_sha256": pdf_hash,
        "overview_path": image_path.relative_to(root).as_posix(),
        "overview_sha256": hashlib.sha256(overview_bytes).hexdigest(),
        "overview_format": "JPEG quality 82",
        "overview_bytes": len(overview_bytes),
        "overview_width_px": width,
        "overview_height_px": height,
        "tile_manifest_sha256": hashlib.sha256(tile_bytes).hexdigest(),
        "tile_manifest": tile_manifest,
        "retained": True,
        "disposable_tile_crops_retained": False,
    }
    atomic_json(overview_dir / f"page_{int(row['page']):03d}.json", metadata)
    return metadata


def _render_and_retain_overview(
    root: Path, config: dict[str, Any], row: dict[str, str], pdf: Path, pdf_hash: str
) -> dict[str, Any]:
    temp_root = resolve(root, config["render_temp_dir"])
    temp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"p{int(row['page']):03d}_overview_", dir=temp_root) as td:
        work = Path(td)
        scripts = root / "skills/pid-to-kg/scripts"
        pdf_page = int(row["pdf_page"])
        render_cfg = config["render"]
        run_command(
            [
                sys.executable,
                str(scripts / "probe_pdf.py"),
                str(pdf),
                "--work",
                str(work),
                "--plant-name",
                "U-32",
                "--plant-id",
                "u-32",
                "--pages",
                str(pdf_page),
            ]
        )
        run_command(
            [
                sys.executable,
                str(scripts / "render_pages.py"),
                str(work),
                "--pages",
                str(pdf_page),
                "--rotation",
                str(render_cfg.get("rotation", 0)),
                "--long-edge",
                str(render_cfg["long_edge"]),
                "--tile",
                str(render_cfg["tile"]),
                "--overlap",
                str(render_cfg["overlap"]),
            ]
        )
        page_dir = work / "pages" / f"page_{pdf_page:02d}"
        return retain_overview(
            root,
            config,
            row,
            page_dir / "overview.png",
            page_dir / "tiles.json",
            pdf_hash,
        )


def render_overview_for_existing(
    root: Path, config: dict[str, Any], row: dict[str, str], pdf: Path, pdf_hash: str
) -> dict[str, Any]:
    """Retain a small overview for a valid previous page output without re-running OCR."""
    overview_dir = resolve(root, config.get("overview_dir", f"{config['output_dir']}/evidence/overview"))
    image_path = overview_dir / f"page_{int(row['page']):03d}.jpg"
    metadata_path = overview_dir / f"page_{int(row['page']):03d}.json"
    if image_path.exists() and metadata_path.exists():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            metadata = {}
        if (metadata.get("source_pdf_sha256") == pdf_hash
                and metadata.get("overview_sha256") == sha256(image_path)):
            return metadata
    return _render_and_retain_overview(root, config, row, pdf, pdf_hash)


def extract_page(root: Path, config: dict[str, Any], row: dict[str, str], pdf: Path) -> dict[str, Any]:
    page, pdf_page = int(row["page"]), int(row["pdf_page"])
    pdf_hash = sha256(pdf)
    render_cfg = config["render"]
    temp_root = resolve(root, config["render_temp_dir"])
    temp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"p{page:03d}_", dir=temp_root) as td:
        work = Path(td)
        scripts = root / "skills/pid-to-kg/scripts"
        run_command([sys.executable, str(scripts / "probe_pdf.py"), str(pdf), "--work", str(work),
                     "--plant-name", "U-32", "--plant-id", "u-32", "--pages", str(pdf_page)])
        run_command([sys.executable, str(scripts / "render_pages.py"), str(work), "--pages", str(pdf_page),
                     "--rotation", str(render_cfg.get("rotation", 0)), "--long-edge", str(render_cfg["long_edge"]),
                     "--tile", str(render_cfg["tile"]), "--overlap", str(render_cfg["overlap"])])
        run_command([sys.executable, str(scripts / "make_hints.py"), str(work), "--pages", str(pdf_page), "--no-ocr"])
        page_dir = work / "pages" / f"page_{pdf_page:02d}"
        manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
        hints_file = work / "hints" / f"page_{pdf_page:02d}.json"
        hints = json.loads(hints_file.read_text(encoding="utf-8")) if hints_file.exists() else {
            "source": "none", "runs": [], "tag_candidates": []
        }
        tiles = json.loads((page_dir / "tiles.json").read_text(encoding="utf-8"))
        probe = manifest["pages"][pdf_page - 1]
        text_runs = hints.get("runs", [])
        min_conf = float(config.get("ocr", {}).get("minimum_confidence", 0.35))
        usable_text = []
        unreadable_text_runs = 0
        unreadable_text_evidence = []
        for run in text_runs:
            txt = str(run.get("text", ""))
            bbox = run.get("bbox")
            confidence = float(run.get("conf", 1.0 if run.get("source") == "text_layer" else 0))
            ascii_ratio = sum(ch.isascii() and ch.isprintable() for ch in txt) / max(1, len(txt))
            bbox_valid = isinstance(bbox, list) and len(bbox) == 4 and 0 <= bbox[0] < bbox[2] <= 1 and 0 <= bbox[1] < bbox[3] <= 1
            if not txt or confidence < min_conf or not bbox_valid or ascii_ratio < 0.65:
                unreadable_text_runs += bool(txt)
                if txt and len(unreadable_text_evidence) < 200:
                    unreadable_text_evidence.append({
                        "text_sample": txt[:80],
                        "confidence": round(confidence, 4),
                        "evidence_method": run.get("source", "text_layer"),
                        "bbox_norm": bbox,
                        "tile": run.get("tile"),
                    })
                continue
            usable_text.append(dict(run, confidence=round(confidence, 4), evidence_method="text_layer"))
        text_runs = usable_text
        ocr_used = False
        if config.get("ocr", {}).get("enabled", True):
            # Use OCR on every nonblank deterministic tile. The engine is cached
            # by pidkg.ocr for the entire bulk-run process.
            sys.path.insert(0, str(scripts))
            from pidkg import ocr
            from PIL import Image

            ocr_runs = []
            low_confidence_ocr = []
            for tile in tiles["tiles"]:
                if tile.get("blank"):
                    continue
                tile_path = page_dir / "tiles" / f"{tile['name']}.png"
                with Image.open(tile_path) as image:
                    tile_runs = ocr.ocr_image(image)
                for run in tile_runs:
                    if not run.get("text"):
                        continue
                    run["bbox"] = ocr.to_norm(run["bbox"], tile["px"], tiles["width"], tiles["height"])
                    run["source"] = "ocr"
                    run["tile"] = tile["name"]
                    if run["conf"] < min_conf:
                        low_confidence_ocr.append({"text": run["text"], "confidence": round(run["conf"], 4),
                                                   "bbox_norm": run["bbox"], "tile": tile["name"]})
                    else:
                        ocr_runs.append(run)
            text_runs.extend(ocr.dedupe_runs(ocr_runs))
            ocr_used = True
        entities = extract_entities(text_runs)
        for entity in entities:
            if entity["bbox_norm"]:
                cx = (entity["bbox_norm"][0] + entity["bbox_norm"][2]) / 2
                cy = (entity["bbox_norm"][1] + entity["bbox_norm"][3]) / 2
                entity["tiles"] = [t["name"] for t in tiles["tiles"] if
                                   t["norm"][0] <= cx <= t["norm"][2] and t["norm"][1] <= cy <= t["norm"][3]]
        line_candidates = topology_candidates(entities, page, row["drawing_stem"])
        geom = geometry_hints(page_dir / "overview.png")
        geometry_candidates = geom.pop("hints", [])
        overview_evidence = retain_overview(root, config, row, page_dir / "overview.png",
                                            page_dir / "tiles.json", pdf_hash)
        text_candidates = source_text_candidates(text_runs)
        return {
            "schema_version": "u32-bulk-page-v1",
            "page": page,
            "page_state": AUTO_STATE,
            "category": row["category"],
            "drawing_number": row["drawing_stem"],
            "source": {"source_pdf": row["source_pdf"], "pdf_page": pdf_page, "pdf_sha256": pdf_hash},
            "extraction": {
                "page_class": probe["page_class"],
                "text_chars_probe": probe.get("text_chars", 0),
                "path_objects_probe": probe.get("path_objects", 0),
                "text_source": "+".join(x for x, yes in (("text_layer", bool(usable_text)), ("ocr", ocr_used)) if yes) or "none",
                "text_runs": text_runs,
                "unreadable_text_run_count": unreadable_text_runs,
                "unreadable_text_evidence": unreadable_text_evidence,
                "entities": entities,
                **text_candidates,
                "off_page_reference_candidates": [x for x in entities if x["kind"] == "off_page_reference"],
            },
            "render": {
                "rotation": tiles.get("rotation", 0),
                "coordinate_transform": {
                    "space": "render_px",
                    "width_px": tiles["width"],
                    "height_px": tiles["height"],
                    "bbox_norm_maps_to_px": "[x0*width, y0*height, x1*width, y1*height]",
                },
                "tile_size_px": tiles["tile"],
                "overlap_px": tiles["overlap"],
                "tiles": [{k: t[k] for k in ("name", "row", "col", "px", "norm", "blank") if k in t} for t in tiles["tiles"]],
                "all_nonblank_tiles_processed_by_OCR": ocr_used,
                "ocr_status": "COMPLETED" if ocr_used else "NOT_RUN",
                "overview_evidence": overview_evidence,
            },
            "topology": {
                "route_candidates": line_candidates,
                "geometric_line_hints": geometry_candidates,
                "geometry_method": geom,
                "semantic_edges": [],
                "note": "No endpoint binding or route continuity is asserted by OCR/geometric hints; no edge is admitted.",
            },
            "review_issues": (
                [{"type": "duplicate_tag", "candidate": x["text"], "occurrences": x["occurrences"],
                  "confidence": x["confidence"]} for x in entities if len(x.get("occurrences", [])) > 1]
                + [{"type": "unreadable_line_number", **x} for x in low_confidence_ocr
                   if re.search(r"\d{4,}|PG|PL|PW|CH|CS|CR|BD", x["text"], re.I)][:40]
                + ([{"type": "unreadable_text", "count": unreadable_text_runs,
                     "detail": f"{unreadable_text_runs} text-layer runs were rejected for low confidence, invalid coordinates, or unreadable encoding.",
                     "confidence": 0.0}] if unreadable_text_runs else [])
                + [{"type": "junction_crossing_ambiguity", "detail": "Coarse line runs cannot distinguish a tee, hop, crossing, or manifold without candidate-local review.",
                    "evidence_method": "overview-scale line morphology", "confidence": 0.25}]
                + ([{"type": "unclear_arrow_direction", "route_candidate_ids": [x["id"] for x in line_candidates],
                     "detail": "Arrowheads and flow direction are not established by this text/geometry pass.", "confidence": 0.0}]
                   if line_candidates else [])
            ),
            "confidence": {
                "classification": AUTO_STATE,
                "reason": "Deterministic extraction only; topology candidate requires P&ID review and native measurements before frozen-gate admission.",
            },
            "blockers": [
                {"type": "topology", "detail": "Automatic geometry hints do not establish tee/crossing or endpoint connectivity."},
                {"type": "identity", "detail": "PDF title-block/canonical source identity not reconciled beyond source-map association."},
            ],
        }


def write_checkpoint(path: Path, completed: list[int], failures: list[int], total: int, last_page: int | None) -> None:
    atomic_json(path, {
        "schema_version": "u32-bulk-checkpoint-v1",
        "last_completed_page": last_page,
        "completed_pages": sorted(set(completed)),
        "failed_pages": sorted(set(failures)),
        "total_in_scope_records": total,
        "updated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "resume_command": "python U-32/pid_only/route_first/bulk/bulk_pipeline.py",
    })


def _extract_worker(root_text: str, config: dict[str, Any], row: dict[str, str]) -> dict[str, Any]:
    root = Path(root_text)
    pdf = resolve(root, row["source_pdf"])
    return extract_page(root, config, row, pdf)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--pages", help="comma/range selector, e.g. 52-61")
    parser.add_argument("--resume", action="store_true", help="explicitly request the default hash-verified resume behavior")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--force", action="store_true", help="re-extract selected pages")
    parser.add_argument("--workers", type=int, default=2, help="independent page workers (default: 2)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.no_ocr:
        config["ocr"]["enabled"] = False
    output = resolve(root, config["output_dir"])
    checkpoint_dir = resolve(root, config["checkpoint_dir"])
    output.mkdir(parents=True, exist_ok=True)
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    records = read_sources(root, config)
    rows = [r for r in records if int(r["page"]) > int(config["process_after_page"])]
    if args.pages:
        selected = parse_page_spec(args.pages)
        rows = [r for r in rows if int(r["page"]) in selected]
    if not rows:
        print("No selected source-map rows.")
        return 0
    completed: list[int] = []
    failed: list[int] = []
    checkpoint = checkpoint_dir / "bulk_checkpoint.json"
    pending = []
    for row in rows:
        page = int(row["page"])
        destination = output / f"page_{page:03d}.json"
        pdf = resolve(root, row["source_pdf"])
        if not pdf.is_file():
            payload = {"schema_version": "u32-bulk-page-v1", "page": page, "drawing_number": row["drawing_stem"],
                       "category": row["category"], "page_state": NOT_PROCESSED,
                       "source": {"source_pdf": row["source_pdf"], "pdf_page": int(row["pdf_page"])},
                       "error": f"source PDF missing: {row['source_pdf']}"}
            atomic_json(destination, payload)
            failed.append(page)
        elif destination.exists() and not args.force:
            try:
                old = json.loads(destination.read_text(encoding="utf-8"))
                if (old.get("source", {}).get("pdf_sha256") == sha256(pdf)
                        and old.get("page") == page and old.get("page_state") != NOT_PROCESSED):
                    overview = render_overview_for_existing(root, config, row, pdf, old["source"]["pdf_sha256"])
                    old.setdefault("render", {})["overview_evidence"] = overview
                    old = upgrade_page_record(old)
                    extraction = old.setdefault("extraction", {})
                    extraction.update(source_text_candidates(extraction.get("text_runs", [])))
                    atomic_json(destination, old)
                    completed.append(page)
                    print(f"page {page}: resumed (already persisted)")
                    continue
            except (OSError, json.JSONDecodeError):
                pass
        pending.append((row, pdf, destination))
    workers = max(1, args.workers)
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_extract_worker, str(root), config, row): row for row, _, _ in pending}
        for done_count, future in enumerate(concurrent.futures.as_completed(futures), 1):
            row = futures[future]
            page = int(row["page"])
            pdf = resolve(root, row["source_pdf"])
            destination = output / f"page_{page:03d}.json"
            try:
                payload = future.result()
                atomic_json(destination, payload)
                completed.append(page)
                print(f"[{done_count}/{len(pending)}] page {page}: {payload['page_state']}; "
                      f"{len(payload['extraction']['entities'])} entity candidates, "
                      f"{len(payload['topology']['route_candidates'])} route-label candidates", flush=True)
            except Exception as exc:
                failed.append(page)
                atomic_json(destination, {
                    "schema_version": "u32-bulk-page-v1", "page": page, "category": row["category"],
                    "drawing_number": row["drawing_stem"], "page_state": "NOT_PROCESSED",
                    "source": {"source_pdf": row["source_pdf"], "pdf_page": int(row["pdf_page"]),
                               "pdf_sha256": sha256(pdf) if pdf.exists() else None},
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": "".join(traceback.format_exception(exc))[-4000:],
                })
                print(f"[{done_count}/{len(pending)}] page {page}: NOT_PROCESSED ({type(exc).__name__}: {exc})",
                      file=sys.stderr, flush=True)
            persisted_count = len(completed) + len(failed)
            if persisted_count % int(config["page_checkpoint_interval"]) == 0 or persisted_count == len(rows):
                write_checkpoint(checkpoint, completed, failed, len(rows), page)
    # Also persist a checkpoint when existing records were skipped and no new page crossed a checkpoint boundary.
    write_checkpoint(checkpoint, completed, failed, len(rows), max(completed + failed) if completed or failed else None)
    print(json.dumps({"selected_records": len(rows), "completed": len(set(completed)), "not_processed": sorted(set(failed)),
                      "output_dir": str(output), "checkpoint": str(checkpoint)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
