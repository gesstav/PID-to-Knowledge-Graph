#!/usr/bin/env python3
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parents[3]
PID_ONLY = ROOT / "U-32" / "pid_only"
SOURCE_MAP = ROOT / "work" / "U-32" / "source_map.csv"
SCRIPT_ROOT = ROOT / "skills" / "pid-to-kg" / "scripts"
WORKER_MANIFEST = PID_ONLY / "review_manifest_002_035.json"
OUTPUT_MANIFEST = PID_ONLY / "reconcile" / "batch_a_manifest.json"
PAGES = [*range(2, 6), *range(7, 36)]
sys.path.insert(0, str(SCRIPT_ROOT))

from pidkg.models import PageExtraction  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def source_rows() -> dict[int, dict[str, str]]:
    with SOURCE_MAP.open(encoding="utf-8", newline="") as stream:
        rows = {
            int(row["page"]): row
            for row in csv.DictReader(stream)
            if row["category"] == "pids-process"
        }
    missing = [page for page in PAGES if page not in rows]
    if missing:
        raise ValueError(f"missing pids-process source-map rows: {missing}")
    return rows


def worker_rows() -> dict[int, dict[str, Any]]:
    manifest = json.loads(WORKER_MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("pfd_inputs_used") is not False:
        raise ValueError("worker manifest does not explicitly isolate P&ID inputs")
    result = {int(row["page_number"]): row for row in manifest["queue"]}
    missing = [page for page in PAGES if page not in result]
    if missing:
        raise ValueError(f"missing worker rows: {missing}")
    return result


def reviewed_regions(page: int) -> tuple[list[str], int]:
    page_dir = ROOT / "work" / "U-32" / "rebuild" / "pages" / f"page_{page:02d}"
    page_image = page_dir / "page.png"
    tile_manifest_path = page_dir / "tiles.json"
    if not page_image.is_file() or not tile_manifest_path.is_file():
        raise ValueError(f"page {page}: missing native render or tile manifest")

    tile_manifest = json.loads(tile_manifest_path.read_text(encoding="utf-8"))
    nonblank = [tile for tile in tile_manifest["tiles"] if not tile["blank"]]
    images = [page_image] + [page_dir / "tiles" / f"{tile['name']}.png" for tile in nonblank]
    for image_path in images:
        if not image_path.is_file():
            raise ValueError(f"page {page}: missing reviewed image {image_path}")
        with Image.open(image_path) as image:
            image.verify()
    return [relative(path) for path in images], len(nonblank)


def update_extraction(page: int, regions: list[str], tile_count: int) -> tuple[PageExtraction, Path]:
    extraction_path = PID_ONLY / "extract" / f"page_{page:03d}.json"
    original = json.loads(extraction_path.read_text(encoding="utf-8"))
    ext = PageExtraction.model_validate(original)
    if ext.page != page:
        raise ValueError(f"page {page}: extraction identity mismatch")

    entity_count = len(ext.equipment) + len(ext.components) + len(ext.instruments)
    if entity_count:
        blocker = (
            f"Batch A opened and decoded the native page plus all {tile_count} nonblank tiles. "
            "Retained entity symbols are preserved, but a complete source-backed "
            "symbol/nozzle/valve/terminal trace was not established for any new line, "
            "signal, or off-page connector; topology remains unapproved rather than inferred."
        )
    else:
        blocker = (
            f"Batch A opened and decoded the native page plus all {tile_count} nonblank tiles. "
            "No reviewed entity inventory or complete source-backed topology was established; "
            "the page remains unresolved and is excluded from graph admission."
        )

    original["tiles_reviewed"] = regions
    unreadable = list(original.get("unreadable") or [])
    if blocker not in unreadable:
        unreadable.append(blocker)
    original["unreadable"] = unreadable
    updated = PageExtraction.model_validate(original)
    extraction_path.write_text(
        updated.model_dump_json(by_alias=True, exclude_none=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return updated, extraction_path


def state_and_counts(ext: PageExtraction) -> tuple[str, dict[str, int]]:
    counts = {
        "entity_count": len(ext.equipment) + len(ext.components) + len(ext.instruments),
        "equipment_count": len(ext.equipment),
        "component_count": len(ext.components),
        "instrument_count": len(ext.instruments),
        "line_count": len(ext.lines),
        "signal_count": len(ext.signals),
        "off_page_connector_count": len(ext.off_page_connectors),
        "boundary_count": len(ext.boundaries),
    }
    if counts["line_count"] or counts["signal_count"] or counts["off_page_connector_count"]:
        state = "TOPOLOGY_PARTIAL"
    elif counts["entity_count"]:
        state = "ENTITY_REVIEWED"
    else:
        state = "TOPOLOGY_UNRESOLVED"
    return state, counts


def main() -> None:
    sources = source_rows()
    workers = worker_rows()
    queue: list[dict[str, Any]] = []

    for page in PAGES:
        source = sources[page]
        worker = workers[page]
        source_path = ROOT / source["source_pdf"]
        if not source_path.is_file():
            raise ValueError(f"page {page}: missing source P&ID {source_path}")

        regions, tile_count = reviewed_regions(page)
        extraction_path = PID_ONLY / "extract" / f"page_{page:03d}.json"
        ext = PageExtraction.model_validate_json(
            extraction_path.read_text(encoding="utf-8")
        )
        if ext.page != page or ext.sheet.drawing_number != source["drawing_stem"]:
            raise ValueError(f"page {page}: extraction identity mismatch")
        if set(regions) != set(ext.tiles_reviewed):
            raise ValueError(f"page {page}: reviewed native regions are stale")

        state, counts = state_and_counts(ext)
        topology_count = counts["line_count"] + counts["signal_count"] + counts["off_page_connector_count"]
        if topology_count:
            validation_failures = [
                "Existing topology retained but no Batch A source-reviewed graph approval recorded."
            ]
        else:
            validation_failures = [
                "No source-reviewed line, signal, or connector topology approved."
            ]

        source_revision_evidence = {
            "drawing_number": source["drawing_stem"],
            "source_pdf_path": source["source_pdf"],
            "source_pdf_page": int(source["source_page"]),
            "source_pdf_sha256": sha256(source_path),
            "extraction_path": relative(extraction_path),
            "extraction_sha256": sha256(extraction_path),
            "reviewed_source_regions": regions,
        }
        queue.append(
            {
                "page_number": page,
                "source_pdf_path": source["source_pdf"],
                "source_pdf_page": int(source["source_page"]),
                "drawing_number": source["drawing_stem"],
                "extraction_json_path": relative(extraction_path),
                "extraction_path": relative(extraction_path),
                "worker_disposition": str(worker.get("disposition") or "MISSING"),
                "worker_review_status": str(worker.get("review_status") or "MISSING"),
                "disposition": state,
                "review_status": state.lower(),
                "graph_approved": False,
                "counts": counts,
                "reviewed_nonblank_tile_count": tile_count,
                "reviewed_regions": regions,
                "evidence_notes": list(ext.unreadable),
                "validation_result": {
                    "schema_valid": True,
                    "source_reviewed": True,
                    "topology_gate_failures": validation_failures,
                    "graph_approved": False,
                },
                "last_validation_result": {
                    "schema_valid": True,
                    "source_reviewed": True,
                    "topology_gate_failures": validation_failures,
                    "graph_approved": False,
                },
                "source_revision_evidence": source_revision_evidence,
            }
        )
        print(
            json.dumps(
                {
                    "page": page,
                    "state": state,
                    "tiles": tile_count,
                    **counts,
                    "persisted": relative(extraction_path),
                },
                sort_keys=True,
            )
        )

    state_counts = Counter(row["disposition"] for row in queue)
    manifest = {
        "schema_version": "1.0",
        "plant_id": "u-32",
        "plant_name": "U-32",
        "batch": "A",
        "scope": "pid_only_pages_002_035_excluding_page_006",
        "pfd_inputs_used": False,
        "page_count": len(queue),
        "excluded_pages": [6],
        "approved_graph_dispositions": ["TOPOLOGY_APPROVED"],
        "state_counts": dict(sorted(state_counts.items())),
        "topology_counts": {
            "lines": sum(row["counts"]["line_count"] for row in queue),
            "signals": sum(row["counts"]["signal_count"] for row in queue),
            "off_page_connectors": sum(
                row["counts"]["off_page_connector_count"] for row in queue
            ),
        },
        "queue": queue,
    }
    OUTPUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"manifest={relative(OUTPUT_MANIFEST)} state_counts={dict(state_counts)}")


if __name__ == "__main__":
    main()
