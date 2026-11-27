#!/usr/bin/env python3
"""Create and validate isolated U-32 P&ID route-first source reviews.

This workflow deliberately writes only route-first validation artifacts. It
does not load the approved graph builder or mutate production page
extractions.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parents[3]
PID_ONLY = ROOT / "U-32" / "pid_only"
SOURCE_MAP = ROOT / "work" / "U-32" / "source_map.csv"
DEFAULT_MANIFEST = Path(__file__).with_name("validation_pages_007_030_033.json")
DEFAULT_OUTPUT = Path(__file__).with_name("validation")
REQUIRED_PAGE_FIELDS = {
    "page",
    "drawing_number",
    "native_image",
    "targeted_regions",
    "discovered_endpoints",
    "routes",
    "off_page_connectors",
    "unresolved_routes",
}
REQUIRED_ROUTE_FIELDS = {
    "id",
    "kind",
    "source_endpoint",
    "target_endpoint",
    "intermediate_components",
    "ordered_path_evidence",
    "branch_decisions",
    "source_regions",
    "line_identifier",
    "service",
    "direction",
    "direction_evidence",
    "off_page_flag",
    "confidence",
    "review_status",
    "evidence_note",
    "semantic_edge_candidate",
}
REQUIRED_BRANCH_FIELDS = {
    "location",
    "decision",
    "evidence_note",
}
REQUIRED_ENDPOINT_FIELDS = {
    "id",
    "category",
    "kind",
    "tag",
    "source_regions",
    "bbox",
    "confidence",
    "review_status",
    "evidence_note",
}
REQUIRED_CONNECTOR_FIELDS = {
    "id",
    "direction",
    "other_drawing",
    "other_item",
    "line_identifier",
    "source_regions",
    "bbox",
    "confidence",
    "review_status",
    "evidence_note",
}
REVIEWABLE_STATUSES = {"SOURCE_REVIEWED", "UNRESOLVED"}
DIRECTIONS = {"shown", "unknown"}
ORIENTATION_STATES = {"SHOWN", "UNKNOWN", "NOT_APPLICABLE"}
REQUIRED_SHOWN_ORIENTATION_FIELDS = {"source_endpoint", "target_endpoint", "drawing_evidence"}
ROUTE_KINDS = {"process", "utility", "signal"}
RELATIONSHIPS = {
    "FLOWS_TO",
    "CONNECTED_TO",
    "CONTROLS",
    "MEASURES",
    "SHARES_MANIFOLD_WITH",
    "CONTINUES_ON",
}


def fail(message: str) -> None:
    raise ValueError(message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def source_rows() -> dict[int, dict[str, str]]:
    with SOURCE_MAP.open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        result = {
            int(row["page"]): row
            for row in rows
            if row["category"] in {"pids-process", "pids-utilities"}
        }
    return result


def require_fields(value: dict[str, Any], required: set[str], label: str) -> None:
    missing = sorted(required - value.keys())
    if missing:
        fail(f"{label}: missing fields: {', '.join(missing)}")


def validate_orientation(route: dict[str, Any], label: str) -> None:
    """Validate optional explicit orientation evidence on a route.

    Orientation is never derived from the route's source/target order. ``SHOWN``
    must name its own origin and destination, both drawn on the same route, plus
    the drawing evidence. Routes without an ``orientation`` record are treated as
    orientation-unknown by the gate.
    """
    orientation = route.get("orientation")
    if orientation is None:
        return
    state = orientation.get("state")
    if state not in ORIENTATION_STATES:
        fail(f"{label}: invalid orientation state {state!r}")
    expected_direction = "shown" if state == "SHOWN" else "unknown"
    if route["direction"] != expected_direction:
        fail(
            f"{label}: orientation {state} requires route direction "
            f"{expected_direction!r}, found {route['direction']!r}"
        )
    if state != "SHOWN":
        return
    require_fields(orientation, REQUIRED_SHOWN_ORIENTATION_FIELDS, f"{label} orientation")
    if not str(orientation["drawing_evidence"]).strip():
        fail(f"{label}: SHOWN orientation needs non-empty drawing evidence")
    ends = {orientation["source_endpoint"], orientation["target_endpoint"]}
    if ends != {route["source_endpoint"], route["target_endpoint"]}:
        fail(f"{label}: SHOWN orientation endpoints must be the route's endpoints")


def validate_bbox(bbox: Any, label: str) -> list[float]:
    if (
        not isinstance(bbox, list)
        or len(bbox) != 4
        or any(not isinstance(item, (int, float)) for item in bbox)
    ):
        fail(f"{label}: bbox must be [x0, y0, x1, y1]")
    values = [float(item) for item in bbox]
    x0, y0, x1, y1 = values
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        fail(f"{label}: bbox must be normalized and ordered")
    return values


def candidate_endpoint_ids(extraction: dict[str, Any]) -> set[str]:
    ids = set()
    for group in (
        "equipment",
        "components",
        "instruments",
        "off_page_connectors",
        "boundaries",
    ):
        ids.update(item["id"] for item in extraction.get(group, []))
    return ids


def validate_review(
    review: dict[str, Any],
    sources: dict[int, dict[str, str]],
) -> tuple[dict[str, Any], Path]:
    require_fields(review, REQUIRED_PAGE_FIELDS, "page review")
    page = int(review["page"])
    source = sources.get(page)
    if source is None:
        fail(f"page {page}: not a P&ID-only source-map page")
    if review["drawing_number"] != source["drawing_stem"]:
        fail(f"page {page}: drawing number does not match the P&ID source map")

    extraction_path = PID_ONLY / "extract" / f"page_{page:03d}.json"
    extraction = json.loads(extraction_path.read_text(encoding="utf-8"))
    if extraction.get("page") != page:
        fail(f"page {page}: candidate extraction identity mismatch")
    if extraction.get("sheet", {}).get("drawing_number") != review["drawing_number"]:
        fail(f"page {page}: candidate extraction drawing mismatch")

    native_path = ROOT / review["native_image"]
    if not native_path.is_file():
        fail(f"page {page}: native image is missing")
    with Image.open(native_path) as image:
        image.verify()

    region_ids: set[str] = set()
    for region in review["targeted_regions"]:
        for field in ("id", "purpose", "bbox"):
            if field not in region:
                fail(f"page {page}: targeted region missing {field}")
        region_id = str(region["id"])
        if region_id in region_ids:
            fail(f"page {page}: duplicate targeted region {region_id}")
        region_ids.add(region_id)
        region["bbox"] = validate_bbox(
            region["bbox"], f"page {page} region {region_id}"
        )

    discovered_ids: set[str] = set()
    for endpoint in review["discovered_endpoints"]:
        require_fields(endpoint, REQUIRED_ENDPOINT_FIELDS, f"page {page} endpoint")
        endpoint_id = str(endpoint["id"])
        if endpoint_id in discovered_ids:
            fail(f"page {page}: duplicate discovered endpoint {endpoint_id}")
        if endpoint["category"] not in {
            "equipment",
            "component",
            "instrument",
            "boundary",
        }:
            fail(f"page {page} endpoint {endpoint_id}: invalid category")
        if endpoint["review_status"] not in REVIEWABLE_STATUSES:
            fail(f"page {page} endpoint {endpoint_id}: invalid review status")
        if not set(endpoint["source_regions"]) <= region_ids:
            fail(f"page {page} endpoint {endpoint_id}: unknown source region")
        endpoint["bbox"] = validate_bbox(
            endpoint["bbox"], f"page {page} endpoint {endpoint_id}"
        )
        discovered_ids.add(endpoint_id)

    connector_ids: set[str] = set()
    for connector in review["off_page_connectors"]:
        require_fields(
            connector, REQUIRED_CONNECTOR_FIELDS, f"page {page} off-page connector"
        )
        connector_id = str(connector["id"])
        if connector_id in connector_ids:
            fail(f"page {page}: duplicate connector {connector_id}")
        if connector["direction"] not in {"in", "out", "unknown"}:
            fail(f"page {page} connector {connector_id}: invalid direction")
        if not set(connector["source_regions"]) <= region_ids:
            fail(f"page {page} connector {connector_id}: unknown source region")
        connector["bbox"] = validate_bbox(
            connector["bbox"], f"page {page} connector {connector_id}"
        )
        connector_ids.add(connector_id)

    endpoint_ids = candidate_endpoint_ids(extraction) | discovered_ids | connector_ids
    if len(endpoint_ids & discovered_ids) != len(discovered_ids):
        fail(f"page {page}: discovered endpoint inventory was not merged")
    route_ids: set[str] = set()
    for route in review["routes"]:
        require_fields(route, REQUIRED_ROUTE_FIELDS, f"page {page} route")
        route_id = str(route["id"])
        route["page"] = page
        route["drawing_number"] = review["drawing_number"]
        if route_id in route_ids:
            fail(f"page {page}: duplicate route {route_id}")
        route_ids.add(route_id)
        if route["kind"] not in ROUTE_KINDS:
            fail(f"page {page} route {route_id}: invalid route kind")
        if route["review_status"] not in REVIEWABLE_STATUSES:
            fail(f"page {page} route {route_id}: invalid review status")
        if route["direction"] not in DIRECTIONS:
            fail(f"page {page} route {route_id}: invalid direction")
        validate_orientation(route, f"page {page} route {route_id}")
        if not (0 <= float(route["confidence"]) <= 1):
            fail(f"page {page} route {route_id}: confidence must be 0..1")
        if not set(route["source_regions"]) <= region_ids:
            fail(f"page {page} route {route_id}: unknown source region")
        if not route["ordered_path_evidence"]:
            fail(f"page {page} route {route_id}: ordered path evidence is required")
        if route["review_status"] == "SOURCE_REVIEWED" and (
            route["source_endpoint"] not in endpoint_ids
            or route["target_endpoint"] not in endpoint_ids
        ):
            fail(f"page {page} route {route_id}: endpoint not in reviewed inventory")
        for item in route["intermediate_components"]:
            if item not in endpoint_ids:
                fail(
                    f"page {page} route {route_id}: "
                    f"intermediate endpoint {item} is not inventoried"
                )
        for index, branch in enumerate(route["branch_decisions"]):
            require_fields(
                branch,
                REQUIRED_BRANCH_FIELDS,
                f"page {page} route {route_id} branch {index}",
            )
        candidate = route["semantic_edge_candidate"]
        if candidate is not None:
            if candidate.get("type") not in RELATIONSHIPS:
                fail(
                    f"page {page} route {route_id}: "
                    "invalid semantic edge candidate type"
                )
            if route["review_status"] != "SOURCE_REVIEWED":
                fail(
                    f"page {page} route {route_id}: unresolved routes "
                    "cannot emit a semantic edge candidate"
                )

    unresolved_ids = {str(item["id"]) for item in review["unresolved_routes"]}
    if unresolved_ids & route_ids:
        fail(f"page {page}: unresolved route IDs overlap retained routes")
    for unresolved in review["unresolved_routes"]:
        for field in (
            "id",
            "kind",
            "visible_path_evidence",
            "source_regions",
            "blocking_reason",
        ):
            if field not in unresolved:
                fail(f"page {page}: unresolved route missing {field}")
        if not set(unresolved["source_regions"]) <= region_ids:
            fail(f"page {page} unresolved route {unresolved['id']}: unknown region")

    return {
        **review,
        "candidate_extraction": relative(extraction_path),
        "candidate_extraction_sha256": sha256(extraction_path),
        "native_image_sha256": sha256(native_path),
    }, extraction_path


def create_regions(
    review: dict[str, Any], output: Path
) -> tuple[list[dict[str, Any]], Counter[str]]:
    native_path = ROOT / review["native_image"]
    page_output = output / "regions" / f"page_{int(review['page']):02d}"
    page_output.mkdir(parents=True, exist_ok=True)
    created: list[dict[str, Any]] = []
    purpose_counts: Counter[str] = Counter()
    with Image.open(native_path) as image:
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        width, height = rgb.size
        for index, region in enumerate(review["targeted_regions"], start=1):
            x0, y0, x1, y1 = region["bbox"]
            box = (
                round(x0 * width),
                round(y0 * height),
                round(x1 * width),
                round(y1 * height),
            )
            crop = rgb.crop(box)
            long_edge = max(crop.size)
            if long_edge < 2400:
                scale = 2400 / long_edge
                crop = crop.resize(
                    (
                        round(crop.width * scale),
                        round(crop.height * scale),
                    ),
                    Image.Resampling.LANCZOS,
                )
            path = page_output / f"{index:02d}_{region['id']}.jpg"
            crop.save(path, quality=92, optimize=True)
            created.append(
                {
                    **region,
                    "path": relative(path),
                    "sha256": sha256(path),
                }
            )
            purpose_counts[str(region["purpose"])] += 1
    return created, purpose_counts


def review_summary(
    review: dict[str, Any],
    created_regions: list[dict[str, Any]],
    original: dict[str, Any],
) -> dict[str, Any]:
    retained_routes = [
        route for route in review["routes"] if route["review_status"] == "SOURCE_REVIEWED"
    ]
    lines = [route for route in retained_routes if route["kind"] != "signal"]
    signals = [route for route in retained_routes if route["kind"] == "signal"]
    old = {
        "lines": len(original.get("lines", [])),
        "signals": len(original.get("signals", [])),
        "off_page_connectors": len(original.get("off_page_connectors", [])),
        "topology_total": sum(
            len(original.get(group, []))
            for group in ("lines", "signals", "off_page_connectors")
        ),
    }
    new = {
        "lines": len(lines),
        "signals": len(signals),
        "off_page_connectors": len(review["off_page_connectors"]),
        "topology_total": len(lines)
        + len(signals)
        + len(review["off_page_connectors"]),
    }
    return {
        "page": review["page"],
        "drawing_number": review["drawing_number"],
        "targeted_source_regions_created": len(created_regions),
        "process_utility_routes_traced": len(lines),
        "junctions_branches_reviewed": sum(
            len(route["branch_decisions"]) for route in review["routes"]
        ),
        "new_source_reviewed_endpoints_discovered": len(
            review["discovered_endpoints"]
        ),
        "lines_populated": new["lines"],
        "signals_populated": new["signals"],
        "off_page_connectors_populated": new["off_page_connectors"],
        "unresolved_routes": len(review["unresolved_routes"]),
        "semantic_edge_candidates": sum(
            route["semantic_edge_candidate"] is not None
            for route in retained_routes
        ),
        "candidate_first_baseline": old,
        "route_first_result": new,
        "material_recovery": new["topology_total"] > old["topology_total"],
        "created_regions": created_regions,
        "lines": lines,
        "signals": signals,
        "connectors": review["off_page_connectors"],
        "discovered_endpoints": review["discovered_endpoints"],
        "unresolved": review["unresolved_routes"],
    }


def plain_text_report(result: dict[str, Any]) -> str:
    lines = [
        "U-32 ROUTE-FIRST THREE-PAGE VALIDATION",
        "",
        f"Plain Text: route-first P&ID source review only; PFD inputs used: false",
        f"Validation result: {'PASS' if result['validation_passed'] else 'FAIL'}",
        f"Pages: {', '.join(str(page) for page in result['pages'])}",
        "",
    ]
    for page in result["page_results"]:
        lines.extend(
            [
                f"PAGE {page['page']} — {page['drawing_number']}",
                f"targeted source regions created: {page['targeted_source_regions_created']}",
                f"process/utility routes traced: {page['process_utility_routes_traced']}",
                f"junctions/branches reviewed: {page['junctions_branches_reviewed']}",
                "new source-reviewed endpoints discovered: "
                f"{page['new_source_reviewed_endpoints_discovered']}",
                f"lines populated: {page['lines_populated']}",
                f"signals populated: {page['signals_populated']}",
                f"off-page connectors populated: {page['off_page_connectors_populated']}",
                f"unresolved routes: {page['unresolved_routes']}",
                f"semantic edge candidates: {page['semantic_edge_candidates']}",
                "candidate-first baseline: "
                f"{page['candidate_first_baseline']['topology_total']} topology records",
                "route-first result: "
                f"{page['route_first_result']['topology_total']} topology records",
                f"material recovery: {str(page['material_recovery']).lower()}",
                "",
            ]
        )
        for route in page["lines"] + page["signals"]:
            lines.append(
                f"  {route['id']}: {route['source_endpoint']} -> "
                f"{route['target_endpoint']} ({route['kind']}; "
                f"direction={route['direction']})"
            )
            lines.append(f"    evidence: {route['evidence_note']}")
        for unresolved in page["unresolved"]:
            lines.append(
                f"  UNRESOLVED {unresolved['id']}: "
                f"{unresolved['blocking_reason']}"
            )
        lines.append("")
    lines.extend(
        [
            "PAGE 30 VS U-34 PAGE 9 METHODOLOGY",
            result["page_30_u34_comparison"],
            "",
            "OUTPUT GATE",
            "No Batch A production extraction changed; Batch B not started.",
            "No graph.json, DuckDB, or explorer.html generated.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--review-manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    manifest = json.loads(args.review_manifest.read_text(encoding="utf-8"))
    if manifest.get("pfd_inputs_used") is not False:
        fail("PFD input is forbidden")
    reviews = manifest.get("pages")
    if not isinstance(reviews, list):
        fail("review manifest pages must be a list")
    pages = [int(review.get("page", -1)) for review in reviews]
    if pages != [7, 30, 33]:
        fail("route-first validation is restricted to pages 7, 30, and 33")

    output = args.output.resolve()
    pid_only = PID_ONLY.resolve()
    if not output.is_relative_to(pid_only):
        fail("route-first validation output must remain under U-32/pid_only")
    output.mkdir(parents=True, exist_ok=True)

    sources = source_rows()
    validated: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    for review in reviews:
        checked, extraction_path = validate_review(review, sources)
        production_before = sha256(extraction_path)
        created_regions, _ = create_regions(checked, output)
        original = json.loads(extraction_path.read_text(encoding="utf-8"))
        summary = review_summary(checked, created_regions, original)
        validated.append((checked, summary, production_before))
        if sha256(extraction_path) != production_before:
            fail(f"page {checked['page']}: production extraction changed")

    result = {
        "schema_version": "1.0",
        "mode": "route_first_validation_only",
        "pfd_inputs_used": False,
        "pages": pages,
        "production_records_modified": False,
        "graph_json_generated": False,
        "duckdb_generated": False,
        "explorer_html_generated": False,
        "batch_b_started": False,
        "page_results": [summary for _, summary, _ in validated],
        "validation_passed": all(
            summary["material_recovery"] for _, summary, _ in validated
        ),
        "page_30_u34_comparison": (
            "U-34 page 9 starts from visible routes, follows local valve and "
            "exchanger nozzles through junctions, records named off-page "
            "destinations, and separates parallel exchanger circuits. This "
            "validation applies the same evidence model to U-32 page 30: it "
            "discovers missing visible exchanger endpoints and records only "
            "continuous local route segments, while leaving ambiguous headers, "
            "crossings, drains, and remote partners unresolved."
        ),
        "method": {
            "candidate_inventory_is_hint_only": True,
            "full_native_route_search": True,
            "targeted_regions_created": True,
            "branch_decisions_required": True,
            "visible_missing_endpoints_added": True,
            "unknown_direction_preserved": True,
            "shared_manifold_distinguished": True,
            "independent_signal_trace": True,
            "ambiguous_endings_retained_unresolved": True,
        },
    }
    output.joinpath("route_first_validation.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    output.joinpath("route_first_validation.txt").write_text(
        plain_text_report(result), encoding="utf-8"
    )
    if not result["validation_passed"]:
        fail("route-first validation did not recover material topology on every page")
    print(
        json.dumps(
            {
                "validation_passed": True,
                "pages": pages,
                "output": relative(
                    output / "route_first_validation.json"
                ),
                "topology_by_page": {
                    summary["page"]: summary["route_first_result"][
                        "topology_total"
                    ]
                    for _, summary, _ in validated
                },
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
