#!/usr/bin/env python3
"""Validate, persist, and read back U-32 Batch A route-first page reviews.

Reuses the validator in route_review_workflow.py without modifying it. Each
page result is written to batch_a/results and read back immediately; a group
checkpoint is written after at most five pages.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BATCH_DIR = HERE / "batch_a"
REVIEW_DIR = BATCH_DIR / "reviews"
RESULT_DIR = BATCH_DIR / "results"
CHECKPOINT_DIR = BATCH_DIR / "checkpoints"
MAX_GROUP = 5

spec = importlib.util.spec_from_file_location(
    "u32_route_review_workflow", HERE / "route_review_workflow.py"
)
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)

RESULT_KEYS_EXCLUDED = {
    "created_regions",
    "lines",
    "signals",
    "connectors",
    "discovered_endpoints",
    "unresolved",
}


def topology_state(summary: dict[str, Any]) -> str:
    retained = summary["lines_populated"] + summary["signals_populated"] + summary[
        "off_page_connectors_populated"
    ]
    if retained == 0:
        return "TOPOLOGY_UNRESOLVED"
    if summary["unresolved_routes"] == 0:
        return "TOPOLOGY_REVIEWED"
    return "TOPOLOGY_PARTIAL"


def process_page(page: int, sources: dict[int, dict[str, str]]) -> dict[str, Any]:
    review_path = REVIEW_DIR / f"page_{page:03d}.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    checked, extraction_path = workflow.validate_review(review, sources)
    before = workflow.sha256(extraction_path)
    regions, _ = workflow.create_regions(checked, BATCH_DIR)
    original = json.loads(extraction_path.read_text(encoding="utf-8"))
    summary = workflow.review_summary(checked, regions, original)
    if workflow.sha256(extraction_path) != before:
        raise ValueError(f"page {page}: production extraction changed")

    result = {
        "schema_version": "1.0",
        "mode": "route_first_batch_a",
        "page": page,
        "drawing_number": checked["drawing_number"],
        "pfd_inputs_used": False,
        "graph_approved": False,
        "topology_state": topology_state(summary),
        "review_file": workflow.relative(review_path),
        "candidate_extraction_sha256": checked["candidate_extraction_sha256"],
        "native_image_sha256": checked["native_image_sha256"],
        "summary": {
            key: value
            for key, value in summary.items()
            if key not in RESULT_KEYS_EXCLUDED
        },
        "created_regions": regions,
        "lines": summary["lines"],
        "signals": summary["signals"],
        "connectors": summary["connectors"],
        "discovered_endpoints": summary["discovered_endpoints"],
        "unresolved": summary["unresolved"],
    }
    result_path = RESULT_DIR / f"page_{page:03d}.json"
    result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    readback = json.loads(result_path.read_text(encoding="utf-8"))
    if readback != result:
        raise ValueError(f"page {page}: read-back does not match written result")
    if readback["graph_approved"] is not False:
        raise ValueError(f"page {page}: graph approval must remain false")
    return readback


def write_checkpoint(group_name: str, results: list[dict[str, Any]]) -> Path:
    checkpoint = {
        "schema_version": "1.0",
        "batch": "A",
        "group": group_name,
        "pages": [result["page"] for result in results],
        "page_count": len(results),
        "graph_approved": False,
        "pfd_inputs_used": False,
        "pages_detail": [
            {
                "page": result["page"],
                "drawing_number": result["drawing_number"],
                "topology_state": result["topology_state"],
                "lines": result["summary"]["lines_populated"],
                "signals": result["summary"]["signals_populated"],
                "off_page_connectors": result["summary"]["off_page_connectors_populated"],
                "new_endpoints": result["summary"][
                    "new_source_reviewed_endpoints_discovered"
                ],
                "unresolved_routes": result["summary"]["unresolved_routes"],
                "semantic_edge_candidates": result["summary"]["semantic_edge_candidates"],
            }
            for result in results
        ],
        "read_back_verified": True,
    }
    path = CHECKPOINT_DIR / f"{group_name}.json"
    path.write_text(json.dumps(checkpoint, indent=2) + "\n", encoding="utf-8")
    readback = json.loads(path.read_text(encoding="utf-8"))
    if readback["pages"] != checkpoint["pages"]:
        raise ValueError(f"{group_name}: checkpoint read-back mismatch")
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", required=True)
    parser.add_argument("--pages", type=int, nargs="+", required=True)
    args = parser.parse_args()

    if not 1 <= len(args.pages) <= MAX_GROUP:
        workflow.fail(f"a group must contain 1 to {MAX_GROUP} pages")
    for path in (RESULT_DIR, CHECKPOINT_DIR):
        path.mkdir(parents=True, exist_ok=True)

    sources = workflow.source_rows()
    results = [process_page(page, sources) for page in args.pages]
    checkpoint = write_checkpoint(args.group, results)
    print(json.dumps({"checkpoint": workflow.relative(checkpoint), "pages": args.pages}))


if __name__ == "__main__":
    main()
