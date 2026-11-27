"""Read-only route-first gate with per-edge partial admission.

Each page gets five independent decisions. Each semantic candidate is decided
on its own, so one page can admit some relationships while others stay
unresolved. This module never edits reviews and never sets production
graph_approved.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any

import route_review_workflow as workflow

ROUTE_FIRST = Path(__file__).resolve().parent
MANIFEST = ROUTE_FIRST / "validation_pages_007_030_033.json"
REVIEW_DIR = ROUTE_FIRST / "batch_a" / "reviews"
QA_DIR = ROUTE_FIRST / "batch_a" / "qa"
DEFAULT_OUTPUT = ROUTE_FIRST / "gate" / "route_first_gate_report.json"
DEFAULT_PAGES = (7, 11, 30, 33)
DIRECTED_TYPES = {"FLOWS_TO", "CONTINUES_ON", "CONTROLS", "MEASURES"}
SERIAL_FLOW_TYPES = {"FLOWS_TO", "CONTINUES_ON"}


@dataclass
class PageContext:
    page: int
    review: dict[str, Any]
    canonical: str
    endpoints: dict[str, dict[str, Any]]
    connectors: dict[str, dict[str, Any]]
    measured_endpoints: set[str]
    measured_connectors: set[str]
    drawing_matches: bool
    identity_block: bool
    paired: set[str] = field(default_factory=set)
    ambiguous_endpoints: set[str] = field(default_factory=set)
    off_sheet_endpoints: set[str] = field(default_factory=set)
    route_geometry: dict[str, dict[str, Any]] = field(default_factory=dict)
    measurement_rejections: dict[str, str] = field(default_factory=dict)
    connector_measurement_rejections: dict[str, str] = field(default_factory=dict)


def native_object_bbox_problem(
    bbox: Any,
    *,
    page: int,
    canonical: str,
    raster: dict[str, Any] | None,
    identity: dict[str, Any] | None,
    sidecar_page: Any,
) -> str | None:
    """Return why ``bbox`` cannot count as native object provenance, or None if it can.

    A tag-text bbox, an approximate review bbox, or a bare status flag never
    reaches this check. It only accepts a native-raster ``[x0, y0, x1, y1]``
    that lies inside the declared raster and carries page/drawing provenance.
    """
    if sidecar_page is not None and sidecar_page != page:
        return f"measurement records page {sidecar_page}, not page {page}"
    if not identity or not str(identity.get("canonical_source", "")).endswith(f"{canonical}.pdf"):
        return "source page/drawing provenance missing or mismatched with canonical drawing"
    if not raster or not raster.get("path"):
        return "no declared native raster path"
    width, height = raster.get("width_px"), raster.get("height_px")
    if not all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in (width, height)):
        return "native raster dimensions not declared"
    if not isinstance(bbox, list) or len(bbox) != 4:
        return "object_bbox must contain exactly four values"
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in bbox):
        return "object_bbox values must be finite numbers"
    x0, y0, x1, y1 = bbox
    if not (x1 > x0 and y1 > y0):
        return "object_bbox is inverted or empty"
    if x0 < 0 or y0 < 0 or x1 > width or y1 > height:
        return "object_bbox lies outside the native raster"
    return None


def load_review(page: int, manifest_pages: dict[int, dict[str, Any]]) -> dict[str, Any]:
    if page in manifest_pages:
        return copy.deepcopy(manifest_pages[page])
    path = REVIEW_DIR / f"page_{page:03d}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_connector_ids(
    short_ids: list[str], page: int, connectors: dict[str, Any]
) -> set[str]:
    """Map provenance ids such as ``C001`` onto ``P{page}-C001-...`` connector ids."""
    resolved: set[str] = set()
    for short in short_ids:
        if short in connectors:
            resolved.add(short)
            continue
        prefix = f"P{page}-{short}-"
        resolved.update(cid for cid in connectors if cid.startswith(prefix))
    return resolved


def load_sidecar(page: int) -> dict[str, Any] | None:
    """Return the native-measurement sidecar for a page, if one was written."""
    path = QA_DIR / f"page_{page:03d}_endpoint_measurements.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def build_context(
    page: int,
    review: dict[str, Any],
    canonical: str,
    sidecar: dict[str, Any] | None = None,
) -> PageContext:
    provenance = review.get("bbox_provenance") or {}
    sidecar = sidecar or {}
    identity = review.get("source_identity") or sidecar.get("source_identity")
    endpoints = {item["id"]: item for item in review["discovered_endpoints"]}
    connectors = {item["id"]: item for item in review["off_page_connectors"]}
    sidecar_measured: set[str] = set()
    measurement_rejections: dict[str, str] = {}
    ambiguous: set[str] = set()
    for item in sidecar.get("endpoints", []):
        endpoint_id = item["id"]
        if item.get("review_record") == "absent":
            endpoints[endpoint_id] = {
                "id": endpoint_id,
                "category": item["category"],
                "kind": item["kind"],
                "tag": item["tag"],
                "source_regions": item["source_regions"],
                "evidence_note": item["evidence_note"],
                "review_status": item["review_status"],
                "bbox": None,
            }
        target = endpoints.get(endpoint_id)
        if target is None:
            continue
        if item.get("binding") == "AMBIGUOUS_DUPLICATE_TAG":
            ambiguous.add(endpoint_id)
            continue
        if item.get("measurement_status") == "NATIVE_MEASURED":
            problem = native_object_bbox_problem(
                item.get("object_bbox"),
                page=page,
                canonical=canonical,
                raster=sidecar.get("native_raster"),
                identity=identity,
                sidecar_page=sidecar.get("page"),
            )
            if problem is None:
                target["review_bbox_approximate"] = target.get("bbox")
                target["bbox"] = item["object_bbox"]
                target["bbox_space"] = "native_px"
                target["tag_bbox"] = item.get("tag_bbox")
                sidecar_measured.add(endpoint_id)
            else:
                measurement_rejections[endpoint_id] = problem
    review_measured: set[str] = set()
    for endpoint_id in provenance.get("measured_endpoint_ids", []):
        target = endpoints.get(endpoint_id)
        if target is None or endpoint_id in sidecar_measured:
            continue
        problem = native_object_bbox_problem(
            target.get("bbox"),
            page=page,
            canonical=canonical,
            raster=sidecar.get("native_raster"),
            identity=identity,
            sidecar_page=sidecar.get("page"),
        )
        if problem is None and target.get("bbox_space") == "native_px":
            review_measured.add(endpoint_id)
        else:
            measurement_rejections[endpoint_id] = problem or "review bbox is not declared native_px"
    sidecar_connectors: set[str] = set()
    connector_rejections: dict[str, str] = {}
    for item in sidecar.get("connector_measurements", []):
        connector_id = item.get("id")
        target = connectors.get(connector_id)
        if target is None or item.get("measurement_status") != "NATIVE_MEASURED":
            continue
        problem = native_object_bbox_problem(
            item.get("object_bbox"),
            page=page,
            canonical=canonical,
            raster=sidecar.get("native_raster"),
            identity=identity,
            sidecar_page=sidecar.get("page"),
        )
        if problem is None:
            target["label_bbox"] = target.get("bbox")
            target["bbox"] = item["object_bbox"]
            target["bbox_space"] = "native_px"
            sidecar_connectors.add(connector_id)
        else:
            connector_rejections[connector_id] = problem
    remeasured = _resolve_connector_ids(
        provenance.get("remeasured_connector_ids", []), page, connectors
    )
    for connector_id in connectors:
        if connector_id in sidecar_connectors or connector_id in connector_rejections:
            continue
        if connector_id in remeasured:
            connector_rejections[connector_id] = (
                "review remeasured flag rests on OCR label extent, not connector object geometry"
            )
        else:
            connector_rejections[connector_id] = "no native-measured connector object bbox"
    return PageContext(
        page=page,
        review=review,
        canonical=canonical,
        endpoints=endpoints,
        connectors=connectors,
        measured_endpoints=review_measured | sidecar_measured,
        measurement_rejections=measurement_rejections,
        measured_connectors=sidecar_connectors,
        connector_measurement_rejections=connector_rejections,
        drawing_matches=review["drawing_number"] == canonical,
        identity_block=bool(identity)
        and str(identity.get("canonical_source", "")).endswith(f"{canonical}.pdf"),
        ambiguous_endpoints=ambiguous,
        off_sheet_endpoints={item["id"] for item in sidecar.get("off_sheet_partners", [])},
        route_geometry={item["route_id"]: item for item in sidecar.get("route_geometry", [])},
    )


def pair_connectors(contexts: dict[int, PageContext]) -> None:
    """Pair connectors only on exact canonical stems with reciprocal evidence."""
    by_stem = {ctx.canonical: ctx for ctx in contexts.values()}
    for ctx in contexts.values():
        for connector_id, connector in ctx.connectors.items():
            partner = by_stem.get(connector["other_drawing"])
            if partner is None or partner is ctx:
                continue
            matches = [
                partner_id
                for partner_id, other in partner.connectors.items()
                if other["other_drawing"] == ctx.canonical
                and other["line_identifier"] == connector["line_identifier"]
                and {other["direction"], connector["direction"]} == {"in", "out"}
            ]
            if len(matches) == 1:
                ctx.paired.add(connector_id)


def is_manifold(endpoint: dict[str, Any]) -> bool:
    return "manifold" in str(endpoint.get("kind", "")).lower()


def endpoint_provenance(ctx: PageContext, endpoint_id: str) -> dict[str, Any]:
    item = ctx.endpoints.get(endpoint_id) or ctx.connectors.get(endpoint_id) or {}
    measured = endpoint_id in ctx.measured_endpoints or endpoint_id in ctx.measured_connectors
    if measured:
        bbox_kind = "native_object"
    elif item.get("bbox"):
        bbox_kind = "review_approximate"
    else:
        bbox_kind = "none"
    return {
        "id": endpoint_id,
        "page": ctx.page,
        "drawing": ctx.canonical,
        "category": item.get("category"),
        "tag": item.get("tag"),
        "bbox": item.get("bbox"),
        "bbox_kind": bbox_kind,
        "source_regions": item.get("source_regions"),
        "native_measured": measured,
        "off_page": endpoint_id in ctx.connectors,
        "off_sheet_boundary": endpoint_id in ctx.off_sheet_endpoints,
        "evidence_note": item.get("evidence_note"),
        "bbox_space": item.get("bbox_space"),
        "review_bbox_approximate": item.get("review_bbox_approximate"),
        "tag_bbox": item.get("tag_bbox"),
        "label_bbox": item.get("label_bbox"),
    }


def classify_edge(route: dict[str, Any], ctx: PageContext) -> dict[str, Any]:
    candidate = route["semantic_edge_candidate"]
    declared = candidate["type"]
    relation = declared
    source, target = route["source_endpoint"], route["target_endpoint"]
    semantic_rejected: list[str] = []
    semantic_unresolved: list[str] = []
    evidence_unresolved: list[str] = []
    notes: list[str] = []

    # Stored from/to order is not evidence of direction; only the endpoint set must match.
    if {candidate["from"], candidate["to"]} != {source, target}:
        semantic_rejected.append("candidate endpoints differ from route endpoints")

    orientation = route.get("orientation") or {"state": "UNKNOWN"}
    state = orientation["state"]
    if state == "SHOWN" and declared in DIRECTED_TYPES:
        if (candidate["from"], candidate["to"]) != (
            orientation["source_endpoint"],
            orientation["target_endpoint"],
        ):
            semantic_rejected.append(
                "candidate direction contradicts explicit SHOWN orientation evidence"
            )
    if state != "SHOWN":
        notes.append(f"orientation {state}: no explicit drawn direction recorded")

    manifold_ends = [
        endpoint_id
        for endpoint_id in (source, target)
        if endpoint_id in ctx.endpoints and is_manifold(ctx.endpoints[endpoint_id])
    ]
    if declared in SERIAL_FLOW_TYPES and manifold_ends:
        relation = "CONNECTED_TO"
        notes.append(
            f"{', '.join(manifold_ends)} is a shared manifold/junction anchor; "
            "the drawn branch is recorded as non-directional CONNECTED_TO, not serial flow"
        )
    elif declared in SERIAL_FLOW_TYPES and state != "SHOWN":
        relation = "CONNECTED_TO"
        notes.append(
            "direction not shown; recorded as non-directional CONNECTED_TO, not serial flow"
        )
    elif declared in DIRECTED_TYPES and state != "SHOWN":
        semantic_unresolved.append(f"{declared} direction unknown; no SHOWN orientation")

    for endpoint_id in (source, target):
        if endpoint_id in ctx.connectors:
            if endpoint_id not in ctx.measured_connectors:
                rejection = ctx.connector_measurement_rejections.get(endpoint_id)
                evidence_unresolved.append(
                    f"spatial: connector {endpoint_id} not native-measured"
                    + (f" ({rejection})" if rejection else "")
                )
            if endpoint_id not in ctx.paired:
                if declared == "CONTINUES_ON" or relation in SERIAL_FLOW_TYPES:
                    evidence_unresolved.append(
                        f"connector {endpoint_id} crosses the sheet boundary for a serial "
                        "relation; off-page partner not reciprocally paired"
                    )
                else:
                    notes.append(
                        f"connector {endpoint_id}: local attachment only; "
                        "cross-sheet partner not asserted"
                    )
        elif endpoint_id in ctx.off_sheet_endpoints:
            evidence_unresolved.append(
                f"boundary: {endpoint_id} is external to this sheet (off-sheet endpoint)"
            )
        elif endpoint_id not in ctx.endpoints:
            evidence_unresolved.append(
                f"missing endpoint: {endpoint_id} has no route-first drawing record"
            )
        elif ctx.endpoints[endpoint_id]["review_status"] != "SOURCE_REVIEWED":
            semantic_rejected.append(f"{endpoint_id} is not a drawing-backed endpoint")
        elif endpoint_id in ctx.ambiguous_endpoints:
            evidence_unresolved.append(
                f"identifier: tag {endpoint_id} occurs more than once; symbol instance not bound"
            )
        elif endpoint_id not in ctx.measured_endpoints:
            rejection = ctx.measurement_rejections.get(endpoint_id)
            evidence_unresolved.append(
                f"spatial: endpoint {endpoint_id} has no native-measured object bbox"
                + (f" ({rejection})" if rejection else "")
                + (" (approximate review bbox only)" if ctx.endpoints[endpoint_id].get("bbox") and not rejection else "")
            )

    geometry = ctx.route_geometry.get(route["id"])
    if geometry is not None:
        if geometry["continuity"] != "CONFIRMED":
            evidence_unresolved.append(f"continuity not confirmed: {geometry['continuity']}")
        for crossing in geometry.get("crossings", []):
            if crossing["kind"] != "hop":
                evidence_unresolved.append(
                    f"junction at {crossing['location_px']}: {crossing['kind']} crossing is not a hop"
                )

    if not ctx.drawing_matches:
        evidence_unresolved.append("identifier: drawing number is not canonical source_map identity")

    if semantic_rejected:
        status = "REJECTED"
    elif semantic_unresolved or evidence_unresolved:
        status = "UNRESOLVED"
    else:
        status = "ADMITTED"

    return {
        "route_id": route["id"],
        "page": ctx.page,
        "type": relation,
        "declared_type": declared,
        "from": source,
        "to": target,
        "stored_candidate_order": [candidate["from"], candidate["to"]],
        "notes": notes,
        "status": status,
        "semantic_status": (
            "REJECTED"
            if semantic_rejected
            else "UNRESOLVED" if semantic_unresolved else "VALID"
        ),
        "rejected_reasons": semantic_rejected,
        "unresolved_reasons": semantic_unresolved + evidence_unresolved,
        "provenance": {
            "line_identifier": route.get("line_identifier"),
            "service": route.get("service"),
            "direction": route["direction"],
            "orientation": orientation,
            "direction_evidence": route.get("direction_evidence"),
            "confidence": candidate.get("confidence"),
            "evidence_note": route.get("evidence_note"),
            "endpoints": [endpoint_provenance(ctx, source), endpoint_provenance(ctx, target)],
        },
    }


def derive_shared_manifold(admitted: list[dict[str, Any]], ctx: PageContext) -> list[dict[str, Any]]:
    """Derive SHARES_MANIFOLD_WITH from admitted physical links to the same manifold anchor."""
    members: dict[str, set[str]] = {}
    for edge in admitted:
        if edge["type"] != "CONNECTED_TO":
            continue
        ids = [endpoint["id"] for endpoint in edge["provenance"]["endpoints"]]
        for anchor in ids:
            if anchor in ctx.endpoints and is_manifold(ctx.endpoints[anchor]):
                members.setdefault(anchor, set()).update(i for i in ids if i != anchor)
    return [
        {
            "type": "SHARES_MANIFOLD_WITH",
            "from": a,
            "to": b,
            "manifold": anchor,
            "derived": True,
            "source": "derived from admitted CONNECTED_TO links; does not replace them",
        }
        for anchor, ends in sorted(members.items())
        for a, b in combinations(sorted(ends), 2)
    ]


def evaluate_page(ctx: PageContext) -> dict[str, Any]:
    review = ctx.review
    routes = review["routes"]
    unresolved_routes = review["unresolved_routes"]
    edges = [
        classify_edge(route, ctx) for route in routes if route.get("semantic_edge_candidate")
    ]
    admitted = [edge for edge in edges if edge["status"] == "ADMITTED"]

    unmeasured_endpoints = sorted(set(ctx.endpoints) - ctx.measured_endpoints)
    unmeasured_connectors = sorted(set(ctx.connectors) - ctx.measured_connectors)
    unpaired = sorted(set(ctx.connectors) - ctx.paired)
    identifier_blockers = []
    if not ctx.drawing_matches:
        identifier_blockers.append("drawing number is not canonical source_map identity")
    if not ctx.identity_block:
        identifier_blockers.append("no source_identity block recording canonical source")

    decisions = {
        "topology_review_complete": not unresolved_routes
        and all(route["review_status"] == "SOURCE_REVIEWED" for route in routes),
        "spatial_provenance_complete": not unmeasured_endpoints
        and not unmeasured_connectors,
        "identifier_provenance_complete": ctx.drawing_matches and ctx.identity_block,
        "connector_reconciliation_complete": not unpaired,
        "semantic_validation_complete": all(
            edge["semantic_status"] != "UNRESOLVED" for edge in edges
        ),
    }
    eligible = all(decisions.values())
    if eligible:
        state = "APPROVAL_ELIGIBLE"
    elif admitted:
        state = "PARTIAL_ADMISSION"
    else:
        state = "NOT_ADMITTED"

    lines = [r for r in routes if r["kind"] != "signal"] + [
        r for r in unresolved_routes if r["kind"] != "signal"
    ]
    signals = [r for r in routes if r["kind"] == "signal"] + [
        r for r in unresolved_routes if r["kind"] == "signal"
    ]
    complete_endpoints = [
        eid
        for eid in ctx.endpoints
        if eid in ctx.measured_endpoints
        and ctx.endpoints[eid].get("evidence_note")
        and ctx.endpoints[eid].get("source_regions")
    ]

    return {
        "page": ctx.page,
        "drawing_number": review["drawing_number"],
        "canonical_drawing": ctx.canonical,
        "page_state": state,
        "decisions": decisions,
        "graph_approved": False,
        "graph_approval_eligible": eligible,
        "metrics": {
            "lines": len(lines),
            "signals": len(signals),
            "connectors": len(ctx.connectors),
            "endpoints": len(ctx.endpoints),
            "endpoints_complete_provenance": len(complete_endpoints),
            "unresolved_routes": len(unresolved_routes),
            "candidate_edges": len(edges),
            "admitted_edges": len(admitted),
            "rejected_edges": sum(1 for e in edges if e["status"] == "REJECTED"),
            "unresolved_edges": sum(1 for e in edges if e["status"] == "UNRESOLVED"),
        },
        "blockers": {
            "spatial_unmeasured_endpoints": unmeasured_endpoints,
            "spatial_unmeasured_connectors": unmeasured_connectors,
            "identifier": identifier_blockers,
            "connectors_unpaired": unpaired,
        },
        "edges": edges,
        "derived_edges": derive_shared_manifold(admitted, ctx),
        "admitted_nodes": sorted(
            {
                endpoint["id"]: endpoint
                for edge in admitted
                for endpoint in edge["provenance"]["endpoints"]
            }.values(),
            key=lambda endpoint: endpoint["id"],
        ),
    }


def run(pages: list[int]) -> dict[str, Any]:
    sources = workflow.source_rows()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest_pages = {int(item["page"]): item for item in manifest["pages"]}
    contexts: dict[int, PageContext] = {}
    results: list[dict[str, Any]] = []
    for page in pages:
        review = load_review(page, manifest_pages)
        canonical = sources[page]["drawing_stem"]
        try:
            checked, _ = workflow.validate_review(copy.deepcopy(review), sources)
        except ValueError as error:
            results.append(
                {"page": page, "page_state": "INVALID", "validation_error": str(error),
                 "graph_approved": False}
            )
            continue
        contexts[page] = build_context(page, checked, canonical, load_sidecar(page))
    pair_connectors(contexts)
    for page in pages:
        if page in contexts:
            results.append(evaluate_page(contexts[page]))
    return {
        "schema_version": "1.0",
        "mode": "route_first_gate_read_only",
        "pages": pages,
        "graph_approved": False,
        "production_records_modified": False,
        "graph_json_generated": False,
        "duckdb_generated": False,
        "explorer_html_generated": False,
        "batch_b_started": False,
        "page_results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, nargs="+", default=list(DEFAULT_PAGES))
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run(args.pages)
    output = args.output.resolve()
    if not output.is_relative_to(ROUTE_FIRST.resolve()):
        raise SystemExit("gate output must remain under route_first")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for result in report["page_results"]:
        metrics = result.get("metrics", {})
        print(result["page"], result["page_state"], metrics,
              {k: v for k, v in result.get("decisions", {}).items() if not v})


if __name__ == "__main__":
    main()
