#!/usr/bin/env python3
"""Build versioned U-32 evidence graph, process projection, reports and offline HTML."""
from __future__ import annotations

import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[4]
BULK = Path(__file__).resolve().parent
OUT = BULK / "output"
VERSION = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
FULLY_REVIEWED = "FULLY_REVIEWED"
AUTO_HIGH = "AUTO_PROCESSED_HIGH_CONFIDENCE"
AUTO_REVIEW = "AUTO_PROCESSED_REVIEW_REQUIRED"
PARTIAL = "PARTIAL"
UNRESOLVED = "UNRESOLVED"
NOT_PROCESSED = "NOT_PROCESSED"


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    if tmp.read_text(encoding="utf-8") != text:
        raise RuntimeError(f"readback mismatch: {path}")
    os.replace(tmp, path)
    if path.read_text(encoding="utf-8") != text:
        raise RuntimeError(f"post-rename readback mismatch: {path}")


def atomic_json(path: Path, data: Any) -> None:
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def previous_reports() -> dict[int, dict[str, Any]]:
    route_first = ROOT / "U-32/pid_only/route_first"
    files = sorted(route_first.glob("gate/**/*.json"), key=lambda p: p.stat().st_mtime)
    files += sorted(route_first.glob("batch_b/gate_batch_b_*_route_first.json"), key=lambda p: p.stat().st_mtime)
    result: dict[int, dict[str, Any]] = {}
    for path in files:
        try:
            data = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("mode") != "route_first_gate_read_only":
            continue
        for page in data.get("page_results", []):
            if isinstance(page.get("page"), int):
                result[page["page"]] = {"report": path.relative_to(ROOT).as_posix(), "page_result": page}
    return result


def previous_reviews() -> dict[int, tuple[dict[str, Any], str]]:
    route_first = ROOT / "U-32/pid_only/route_first"
    result = {}
    for folder in (route_first / "batch_a/reviews", route_first / "batch_b/reviews"):
        if not folder.exists():
            continue
        for path in folder.glob("page_*.json"):
            try:
                data = load_json(path)
                result[int(data["page"])] = (data, path.relative_to(ROOT).as_posix())
            except (OSError, KeyError, ValueError, json.JSONDecodeError):
                continue
    return result


def load_source_rows() -> list[dict[str, str]]:
    with (ROOT / "work/U-32/source_map.csv").open(newline="", encoding="utf-8") as f:
        rows = [
            row for row in csv.DictReader(f)
            if row.get("category") in {"pids-process", "pids-utilities"}
        ]
    if any("u-34" in row.get("source_pdf", "").lower() for row in rows):
        raise RuntimeError("U-34 source present in U-32 source map")
    pages = [int(row["page"]) for row in rows]
    if len(pages) != len(set(pages)):
        raise RuntimeError("duplicate page identifiers in U-32 P&ID source map")
    return rows


def legacy_pages() -> dict[int, dict[str, Any]]:
    path = ROOT / "U-32/pid_only/approved_manifest.corrected.json"
    if not path.exists():
        return {}
    data = load_json(path)
    if data.get("pfd_inputs_used") is not False:
        raise RuntimeError("Legacy manifest does not certify P&ID-only input")
    return {int(item["page_number"]): item for item in data.get("queue", [])}


def page_coverage(rows: list[dict[str, str]], reports: dict[int, dict[str, Any]],
                  reviews: dict[int, tuple[dict[str, Any], str]],
                  old_pages: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    source_by_page = {int(r["page"]): r for r in rows}
    bulk_pages = {
        int(page["page"]): page
        for path in OUT.glob("page_*.json")
        if (page := load_json(path)).get("category") in {"pids-process", "pids-utilities"}
        and int(page.get("page", -1)) in source_by_page
    }
    coverage = []
    for page in sorted(set(source_by_page) | set(old_pages)):
        row = source_by_page.get(page, {})
        legacy = old_pages.get(page, {})
        gate = reports.get(page, {}).get("page_result")
        source_pdf = row.get("source_pdf", legacy.get("source_pdf_path"))
        drawing = row.get("drawing_stem", legacy.get("drawing_number", "UNKNOWN"))
        category = row.get("category", "pids-utilities" if "pids-utilities" in str(source_pdf) else "pids-process")
        pdf_page = int(row.get("pdf_page", legacy.get("source_pdf_page", 1)))
        if page in bulk_pages:
            state = bulk_pages[page].get("page_state", NOT_PROCESSED)
            basis = "deterministic bulk page artifact"
        elif legacy.get("disposition") == "TOPOLOGY_APPROVED" and legacy.get("graph_approved") is True:
            state, basis = PARTIAL, "legacy manifest admits a reviewed subset; page extraction retains explicit unresolved evidence"
        elif gate and gate.get("page_state") == "APPROVAL_ELIGIBLE":
            # The frozen gate does not set FULLY_REVIEWED; explicit manual full-page evidence is still required.
            state, basis = PARTIAL, "gate eligible is not equivalent to a full-sheet manual review declaration"
        elif gate:
            state, basis = PARTIAL, f"persisted frozen-gate state: {gate.get('page_state')}"
        elif legacy.get("disposition") == "TOPOLOGY_PARTIAL":
            state, basis = PARTIAL, "legacy P&ID manifest records partial topology review"
        elif legacy.get("disposition") == "ENTITY_REVIEWED":
            state, basis = PARTIAL, "legacy P&ID manifest records entity review only; topology is not complete"
        elif legacy.get("disposition") == "TOPOLOGY_UNRESOLVED":
            state, basis = UNRESOLVED, "legacy P&ID manifest records unresolved topology"
        elif page in reviews:
            state, basis = PARTIAL, "persisted page review exists; no corresponding frozen-gate result"
        elif page <= 51 and legacy:
            state, basis = UNRESOLVED, "historical source row has no matching persisted review/gate evidence found"
        else:
            state, basis = NOT_PROCESSED, "no persisted review or bulk output"
        coverage.append({"page": page, "category": category, "drawing_number": drawing,
                         "source_pdf": source_pdf, "pdf_page": pdf_page,
                         "page_state": state, "basis": basis,
                         "html_coverage_state": "REVIEW_REQUIRED" if state == AUTO_REVIEW else state,
                         "pfd_input_used": False,
                         "legacy_disposition": legacy.get("disposition"),
                         "graph_approved_subset": legacy.get("graph_approved", False)})
    return coverage


def node_id(page: int, endpoint_id: str) -> str:
    return f"p{page}:{endpoint_id}"


def normalized_identifier(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def canonical_drawing_reference(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    match = re.search(r"\b222[- ]32[- ]50[- ]\d{3}(?:[- ]\d{2})?\b", value, re.I)
    if not match:
        return None
    return re.sub(r"[ ]+", "-", match.group(0)).upper()


def connector_match_score(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Require independent reciprocal, line, service, direction, and sheet evidence."""
    directions = {
        "IN": "OUT",
        "OUT": "IN",
        "FROM": "TO",
        "TO": "FROM",
    }
    left_direction = str(left.get("direction") or "").upper()
    right_direction = str(right.get("direction") or "").upper()
    factors = {
        "reciprocal_drawing_reference": (
            left.get("other_drawing") == right.get("drawing_number")
            and right.get("other_drawing") == left.get("drawing_number")
        ),
        "identical_line_number": (
            normalized_identifier(left.get("line_number")) is not None
            and normalized_identifier(left.get("line_number"))
            == normalized_identifier(right.get("line_number"))
        ),
        "matching_service": (
            normalized_identifier(left.get("service")) is not None
            and normalized_identifier(left.get("service"))
            == normalized_identifier(right.get("service"))
        ),
        "compatible_from_to_direction": (
            bool(left_direction)
            and directions.get(left_direction) == right_direction
        ),
        "canonical_source_identity": (
            left.get("source_kind") == right.get("source_kind") == "PID"
            and left.get("source_pdf")
            and right.get("source_pdf")
            and left.get("page") != right.get("page")
            and not left.get("target_identity_ambiguous")
            and not right.get("target_identity_ambiguous")
        ),
        "named_equipment_agrees": (
            normalized_identifier(left.get("equipment"))
            and normalized_identifier(left.get("equipment"))
            == normalized_identifier(right.get("equipment"))
        ),
    }
    has_conflict = bool(left.get("identity_conflict") or right.get("identity_conflict"))
    mandatory = (
        factors["reciprocal_drawing_reference"]
        and factors["identical_line_number"]
        and factors["matching_service"]
        and factors["compatible_from_to_direction"]
        and factors["canonical_source_identity"]
        and not has_conflict
    )
    score = sum(bool(value) for value in factors.values()) / len(factors)
    if mandatory:
        classification = "AUTO_MATCH_HIGH_CONFIDENCE"
    elif sum(bool(value) for value in factors.values()) >= 2 or has_conflict:
        classification = "REVIEW_REQUIRED"
    else:
        classification = "UNRESOLVED"
    blockers = [] if mandatory else ["INDEPENDENT_CONNECTOR_EVIDENCE_INCOMPLETE"]
    if has_conflict:
        blockers.append("CONNECTOR_IDENTITY_CONFLICT")
    return {
        "classification": classification,
        "score": round(score, 4),
        "factors": factors,
        "blockers": blockers,
        "gate_admitted": False,
    }


def build_connector_matches(
    rows: list[dict[str, str]],
    reviews: dict[int, tuple[dict[str, Any], str]],
    bulk_pages: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source_by_page = {int(row["page"]): row for row in rows}
    drawing_page_counts = Counter(row["drawing_stem"] for row in rows)
    candidates: list[dict[str, Any]] = []
    for page, (review, review_path) in reviews.items():
        source_row = source_by_page.get(page, {})
        drawing = source_row.get("drawing_stem", review.get("drawing_number"))
        routes_by_line: dict[str, list[dict[str, Any]]] = {}
        for route in review.get("routes", []):
            line_key = normalized_identifier(route.get("line_identifier"))
            if line_key:
                routes_by_line.setdefault(line_key, []).append(route)
        for connector in review.get("off_page_connectors", []):
            line = connector.get("line_identifier")
            line_key = normalized_identifier(line)
            route_matches = routes_by_line.get(line_key or "", [])
            services = {route.get("service") for route in route_matches if route.get("service")}
            target_drawing = canonical_drawing_reference(connector.get("other_drawing"))
            candidates.append(
                {
                    "candidate_id": f"p{page}:connector:{connector.get('id')}",
                    "page": page,
                    "drawing_number": drawing,
                    "other_drawing": target_drawing,
                    "other_drawing_raw": connector.get("other_drawing"),
                    "line_number": line,
                    "service": next(iter(services)) if len(services) == 1 else None,
                    "direction": connector.get("direction"),
                    "equipment": connector.get("other_item"),
                    "source_kind": "PID",
                    "source_pdf": source_row.get("source_pdf"),
                    "pdf_page": int(source_row.get("pdf_page", 1)),
                    "target_identity_ambiguous": bool(
                        target_drawing and drawing_page_counts[target_drawing] > 1
                    ),
                    "evidence_methods": ["PERSISTED_SOURCE_REVIEW", "LINE_LIST_ON_SAME_REVIEW"],
                    "confidence": connector.get("confidence"),
                    "source": {
                        "review_file": review_path,
                        "source_regions": connector.get("source_regions", []),
                        "bbox": connector.get("bbox"),
                        "evidence_note": connector.get("evidence_note"),
                    },
                    "classification": "UNRESOLVED",
                    "gate_admitted": False,
                }
            )

    for page_record in bulk_pages:
        page = int(page_record["page"])
        source = page_record.get("source", {})
        for index, entity in enumerate(
            page_record.get("extraction", {}).get("off_page_reference_candidates", []), 1
        ):
            target = canonical_drawing_reference(entity.get("text"))
            candidates.append(
                {
                    "candidate_id": f"p{page}:auto-connector:{index:04d}",
                    "page": page,
                    "drawing_number": page_record.get("drawing_number"),
                    "other_drawing": target,
                    "other_drawing_raw": entity.get("text"),
                    "line_number": None,
                    "service": None,
                    "direction": None,
                    "equipment": None,
                    "source_kind": "PID",
                    "source_pdf": source.get("source_pdf"),
                    "pdf_page": source.get("pdf_page"),
                    "target_identity_ambiguous": bool(
                        target and drawing_page_counts[target] > 1
                    ),
                    "evidence_methods": [entity.get("evidence_method", "OCR_OR_PDF_TEXT")],
                    "confidence": entity.get("confidence"),
                    "source": {
                        "bbox_norm": entity.get("bbox_norm"),
                        "tiles": entity.get("tiles", []),
                        "source_pdf": source.get("source_pdf"),
                        "pdf_page": source.get("pdf_page"),
                    },
                    "classification": "UNRESOLVED",
                    "gate_admitted": False,
                }
            )

    matches: list[dict[str, Any]] = []
    paired: set[str] = set()
    for index, left in enumerate(candidates):
        for right in candidates[index + 1 :]:
            if left["page"] == right["page"]:
                continue
            reciprocal = (
                left.get("other_drawing") == right.get("drawing_number")
                and right.get("other_drawing") == left.get("drawing_number")
            )
            same_line = (
                normalized_identifier(left.get("line_number")) is not None
                and normalized_identifier(left.get("line_number"))
                == normalized_identifier(right.get("line_number"))
            )
            if not reciprocal and not same_line:
                continue
            score = connector_match_score(left, right)
            matches.append(
                {
                    "left": left["candidate_id"],
                    "right": right["candidate_id"],
                    "sources": [left["source"], right["source"]],
                    **score,
                }
            )
            paired.update((left["candidate_id"], right["candidate_id"]))
            if score["classification"] == "AUTO_MATCH_HIGH_CONFIDENCE":
                left["classification"] = right["classification"] = score["classification"]
            elif score["classification"] == "REVIEW_REQUIRED":
                if left["classification"] != "AUTO_MATCH_HIGH_CONFIDENCE":
                    left["classification"] = "REVIEW_REQUIRED"
                if right["classification"] != "AUTO_MATCH_HIGH_CONFIDENCE":
                    right["classification"] = "REVIEW_REQUIRED"
    for candidate in candidates:
        if candidate["candidate_id"] not in paired:
            matches.append(
                {
                    "left": candidate["candidate_id"],
                    "right": None,
                    "classification": "UNRESOLVED",
                    "score": 0.0,
                    "factors": {},
                    "blockers": ["NO_RECIPROCAL_CONNECTOR_CANDIDATE"],
                    "source": candidate["source"],
                }
            )
    return candidates, matches


def build_prior_graph(reports: dict[int, dict[str, Any]], reviews: dict[int, tuple[dict[str, Any], str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    for page, entry in sorted(reports.items()):
        result = entry["page_result"]
        report_path = entry["report"]
        for node in result.get("admitted_nodes", []):
            eid = str(node.get("id", ""))
            if not eid:
                continue
            nodes[node_id(page, eid)] = {
                "id": node_id(page, eid), "original_id": eid, "page": page,
                "label": node.get("tag") or node.get("id"), "kind": node.get("kind"),
                "category": node.get("category"), "page_state": PARTIAL,
                "provenance": {"gate_report": report_path, "evidence_note": node.get("evidence_note")},
            }
        route_lookup = {}
        if page in reviews:
            review, review_path = reviews[page]
            route_lookup = {r["id"]: r for r in review.get("routes", [])}
            endpoint_lookup = {e["id"]: e for e in review.get("discovered_endpoints", [])}
            for edge in result.get("edges", []):
                for eid in (edge.get("from"), edge.get("to")):
                    if not eid:
                        continue
                    key = node_id(page, str(eid))
                    if key not in nodes:
                        ep = endpoint_lookup.get(eid, {})
                        prov_ep = next((p for p in edge.get("provenance", {}).get("endpoints", []) if p.get("id") == eid), {})
                        nodes[key] = {"id": key, "original_id": eid, "page": page,
                                      "label": ep.get("tag", prov_ep.get("tag", eid)),
                                      "kind": ep.get("kind", prov_ep.get("kind")),
                                      "category": ep.get("category", prov_ep.get("category")),
                                      "page_state": PARTIAL,
                                      "provenance": {"review": review_path, "gate_report": report_path,
                                                     "evidence_note": ep.get("evidence_note", prov_ep.get("evidence_note"))}}
                route = route_lookup.get(edge.get("route_id"), {})
                edges.append({
                    "id": f"p{page}:{edge.get('route_id') or edge.get('type')}",
                    "page": page, "type": edge.get("type"), "from": node_id(page, str(edge.get("from"))),
                    "to": node_id(page, str(edge.get("to"))), "status": edge.get("status", "UNRESOLVED"),
                    "declared_type": edge.get("declared_type"),
                    "confidence": route.get("semantic_edge_candidate", {}).get("confidence", route.get("confidence")),
                    "source_page_state": PARTIAL,
                    "provenance": {"gate_report": report_path, "review": review_path,
                                   "route_id": edge.get("route_id"), "line_identifier": route.get("line_identifier"),
                                   "service": route.get("service"), "orientation": route.get("orientation"),
                                   "evidence_note": route.get("evidence_note") or edge.get("provenance", {}).get("evidence_note")},
                })
        else:
            # Gate results lacking a page review are retained with gate-provided endpoint provenance.
            for edge in result.get("edges", []):
                for eid in (edge.get("from"), edge.get("to")):
                    key = node_id(page, str(eid))
                    if key not in nodes:
                        ep = next((p for p in edge.get("provenance", {}).get("endpoints", []) if p.get("id") == eid), {})
                        nodes[key] = {"id": key, "original_id": eid, "page": page, "label": ep.get("tag", eid),
                                      "kind": ep.get("kind"), "category": ep.get("category"), "page_state": PARTIAL,
                                      "provenance": {"gate_report": report_path, "evidence_note": ep.get("evidence_note")}}
                edges.append({"id": f"p{page}:{edge.get('route_id') or edge.get('type')}", "page": page,
                              "type": edge.get("type"), "from": node_id(page, str(edge.get("from"))),
                              "to": node_id(page, str(edge.get("to"))), "status": edge.get("status", "UNRESOLVED"),
                              "declared_type": edge.get("declared_type"), "confidence": edge.get("provenance", {}).get("confidence"),
                              "source_page_state": PARTIAL, "provenance": {"gate_report": report_path, "gate_edge": edge}})
    # Preserve candidate routes without inventing endpoint nodes or edges.
    for page, (review, review_path) in reviews.items():
        existing_ids = {e["id"] for e in edges if e["page"] == page}
        gate = reports.get(page, {}).get("page_result", {})
        edge_status = {e.get("route_id"): e for e in gate.get("edges", [])}
        for route in review.get("routes", []):
            rid = route["id"]
            if f"p{page}:{rid}" in existing_ids:
                continue
            src, dst = route.get("source_endpoint"), route.get("target_endpoint")
            for eid in (src, dst):
                if eid:
                    key = node_id(page, str(eid))
                    nodes.setdefault(key, {"id": key, "original_id": eid, "page": page, "label": eid,
                                           "kind": None, "category": None, "page_state": PARTIAL,
                                           "provenance": {"review": review_path}})
            gated = edge_status.get(rid, {})
            edges.append({"id": f"p{page}:{rid}", "page": page,
                          "type": gated.get("type", (route.get("semantic_edge_candidate") or {}).get("type")),
                          "from": node_id(page, str(src)) if src else None,
                          "to": node_id(page, str(dst)) if dst else None,
                          "status": gated.get("status", "UNRESOLVED"), "declared_type": (route.get("semantic_edge_candidate") or {}).get("type"),
                          "confidence": route.get("confidence"), "source_page_state": PARTIAL,
                          "provenance": {"review": review_path, "route_id": rid, "line_identifier": route.get("line_identifier"),
                                         "service": route.get("service"), "orientation": route.get("orientation"),
                                         "evidence_note": route.get("evidence_note")}})
    # Older, explicitly approved U-32 P&ID subsets are retained from their
    # authoritative manifest and extraction. They remain PARTIAL page coverage.
    approved_path = ROOT / "U-32/pid_only/approved_manifest.corrected.json"
    if approved_path.exists():
        manifest = load_json(approved_path)
        if manifest.get("pfd_inputs_used") is not False:
            raise RuntimeError("Refusing to import graph material without P&ID-only provenance")
        for item in manifest.get("queue", []):
            if item.get("disposition") != "TOPOLOGY_APPROVED" or item.get("graph_approved") is not True:
                continue
            page = int(item["page_number"])
            extraction_path = ROOT / "U-32/pid_only/extract" / f"page_{page:03d}.json"
            if not extraction_path.exists():
                continue
            extraction = load_json(extraction_path)
            source_rel = extraction_path.relative_to(ROOT).as_posix()
            entity_groups = ("equipment", "components", "instruments", "boundaries", "off_page_connectors")
            for group in entity_groups:
                for entity in extraction.get(group, []):
                    eid = str(entity.get("id") or entity.get("tag") or "")
                    if not eid:
                        continue
                    key = node_id(page, eid)
                    nodes.setdefault(key, {
                        "id": key, "original_id": eid, "page": page,
                        "label": entity.get("tag") or entity.get("name") or eid,
                        "kind": entity.get("kind"), "category": group,
                        "page_state": PARTIAL,
                        "provenance": {"approved_manifest": "U-32/pid_only/approved_manifest.corrected.json",
                                       "extraction": source_rel, "notes": entity.get("notes")},
                    })
            endpoint_groups = ("equipment", "components", "instruments", "boundaries")
            endpoint_ids = {str(x.get("id")) for group in endpoint_groups for x in extraction.get(group, [])}
            for line in extraction.get("lines", []):
                src, dst = line.get("from"), line.get("to")
                if not src or not dst:
                    continue
                for eid in (src, dst):
                    key = node_id(page, str(eid))
                    if key not in nodes:
                        nodes[key] = {"id": key, "original_id": eid, "page": page, "label": eid,
                                      "kind": None, "category": "endpoint_reference", "page_state": PARTIAL,
                                      "provenance": {"approved_manifest": "U-32/pid_only/approved_manifest.corrected.json",
                                                     "extraction": source_rel}}
                rel = "FLOWS_TO" if line.get("flow_direction") == "shown" else "CONNECTED_TO"
                edges.append({
                    "id": f"p{page}:legacy:{line.get('id')}", "page": page, "type": rel, "from": node_id(page, str(src)),
                    "to": node_id(page, str(dst)), "status": "ADMITTED",
                    "declared_type": rel, "confidence": line.get("confidence"),
                    "source_page_state": PARTIAL,
                    "provenance": {"approved_manifest": "U-32/pid_only/approved_manifest.corrected.json",
                                   "extraction": source_rel, "line_id": line.get("id"),
                                   "line_number": line.get("line_number"), "service": line.get("service"),
                                   "evidence_note": line.get("notes"), "flow_direction": line.get("flow_direction")},
                })
    # Drop malformed or dangling edges rather than emitting them.
    node_keys = set(nodes)
    edges = [e for e in edges if e.get("from") in node_keys and e.get("to") in node_keys]
    unique = {}
    for edge in edges:
        unique[edge["id"]] = edge
    return list(nodes.values()), list(unique.values())


def bulk_nodes_and_candidates(allowed_pages: set[int]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    nodes, routes, queue = [], [], []
    for data in load_page_records(allowed_pages):
        page = data.get("page")
        if data.get("page_state") == NOT_PROCESSED:
            queue.append({"id": f"p{page}:page-failure", "page": page, "blocker_type": "processing_failure",
                          "detail": data.get("error", "Page was not processed"), "source": data.get("source", {})})
            continue
        for entity in data.get("extraction", {}).get("entities", []):
            eid = f"p{page}:auto:{entity['kind']}:{entity['text']}"
            nodes.append({"id": eid, "original_id": entity["text"], "page": page, "label": entity["text"],
                          "kind": entity["kind"], "category": entity["kind"], "page_state": data["page_state"],
                          "confidence": entity["confidence"], "geometry_status": "APPROXIMATE",
                          "source": {"source_pdf": data["source"]["source_pdf"], "pdf_page": data["source"]["pdf_page"],
                                     "source_tile": entity.get("tiles"), "bbox_norm": entity.get("bbox_norm"),
                                     "method": entity.get("evidence_method")}})
        tiles = data.get("render", {}).get("tiles", [])
        for index, hint in enumerate(data.get("topology", {}).get("geometric_line_hints", []), 1):
            bbox = hint.get("bbox_norm")
            hint_tiles = []
            if isinstance(bbox, list) and len(bbox) == 4:
                hint_tiles = [
                    tile.get("name")
                    for tile in tiles
                    if tile.get("norm")
                    and tile["norm"][0] <= bbox[2] and tile["norm"][2] >= bbox[0]
                    and tile["norm"][1] <= bbox[3] and tile["norm"][3] >= bbox[1]
                ]
            hint_id = f"p{page}:auto:geometry:{index:04d}"
            method = hint.get("evidence_method", "unknown")
            nodes.append({
                "id": hint_id,
                "original_id": hint_id,
                "page": page,
                "label": f"{hint.get('orientation', 'unknown')} coarse line run",
                "kind": "coarse_line_geometry",
                "category": "route_geometry_hint",
                "page_state": data["page_state"],
                "confidence": hint.get("confidence"),
                "geometry_status": "APPROXIMATE",
                "gate_admitted": False,
                "blockers": ["No endpoint, junction, crossing, or continuity proof."],
                "source": {
                    "source_pdf": data["source"]["source_pdf"],
                    "pdf_page": data["source"]["pdf_page"],
                    "source_tile": hint_tiles,
                    "bbox_norm": bbox,
                    "evidence_method": method,
                    "approx_length_px": hint.get("approx_length_px"),
                },
            })
            queue.append({
                "id": hint_id,
                "page": page,
                "blocker_type": "uncertain_route_geometry",
                "detail": "Coarse raster line run is a geometry hint only; no route continuity or connectivity is asserted.",
                "source": {
                    "source_pdf": data["source"]["source_pdf"],
                    "pdf_page": data["source"]["pdf_page"],
                    "tile": hint_tiles,
                    "bbox_norm": bbox,
                    "evidence_method": method,
                },
                "confidence": hint.get("confidence"),
                "gate_admitted": False,
            })
        routes.extend(data.get("topology", {}).get("route_candidates", []))
        for route in data.get("topology", {}).get("route_candidates", []):
            queue.append({"id": route["id"], "page": page, "blocker_type": "uncertain_endpoint_association",
                          "detail": "; ".join(route["blockers"]), "source": route["source"], "confidence": route["confidence"]})
        for blocker in data.get("blockers", []):
            queue.append({"id": f"p{page}:{blocker['type']}", "page": page, "blocker_type": blocker["type"],
                          "detail": blocker["detail"], "source": {"source_pdf": data["source"]["source_pdf"],
                                                                   "pdf_page": data["source"]["pdf_page"]}})
        for issue in data.get("review_issues", []):
            if issue.get("type") == "unreadable_text":
                continue
            queue.append({
                "id": f"p{page}:issue:{len(queue) + 1:05d}",
                "page": page,
                "blocker_type": issue.get("type", "review_required"),
                "detail": issue.get("detail") or issue.get("text") or issue.get("candidate") or "Unresolved source evidence",
                "source": {
                    "source_pdf": data.get("source", {}).get("source_pdf"),
                    "pdf_page": data.get("source", {}).get("pdf_page"),
                    "tile": issue.get("tile"),
                    "bbox_norm": issue.get("bbox_norm"),
                    "evidence_method": issue.get("evidence_method"),
                },
                "confidence": issue.get("confidence"),
            })
        unreadable_count = data.get("extraction", {}).get("unreadable_text_run_count", 0)
        if unreadable_count:
            evidence = data.get("extraction", {}).get("unreadable_text_evidence", [])
            if evidence:
                for index, item in enumerate(evidence, 1):
                    queue.append({
                        "id": f"p{page}:unreadable-text:{index:04d}",
                        "page": page,
                        "blocker_type": "unreadable_text",
                        "detail": item.get("text_sample", "Rejected source text"),
                        "source": {
                            "source_pdf": data["source"]["source_pdf"],
                            "pdf_page": data["source"]["pdf_page"],
                            "tile": item.get("tile"),
                            "bbox_norm": item.get("bbox_norm"),
                            "evidence_method": item.get("evidence_method"),
                        },
                        "confidence": item.get("confidence", 0.0),
                    })
                if unreadable_count > len(evidence):
                    queue.append({
                        "id": f"p{page}:unreadable-text:overflow",
                        "page": page,
                        "blocker_type": "unreadable_text",
                        "detail": f"{unreadable_count - len(evidence)} additional rejected text runs have no retained coordinates.",
                        "source": {
                            "source_pdf": data["source"]["source_pdf"],
                            "pdf_page": data["source"]["pdf_page"],
                        },
                        "confidence": 0.0,
                    })
            else:
                queue.append({
                    "id": f"p{page}:unreadable-text",
                    "page": page,
                    "blocker_type": "unreadable_text",
                    "detail": f"{unreadable_count} text-layer runs were rejected; source text remains unresolved.",
                    "source": {
                        "source_pdf": data["source"]["source_pdf"],
                        "pdf_page": data["source"]["pdf_page"],
                    },
                    "confidence": 0.0,
                })
        for index, note in enumerate(data.get("extraction", {}).get("notes_interlock_candidates", []), 1):
            queue.append({
                "id": f"p{page}:note-interlock:{index:04d}",
                "page": page,
                "blocker_type": "note_interlock_semantic_review",
                "detail": note.get("text", "Unclassified note/interlock text candidate"),
                "source": {
                    "source_pdf": data.get("source", {}).get("source_pdf"),
                    "pdf_page": data.get("source", {}).get("pdf_page"),
                    "tile": note.get("tile"),
                    "bbox_norm": note.get("bbox_norm", note.get("bbox")),
                    "evidence_method": note.get("evidence_method", note.get("source")),
                },
                "confidence": note.get("confidence", note.get("conf")),
            })
        for index, boundary in enumerate(data.get("extraction", {}).get("boundary_service_candidates", []), 1):
            candidate_id = f"p{page}:auto:boundary-service:{index:04d}"
            nodes.append({
                "id": candidate_id,
                "original_id": candidate_id,
                "page": page,
                "label": boundary.get("text", ""),
                "kind": "boundary_or_service_flag",
                "category": "boundary_service_candidate",
                "page_state": data["page_state"],
                "confidence": boundary.get("confidence", boundary.get("conf")),
                "geometry_status": "APPROXIMATE",
                "gate_admitted": False,
                "source": {
                    "source_pdf": data["source"]["source_pdf"],
                    "pdf_page": data["source"]["pdf_page"],
                    "source_tile": boundary.get("tile"),
                    "bbox_norm": boundary.get("bbox_norm", boundary.get("bbox")),
                    "evidence_method": boundary.get("evidence_method", boundary.get("source")),
                },
            })
            queue.append({
                "id": candidate_id,
                "page": page,
                "blocker_type": "boundary_service_context_review",
                "detail": boundary.get("text", ""),
                "source": {
                    "source_pdf": data["source"]["source_pdf"],
                    "pdf_page": data["source"]["pdf_page"],
                    "tile": boundary.get("tile"),
                    "bbox_norm": boundary.get("bbox_norm", boundary.get("bbox")),
                    "evidence_method": boundary.get("evidence_method", boundary.get("source")),
                },
                "confidence": boundary.get("confidence", boundary.get("conf")),
                "gate_admitted": False,
            })
        issues = data.get("review_issues", [])
        title_candidates = [
            item.get("text", "").strip()
            for item in data.get("extraction", {}).get("title_block_candidates", [])
            if item.get("text", "").strip()
        ]
        canonical_drawing = Path(data["source"]["source_pdf"]).stem
        if not title_candidates or canonical_drawing not in title_candidates:
            queue.append({
                "id": f"p{page}:title-identity",
                "page": page,
                "blocker_type": "title_block_canonical_identity_conflict",
                "detail": "Title-block identity is unreadable or does not exactly match the canonical source stem.",
                "source": {
                    "source_pdf": data["source"]["source_pdf"],
                    "pdf_page": data["source"]["pdf_page"],
                    "candidates": title_candidates,
                },
            })
        if not any(x.get("type") == "junction_crossing_ambiguity" for x in issues):
            queue.append({"id": f"p{page}:junction-ambiguity", "page": page,
                          "blocker_type": "junction_crossing_ambiguity",
                          "detail": "Automatic geometry does not resolve tees vs hops/crossings/manifolds.",
                          "source": {"source_pdf": data["source"]["source_pdf"], "pdf_page": data["source"]["pdf_page"]}})
        if data.get("topology", {}).get("route_candidates") and not any(
                x.get("type") == "unclear_arrow_direction" for x in issues):
            queue.append({"id": f"p{page}:unclear-arrow-direction", "page": page,
                          "blocker_type": "unclear_arrow_direction",
                          "detail": "Flow direction is not asserted by OCR line-label or coarse geometry candidates.",
                          "source": {"source_pdf": data["source"]["source_pdf"], "pdf_page": data["source"]["pdf_page"]}})
        if not any(x.get("type") == "unreadable_line_number" for x in issues):
            queue.append({"id": f"p{page}:unreadable-line-number", "page": page,
                          "blocker_type": "unreadable_line_number",
                          "detail": "Line numbers not confidently extracted remain unresolved; OCR absence is not evidence that no line exists.",
                          "source": {"source_pdf": data["source"]["source_pdf"], "pdf_page": data["source"]["pdf_page"]}})
        refs = [x for x in data.get("extraction", {}).get("entities", []) if x.get("kind") == "off_page_reference"]
        for ref in refs:
            queue.append({"id": f"p{page}:connector:{ref['text']}:{len(queue)}", "page": page,
                          "blocker_type": "connector_conflict",
                          "detail": "Printed off-page drawing reference is a candidate only; reciprocal line/service/direction match is not established.",
                          "source": {"source_pdf": data["source"]["source_pdf"], "pdf_page": data["source"]["pdf_page"],
                                     "tile": ref.get("tiles"), "bbox_norm": ref.get("bbox_norm")}})
    return nodes, routes, queue


def load_page_records(allowed_pages: set[int] | None = None) -> list[dict[str, Any]]:
    pages = []
    for path in sorted(OUT.glob("page_*.json")):
        page = load_json(path)
        if allowed_pages is not None and int(page.get("page", -1)) not in allowed_pages:
            continue
        if page.get("category") not in {"pids-process", "pids-utilities"}:
            continue
        pages.append(page)
    return pages


def connector_match_analysis(
    reviews: dict[int, tuple[dict[str, Any], str]],
    source_rows: list[dict[str, str]],
    bulk_pages: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Counter]:
    candidates, matches = build_connector_matches(source_rows, reviews, bulk_pages)
    return candidates, matches, Counter(match["classification"] for match in matches)


def standalone_html(twin: dict[str, Any]) -> str:
    data = json.dumps(twin, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    title = "U-32 Digital Twin — current evidence-backed view"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
:root{{color-scheme:light dark;--bg:#101820;--panel:#172733;--ink:#e7f0f5;--muted:#a9bac5;--accent:#65c7bb;--warn:#ffcc66}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px system-ui, sans-serif}}
header{{padding:16px 22px;background:#0b141a;position:sticky;top:0;z-index:2;border-bottom:1px solid #334956}}
h1{{font-size:20px;margin:0 0 8px}}nav button,button,select,input{{font:inherit;color:inherit;background:var(--panel);border:1px solid #49616d;border-radius:5px;padding:7px 10px;margin:3px}}
nav button{{cursor:pointer}}main{{padding:18px;max-width:1600px;margin:auto}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}}
.card,section{{background:var(--panel);border:1px solid #334956;border-radius:7px;padding:12px;margin:10px 0}}
.muted{{color:var(--muted)}}.pill{{display:inline-block;padding:3px 7px;border-radius:10px;background:#314653;margin:2px}}
table{{border-collapse:collapse;width:100%;font-size:12px}}th,td{{padding:6px;border-bottom:1px solid #405662;text-align:left;vertical-align:top}}
a{{color:var(--accent)}}svg{{width:100%;height:520px;background:#0b141a;border-radius:7px}}.process{{stroke:#72cdbf;stroke-width:2}}.signal{{stroke:#f6cb68;stroke-width:2;stroke-dasharray:6 5}}
.interlock{{stroke:#ff8294;stroke-width:2;stroke-dasharray:2 4}}.apc{{stroke:#b69cff;stroke-width:2;stroke-dasharray:8 3}}
.node{{fill:#183c46;stroke:#8bd5d0;stroke-width:2}}.node-label{{fill:#fff;font-size:10px}}.hidden{{display:none}}
</style></head><body>
<header><h1>{html.escape(title)}</h1><div id="summary" class="muted"></div>
<nav><button data-tab="process">Process</button><button data-tab="detail">Detailed</button><button data-tab="coverage">Coverage</button><button data-tab="apc">APC</button><button data-tab="ask">Ask the plant</button></nav>
</header><main>
<section id="process"><h2>Process projection</h2><p class="muted">Only relationships admitted by persisted review/gate evidence are drawn. Auto-extracted candidates are not represented as connected process edges.</p><div id="processStats" class="grid"></div><svg id="network" role="img" aria-label="Validated process network"></svg></section>
<section id="detail" class="hidden"><h2>Detailed evidence graph</h2><p class="muted">Includes reviewed candidates and deterministic OCR/geometry hints; approximate positions are never native-measured. Green solid = physical/process; yellow dashed = signal/control; rose dotted = interlock/C&amp;E; violet dash = APC.</p><input id="filter" placeholder="Filter label, page or type"><svg id="detailNetwork" role="img" aria-label="Detailed validated evidence network"></svg><div id="details"></div></section>
<section id="coverage" class="hidden"><h2>Page coverage</h2><p>Automatic processing is not manual full review. States are preserved from persisted evidence.</p><div id="coverageStats" class="grid"></div><h3>Source-backed section/subsection candidates</h3><div id="sections"></div><h3>Service legend candidates</h3><div id="services"></div><table><thead><tr><th>Page</th><th>Drawing</th><th>Class</th><th>State</th><th>Source</th></tr></thead><tbody id="coverageRows"></tbody></table></section>
<section id="apc" class="hidden"><h2>APC</h2><p>APC tab and graph binding retained. No APC relationships are inferred by the deterministic bulk pipeline.</p><div id="apcBinding"></div></section>
<section id="ask" class="hidden"><h2>Ask the plant</h2><label>Question <input id="question" style="width:min(70%,700px)" placeholder="Ask about persisted U-32 evidence"></label><button id="askButton">Search evidence</button><pre id="answer"></pre><p class="muted">Offline search over embedded evidence labels and provenance; not a language model.</p></section>
</main>
<script id="twin-data" type="application/json">{data}</script>
<script>
const D=JSON.parse(document.getElementById('twin-data').textContent);
const q=s=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
const counts=(arr,key)=>arr.reduce((o,x)=>(o[x[key]||'UNKNOWN']=(o[x[key]||'UNKNOWN']||0)+1,o),{{}});
q('#summary').textContent=`Pages ${{D.coverage.length}} · Evidence nodes ${{D.detailed_graph.nodes.length}} · evidence edges ${{D.detailed_graph.edges.length}} · admitted process edges ${{D.process_projection.edges.length}} · review queue ${{D.review_queue.length}}`;
function cards(el,obj){{q(el).innerHTML=Object.entries(obj).map(([k,v])=>`<div class="card"><b>${{esc(k)}}</b><br>${{v}}</div>`).join('')}}
cards('#processStats',{{'Projection nodes':D.process_projection.nodes.length,'Admitted process edges':D.process_projection.edges.length,'Auto page candidates':D.auto_route_candidates.length,'Review blockers':D.review_queue.length}});
const covCounts=counts(D.coverage,'html_coverage_state'); cards('#coverageStats',covCounts);
q('#coverageRows').innerHTML=D.coverage.map(x=>`<tr><td>${{x.page}}</td><td>${{esc(x.drawing_number)}}</td><td>${{esc(x.category)}}</td><td>${{esc(x.html_coverage_state)}}<br><small>${{esc(x.page_state)}}</small></td><td><a href="${{esc(x.source_pdf)}}#page=${{x.pdf_page}}" target="_blank" rel="noopener">${{esc(x.source_pdf)}} #page=${{x.pdf_page}}</a></td></tr>`).join('');
function evidenceTable(items){{return items.length?`<table><thead><tr><th>Candidate</th><th>Page / drawing</th><th>Confidence</th><th>Evidence</th></tr></thead><tbody>${{items.map(x=>`<tr><td>${{esc(x.text)}}</td><td>${{x.page}} / ${{esc(x.drawing_number)}}</td><td>${{x.confidence??'not scored'}}</td><td><a href="${{esc(x.source_pdf)}}#page=${{x.pdf_page}}" target="_blank" rel="noopener">${{esc(x.source_pdf)}} #page=${{x.pdf_page}}</a> · ${{esc(x.evidence_method||'unknown')}}</td></tr>`).join('')}}</tbody></table>`:'No machine-readable source-backed candidates persisted.'}}
q('#sections').innerHTML=evidenceTable(D.source_backed_sections_subsections);
q('#services').innerHTML=evidenceTable(D.source_backed_service_legend);
q('#apcBinding').textContent=`Graph binding: ${{D.apc_binding}}`;
function draw(){{const svg=q('#network'), ns='http://www.w3.org/2000/svg';svg.innerHTML='<defs><marker id="flow-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#72cdbf"/></marker></defs>';const nodes=D.process_projection.nodes.slice(0,120), edges=D.process_projection.edges;
const pos=new Map(nodes.map((n,i)=>[n.id,[50+(i%10)*150,45+Math.floor(i/10)*70]]));
for(const e of edges){{const a=pos.get(e.from),b=pos.get(e.to);if(!a||!b)continue;const l=document.createElementNS(ns,'line');l.setAttribute('x1',a[0]);l.setAttribute('y1',a[1]);l.setAttribute('x2',b[0]);l.setAttribute('y2',b[1]);l.setAttribute('class',/SIGNAL|CONTROL/.test(e.type)?'signal':'process');if(e.type==='FLOWS_TO')l.setAttribute('marker-end','url(#flow-arrow)');svg.appendChild(l)}}
for(const n of nodes){{const p=pos.get(n.id),c=document.createElementNS(ns,'circle');c.setAttribute('cx',p[0]);c.setAttribute('cy',p[1]);c.setAttribute('r','13');c.setAttribute('class','node');svg.appendChild(c);const t=document.createElementNS(ns,'text');t.setAttribute('x',p[0]+16);t.setAttribute('y',p[1]+4);t.setAttribute('class','node-label');t.textContent=n.label;svg.appendChild(t)}}}}
draw();
function drawDetailed(){{const svg=q('#detailNetwork'),ns='http://www.w3.org/2000/svg';svg.innerHTML='<defs><marker id="flow-arrow-detail" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#72cdbf"/></marker></defs>';const nodes=D.detailed_graph.nodes.slice(0,90),edges=D.detailed_graph.edges.filter(e=>e.status==='ADMITTED').slice(0,180),pos=new Map(nodes.map((n,i)=>[n.id,[50+(i%9)*165,40+Math.floor(i/9)*65]]));
for(const e of edges){{const a=pos.get(e.from),b=pos.get(e.to);if(!a||!b)continue;const l=document.createElementNS(ns,'line');l.setAttribute('x1',a[0]);l.setAttribute('y1',a[1]);l.setAttribute('x2',b[0]);l.setAttribute('y2',b[1]);const t=String(e.type||'').toUpperCase();l.setAttribute('class',/INTERLOCK|TRIP|C_AND_E/.test(t)?'interlock':/APC/.test(t)?'apc':/SIGNAL|CONTROL|MEASURE|ACTUATE/.test(t)?'signal':'process');if(t==='FLOWS_TO')l.setAttribute('marker-end','url(#flow-arrow-detail)');svg.appendChild(l)}}for(const n of nodes){{const p=pos.get(n.id),c=document.createElementNS(ns,'circle');c.setAttribute('cx',p[0]);c.setAttribute('cy',p[1]);c.setAttribute('r',11);c.setAttribute('class','node');svg.appendChild(c);const t=document.createElementNS(ns,'text');t.setAttribute('x',p[0]+13);t.setAttribute('y',p[1]+4);t.setAttribute('class','node-label');t.textContent=n.label;svg.appendChild(t)}}}}
drawDetailed();
function renderDetails(filter=''){{const term=filter.toLowerCase(), nodes=D.detailed_graph.nodes.filter(n=>JSON.stringify(n).toLowerCase().includes(term)).slice(0,250), edges=D.detailed_graph.edges.filter(e=>JSON.stringify(e).toLowerCase().includes(term)).slice(0,250), routes=D.auto_route_candidates.filter(r=>JSON.stringify(r).toLowerCase().includes(term)).slice(0,100);
q('#details').innerHTML=`<h3>Nodes (${{nodes.length}} shown)</h3><table><tr><th>Node</th><th>Kind</th><th>Page</th><th>State / geometry</th><th>Source</th></tr>${{nodes.map(n=>`<tr><td>${{esc(n.label)}}</td><td>${{esc(n.kind)}}</td><td>${{n.page}}</td><td>${{esc(n.page_state)}} / ${{esc(n.geometry_status)}}</td><td>${{esc(JSON.stringify(n.source||n.provenance||{{}}))}}</td></tr>`).join('')}}</table><h3>Evidence edges (${{edges.length}} shown)</h3><table><tr><th>Type</th><th>From → To</th><th>State</th><th>Provenance</th></tr>${{edges.map(e=>`<tr><td>${{esc(e.type)}}</td><td>${{esc(e.from)}} → ${{esc(e.to)}}</td><td>${{esc(e.status)}}</td><td>${{esc(JSON.stringify(e.provenance))}}</td></tr>`).join('')}}</table><h3>Automatic route-label candidates (${{routes.length}} shown)</h3><table><tr><th>Line label</th><th>Page</th><th>Confidence</th><th>Blocker</th></tr>${{routes.map(r=>`<tr><td>${{esc(r.line_identifier_candidate)}}</td><td>${{r.page}}</td><td>${{r.confidence}}</td><td>${{esc(r.blockers.join('; '))}}</td></tr>`).join('')}}</table>`}}
renderDetails();q('#filter').addEventListener('input',e=>renderDetails(e.target.value));
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{{document.querySelectorAll('main section').forEach(s=>s.classList.toggle('hidden',s.id!==b.dataset.tab));}});
q('#askButton').onclick=()=>{{const term=q('#question').value.toLowerCase();const found=D.detailed_graph.nodes.filter(n=>JSON.stringify(n).toLowerCase().includes(term)).slice(0,10);q('#answer').textContent=found.length?JSON.stringify(found,null,2):'No exact evidence-label match. Unresolved questions require P&ID review.'}};
</script></body></html>"""


def main() -> int:
    rows = load_source_rows()
    reports = previous_reports()
    reviews = previous_reviews()
    old_pages = legacy_pages()
    pid_pages = {int(row["page"]) for row in rows}
    reports = {page: report for page, report in reports.items() if page in pid_pages}
    reviews = {page: review for page, review in reviews.items() if page in pid_pages}
    coverage = page_coverage(rows, reports, reviews, old_pages)
    old_nodes, old_edges = build_prior_graph(reports, reviews)
    auto_nodes, auto_routes, queue = bulk_nodes_and_candidates(pid_pages)
    bulk_pages = load_page_records(pid_pages)
    connector_candidates, connector_matches, connector_counts = connector_match_analysis(
        reviews, rows, bulk_pages
    )
    for i, match in enumerate(connector_matches, 1):
        if match["classification"] != "AUTO_MATCH_HIGH_CONFIDENCE":
            queue.append({"id": f"connector-match:{i:05d}", "page": None,
                          "blocker_type": "connector_conflict" if match["classification"] == "REVIEW_REQUIRED" else "connector_unresolved",
                          "detail": json.dumps(match, ensure_ascii=False),
                          "confidence": match.get("score", 0.0), "source": match.get("sources", match.get("source"))})
    for path in sorted((ROOT / "U-32/pid_only/route_first/batch_b/regions").glob("page_*_cross_sheet_resolution_queue.json")):
        try:
            data = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        for item in data.get("items", []):
            if item.get("status", "").upper() in {"OPEN", "DEFERRED", "UNRESOLVED"} or data.get("queue_status", "").startswith("DEFERRED"):
                queue.append({"id": item.get("queue_id", f"{path.stem}:{len(queue)}"),
                              "page": data.get("source_page"), "blocker_type": "connector_conflict",
                              "detail": item.get("description") or "; ".join(item.get("open_discrepancies", [])) or item.get("candidate_partner", "Deferred cross-sheet candidate"),
                              "source": {"file": path.relative_to(ROOT).as_posix(), "supporting_evidence": item.get("supporting_two_sided_evidence", [])}})
    detailed_nodes = old_nodes + auto_nodes
    detailed_graph = {
        "schema_version": "u32-detailed-evidence-graph-v1",
        "generated_at_utc": VERSION,
        "source_scope": {"source_map_page_records": len(rows), "categories": dict(Counter(r["category"] for r in rows)),
                         "pfd_derived_topology": 0, "u34_imported_engineering_content": 0},
        "nodes": detailed_nodes,
        "edges": old_edges,
        "auto_route_candidates": auto_routes,
        "connector_candidates": connector_candidates,
        "connector_match_decisions": connector_matches,
        "note": "Only persisted frozen-gate evidence is marked admitted. Bulk OCR and line-geometry hypotheses have no semantic edge and are not admitted.",
    }
    node_ids = {n["id"] for n in detailed_nodes}
    dangling = [e["id"] for e in old_edges if e.get("from") not in node_ids or e.get("to") not in node_ids]
    missing_provenance = [e["id"] for e in old_edges if not e.get("provenance")]
    if dangling:
        raise RuntimeError(f"dangling graph edges: {dangling[:10]}")
    if missing_provenance:
        raise RuntimeError(f"edges without provenance: {missing_provenance[:10]}")
    if len(node_ids) != len(detailed_nodes):
        raise RuntimeError("duplicate node IDs in detailed evidence graph")
    edge_ids = [edge.get("id") for edge in old_edges]
    if len(edge_ids) != len(set(edge_ids)):
        raise RuntimeError("duplicate edge IDs in detailed evidence graph")
    # All edge references and provenance have been checked before persistence.
    detailed_graph["edges"] = old_edges
    type_counts = Counter(e.get("type", "UNKNOWN") for e in detailed_graph["edges"] if e.get("status") == "ADMITTED")
    candidate_type_counts = Counter(
        e.get("type", "UNKNOWN")
        for e in detailed_graph["edges"]
        if e.get("status") != "ADMITTED"
    )
    edge_status_counts = Counter(e.get("status", "UNKNOWN") for e in detailed_graph["edges"])
    projection_types = {"FLOWS_TO", "CONNECTED_TO", "SHARES_MANIFOLD_WITH"}
    pipe_node_ids = {
        node["id"] for node in old_nodes
        if str(node.get("kind", "")).replace("_", "").lower() == "pipesegment"
        or str(node.get("category", "")).replace("_", "").lower() == "pipesegment"
    }
    process_edges = [e for e in detailed_graph["edges"] if e.get("status") == "ADMITTED" and e.get("type") in projection_types]
    process_edges = [
        edge for edge in process_edges
        if edge.get("from") not in pipe_node_ids and edge.get("to") not in pipe_node_ids
    ]
    participating = {e["from"] for e in process_edges} | {e["to"] for e in process_edges}
    process_nodes = [n for n in old_nodes if n["id"] in participating]
    pnodes = {n["id"] for n in process_nodes}
    process_edges = [e for e in process_edges if e["from"] in pnodes and e["to"] in pnodes]
    if not {e["id"] for e in process_edges} <= {e["id"] for e in detailed_graph["edges"]}:
        raise RuntimeError("process projection contains an edge absent from detailed evidence")
    if not pnodes <= node_ids:
        raise RuntimeError("process projection contains a node absent from detailed evidence")
    queue_counts = Counter(x["blocker_type"] for x in queue)
    coverage_counts = Counter(x["page_state"] for x in coverage)
    for state in (FULLY_REVIEWED, AUTO_HIGH, AUTO_REVIEW, PARTIAL, UNRESOLVED, NOT_PROCESSED):
        coverage_counts.setdefault(state, 0)
    category_coverage_counts = {
        category: dict(Counter(item["page_state"] for item in coverage if item["category"] == category))
        for category in sorted({item["category"] for item in coverage})
    }
    sections, services = [], []
    section_evidence, service_evidence = [], []
    for data in bulk_pages:
        source = data.get("source", {})
        extraction = data.get("extraction", {})
        for field, labels, records in (
            ("section_subsection_candidates", sections, section_evidence),
            ("service_legend_candidates", services, service_evidence),
        ):
            for raw_item in extraction.get(field, []):
                item = raw_item if isinstance(raw_item, dict) else {
                    "text": str(raw_item),
                    "evidence_method": "pre-existing candidate without captured text coordinates",
                }
                labels.append(item.get("text", ""))
                records.append({
                    **item,
                    "page": data.get("page"),
                    "drawing_number": data.get("drawing_number"),
                    "source_pdf": source.get("source_pdf"),
                    "pdf_page": source.get("pdf_page"),
                    "confidence": item.get("confidence", item.get("conf")),
                    "evidence_method": item.get("evidence_method", item.get("source", "unknown")),
                    "bbox_norm": item.get("bbox_norm", item.get("bbox")),
                    "tile": item.get("tile", item.get("tiles")),
                })
    html_coverage_counts = Counter(item["html_coverage_state"] for item in coverage)
    missing_historical_rasters = []
    for page in (7, 30, 33):
        candidates = (
            ROOT / f"work/U-32/rebuild/pages/page_{page}/page.png",
            ROOT / f"work/U-32/rebuild/pages/page_{page:03d}/page.png",
        )
        if not any(path.exists() for path in candidates):
            missing_historical_rasters.append(page)
    semantic_types = (
        "CONNECTED_TO", "FLOWS_TO", "SIGNAL_TO", "CONTROLS", "MEASURES",
        "ACTUATES", "TRIPS", "INTERLOCKS", "SHARES_MANIFOLD_WITH",
    )
    twin = {
        "schema_version": "u32-integrated-twin-v1",
        "generated_at_utc": VERSION,
        "detailed_graph": detailed_graph,
        "process_projection": {"nodes": process_nodes, "edges": process_edges,
                               "source_edge_ids": [e["id"] for e in process_edges]},
        "auto_route_candidates": auto_routes,
        "coverage": coverage,
        "review_queue": queue,
        "connector_matches": {"counts": dict(connector_counts), "candidates": connector_candidates,
                              "decisions": connector_matches,
                              "note": "Scores use reciprocal drawing references, identical line number, matching service, named equipment, compatible direction, and sheet-aware canonical identity. Match classification is separate from frozen-gate edge admission."},
        "source_backed_sections_subsections": section_evidence,
        "source_backed_service_legend": service_evidence,
        "summary": {
            "coverage_by_state": dict(coverage_counts),
            "coverage_html_by_state": dict(html_coverage_counts),
            "coverage_by_category_and_state": category_coverage_counts,
            "unique_source_pdf_count": len({row.get("source_pdf") for row in rows}),
            "source_file_counts": {
                "process_pids": len(list((ROOT / "work/U-32/incoming/pids-process").glob("*.pdf"))),
                "utility_pids": len(list((ROOT / "work/U-32/incoming/pids-utilities").glob("*.pdf"))),
                "source_map_page_records": len(rows),
                "legacy_manifest_page_records": len(old_pages),
            },
            "detailed_nodes": len(detailed_nodes),
            "detailed_edges": len(detailed_graph["edges"]),
            "detailed_edges_by_status": dict(edge_status_counts),
            "process_projection_nodes": len(process_nodes),
            "process_projection_edges": len(process_edges),
            "process_projection_excluded_pipe_segment_nodes": len(pipe_node_ids),
            "admitted_semantic_edges_by_type": dict(type_counts),
            "candidate_semantic_edges_by_type": dict(candidate_type_counts),
            "semantic_edge_types": {
                kind: {
                    "admitted": type_counts.get(kind, 0),
                    "candidate": candidate_type_counts.get(kind, 0),
                }
                for kind in semantic_types
            },
            "review_queue_by_blocker": dict(queue_counts),
            "connector_match_counts": dict(connector_counts),
            "connector_candidate_count": len(connector_candidates),
            "sections_subsections_candidates": sorted(set(sections)),
            "service_candidates": sorted(set(services)),
            "sections_subsections_evidence_count": len(section_evidence),
            "service_evidence_count": len(service_evidence),
            "boundary_service_candidates": sum(
                len(page.get("extraction", {}).get("boundary_service_candidates", []))
                for page in bulk_pages
            ),
            "notes_interlock_candidates": sum(
                len(page.get("extraction", {}).get("notes_interlock_candidates", []))
                for page in bulk_pages
            ),
            "flow_arrow_candidates": sum(
                len(page.get("extraction", {}).get("flow_arrow_candidates", []))
                for page in bulk_pages
            ),
            "coarse_geometry_hints": sum(
                len(page.get("topology", {}).get("geometric_line_hints", []))
                for page in bulk_pages
            ),
            "missing_historical_rasters_pages_7_30_33": missing_historical_rasters,
            "missing_historical_raster_count": len(missing_historical_rasters),
            "pfd_derived_topology": 0,
            "imported_u34_engineering_content": 0,
            "dangling_edges": 0,
            "duplicate_node_ids": len(detailed_nodes) - len(node_ids),
            "edges_missing_provenance": sum(not bool(e.get("provenance")) for e in detailed_graph["edges"]),
        },
        "apc_binding": "no APC content imported or inferred; placeholder graph binding is empty",
    }
    version_dir = OUT / "consolidated" / VERSION
    version_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(version_dir / "detailed_evidence_graph.json", detailed_graph)
    atomic_json(version_dir / "process_equipment_projection.json", twin["process_projection"])
    atomic_json(version_dir / "integrated_twin.json", twin)
    atomic_json(version_dir / "review_queue.json", queue)
    atomic_json(version_dir / "coverage_report.json", {
        "summary": twin["summary"],
        "state_definitions": {
            FULLY_REVIEWED: "Explicit full-sheet manual review record. No page is upgraded to this state from an extraction or gate result alone.",
            AUTO_HIGH: "Automated extraction with high-confidence evidence; still not equivalent to manual full review.",
            AUTO_REVIEW: "Automated extraction with unresolved topology/identity requiring review.",
            PARTIAL: "Some manual or frozen-gate evidence exists, but page-level completion is not established.",
            UNRESOLVED: "Persisted evidence explicitly records unresolved topology or identity.",
            NOT_PROCESSED: "No persisted review or automatic extraction record.",
        },
        "pages": coverage,
    })
    html_text = standalone_html(twin)
    if re.search(r"<(?:script|link)[^>]+(?:src|href)=[\"']https?://", html_text, re.I):
        raise RuntimeError("standalone HTML references an external dependency")
    html_path = version_dir / "U-32_DigitalTwin_CODESPACE_CURRENT.html"
    atomic_write(html_path, html_text)
    # Stable handoff pointers are atomically replaced, while timestamped outputs remain immutable.
    current = OUT / "current"
    current.mkdir(parents=True, exist_ok=True)
    for name in ("detailed_evidence_graph.json", "process_equipment_projection.json", "integrated_twin.json",
                 "review_queue.json", "coverage_report.json", "U-32_DigitalTwin_CODESPACE_CURRENT.html"):
        source = version_dir / name
        atomic_write(current / name, source.read_text(encoding="utf-8"))
    standalone = ROOT / "U-32_DigitalTwin_CODESPACE_CURRENT.html"
    atomic_write(standalone, html_text)
    archive_path = ROOT / "U-32_CODESPACE_BULK_HANDOFF.tar.gz"
    subprocess.run(
        [sys.executable, str(BULK / "package_handoff.py"), "--output", str(archive_path)],
        cwd=ROOT,
        check=True,
    )
    print(json.dumps({"version": VERSION, "summary": twin["summary"], "coverage_by_state": dict(coverage_counts),
                      "html": str(standalone), "html_bytes": standalone.stat().st_size,
                      "archive": str(archive_path), "archive_bytes": archive_path.stat().st_size,
                      "archive_sha256": sha256(archive_path),
                      "html_sha256": sha256(standalone), "version_dir": str(version_dir)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
