#!/usr/bin/env python3
"""Run final corpus-level QA for the U-34 approved-only graph rebuild."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REBUILD = ROOT / "work" / "U-34" / "rebuild"
sys.path.insert(0, str(ROOT / "skills" / "pid-to-kg" / "scripts"))

from pidkg.isa import normalize_tag  # noqa: E402
from pidkg.models import PageExtraction  # noqa: E402


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reconciliation",
        type=Path,
        required=True,
        help="Reconciliation JSON beneath work/U-34/rebuild/connector_reconciliation",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    manifest_path = REBUILD / "input_pid_manifest.json"
    graph_path = REBUILD / "kg" / "graph.json"
    graph_qa_path = REBUILD / "qa" / "approved_graph.json"
    count_qa_path = REBUILD / "qa" / "pdf_page_count_verified.json"
    reconciliation_path = args.reconciliation.resolve()
    output_path = args.output.resolve()
    allowed_root = REBUILD.resolve()
    if not reconciliation_path.is_relative_to(
        (REBUILD / "connector_reconciliation").resolve()
    ):
        raise ValueError("Reconciliation report is outside the rebuild directory")
    if not output_path.is_relative_to((REBUILD / "qa").resolve()):
        raise ValueError("Output report must be beneath the rebuild QA directory")

    manifest = load_json(manifest_path)
    graph = load_json(graph_path)
    graph_qa = load_json(graph_qa_path)
    page_count_qa = load_json(count_qa_path)
    reconciliation = load_json(reconciliation_path)
    queue = manifest["queue"]

    errors: list[str] = []
    warnings: list[str] = []
    pages = [entry["page_number"] for entry in queue]
    if len(queue) != manifest["page_count"] or pages != list(range(1, 206)):
        errors.append("Manifest must contain each merged page 1..205 exactly once")
    if len({entry["pdf_filename"] for entry in queue}) != manifest["pdf_count"]:
        errors.append("Manifest PDF accounting does not match its declared count")

    with (ROOT / manifest["source_of_truth"]).open(
        encoding="utf-8", newline=""
    ) as stream:
        source_rows = list(csv.DictReader(stream))
    expected_pages = {
        (row["source_pdf"], int(row["first_merged_page"]) + offset)
        for row in source_rows
        for offset in range(int(row["page_count"]))
    }
    actual_pages = {(entry["pdf_filename"], entry["page_number"]) for entry in queue}
    if expected_pages != actual_pages:
        errors.append("Manifest page/PDF mapping differs from the authoritative CSV map")
    if (
        page_count_qa.get("discovered_pdf_count") != 181
        or page_count_qa.get("discovered_page_count") != 205
    ):
        errors.append("Verified PDF/page count report is not 181/205")

    approved_dispositions = set(manifest["approved_graph_dispositions"])
    if approved_dispositions != {"NEW_EXTRACTED", "CARRIED_FORWARD_VERIFIED"}:
        errors.append("Unsafe or incomplete approved graph disposition policy")

    tags: dict[str, list[dict]] = defaultdict(list)
    approved_pages: list[int] = []
    reviewed_pages: list[int] = []
    extraction_hashes: dict[int, str] = {}
    disposition_counts = Counter(entry["disposition"] for entry in queue)
    for entry in queue:
        page = entry["page_number"]
        extraction_path = (ROOT / entry["extraction_json_path"]).resolve()
        if not extraction_path.is_relative_to(allowed_root) or not extraction_path.is_file():
            errors.append(f"Page {page}: missing or unsafe extraction JSON")
            continue
        try:
            extraction = PageExtraction.model_validate_json(
                extraction_path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            errors.append(f"Page {page}: schema validation failed: {exc}")
            continue
        if extraction.page != page:
            errors.append(f"Page {page}: extraction page identity mismatch")
        drawing = extraction.sheet.drawing_number
        evidence = entry.get("source_revision_evidence") or {}
        if drawing and evidence.get("drawing_number") != drawing:
            errors.append(f"Page {page}: manifest drawing evidence mismatch")
        status = entry.get("last_validation_result") or {}
        if not status.get("schema_valid") or not status.get("status"):
            errors.append(f"Page {page}: missing validation disposition")
        else:
            reviewed_pages.append(page)
        extraction_hashes[page] = sha256(extraction_path)

        approved = entry["disposition"] in approved_dispositions
        if approved:
            approved_pages.append(page)
            if not status.get("graph_approved"):
                errors.append(f"Page {page}: approved disposition lacks graph approval")
            if not extraction.tiles_reviewed:
                errors.append(f"Page {page}: approved page has no reviewed regions")
            if not (extraction.lines or extraction.signals):
                errors.append(f"Page {page}: approved page has no verified relationship")
            for group_name in ("equipment", "components", "instruments"):
                for item in getattr(extraction, group_name):
                    if item.tag:
                        tags[normalize_tag(item.tag)].append(
                            {
                                "page": page,
                                "group": group_name,
                                "id": item.id,
                                "identity_verified_duplicate_of_page": item.attributes.get(
                                    "identity_verified_duplicate_of_page"
                                ),
                                "identity_verification_evidence": item.attributes.get(
                                    "identity_verification_evidence"
                                ),
                            }
                        )
            for source_path in (
                entry["source_pdf_path"],
                entry["render_path"],
                entry["extraction_json_path"],
            ):
                path = (ROOT / source_path).resolve()
                if not path.is_relative_to(ROOT.resolve()) or not path.is_file():
                    errors.append(f"Page {page}: approved source evidence missing: {source_path}")
        elif status.get("graph_approved"):
            errors.append(f"Page {page}: non-approved disposition is graph-approved")
        if not (entry.get("unreadable_unresolved_items") or extraction.unreadable):
            warnings.append(f"Page {page}: no unresolved/completeness note")

    duplicate_tags = {tag: items for tag, items in tags.items() if len(items) > 1}
    for tag, occurrences in duplicate_tags.items():
        for occurrence in occurrences[1:]:
            if (
                occurrence["identity_verified_duplicate_of_page"] is None
                or not occurrence["identity_verification_evidence"]
            ):
                errors.append(
                    f"Duplicate tag {tag}: page {occurrence['page']} lacks reciprocal identity evidence"
                )

    if graph_qa.get("status") != "passed":
        errors.append("Approved graph QA did not pass")
    if graph_qa.get("nodes") != len(graph["nodes"]) or graph_qa.get("edges") != len(graph["edges"]):
        errors.append("Graph QA node/edge counts differ from graph.json")
    contributing = graph_qa.get("contributing_pages", [])
    graph_pages = [item["page"] for item in contributing]
    if graph_pages != approved_pages:
        errors.append("Approved graph contribution list differs from manifest approved pages")
    primitive_nodes = [node for node in graph["nodes"] if node["type"] != "Plant"]
    if any(not node.get("provenance") for node in primitive_nodes):
        errors.append("At least one primitive graph node lacks provenance")
    if any(not edge.get("attributes", {}).get("source_evidence") for edge in graph["edges"]):
        errors.append("At least one graph edge lacks source provenance")
    forbidden_edges = [
        edge["type"]
        for edge in graph["edges"]
        if edge["type"] not in {"FLOWS_TO", "SIGNAL_TO", "PART_OF", "FEEDS"}
    ]
    if forbidden_edges:
        errors.append("Graph contains inferred/non-approved relationship types")
    if any(edge.get("derived") and edge["type"] != "FEEDS" for edge in graph["edges"]):
        errors.append("Approved-only graph contains unsupported derived edges")
    expected_edge_types = {"FLOWS_TO", "SIGNAL_TO", "PART_OF", "FEEDS"}
    edge_types = Counter(edge["type"] for edge in graph["edges"])
    if not set(edge_types) <= expected_edge_types:
        errors.append("Physical/signal relationship separation failed")

    matched = reconciliation.get("matched", [])
    for match in matched:
        if match.get("status") != "source_verified_match" or not match.get("match_evidence"):
            errors.append("Connector reconciliation contains an unverified match")
    report = {
        "status": "passed" if not errors else "failed",
        "corpus": {
            "pdf_count": len({entry["pdf_filename"] for entry in queue}),
            "page_count": len(queue),
            "verified_pdf_page_count_path": count_qa_path.relative_to(ROOT).as_posix(),
            "authoritative_map": manifest["source_of_truth"],
            "reviewed_pages": len(reviewed_pages),
            "reviewed_page_range_complete": reviewed_pages == list(range(1, 206)),
        },
        "dispositions": {
            disposition: disposition_counts[disposition]
            for disposition in (
                "NEW_EXTRACTED",
                "CARRIED_FORWARD_VERIFIED",
                "REVIEW_REQUIRED",
                "EXCLUDED_WITH_EVIDENCE",
                "FAILED",
            )
        },
        "graph": {
            "path": graph_path.relative_to(ROOT).as_posix(),
            "sha256": sha256(graph_path),
            "nodes": len(graph["nodes"]),
            "edges": len(graph["edges"]),
            "contributing_pages": len(approved_pages),
            "primitive_nodes_with_provenance": sum(bool(n.get("provenance")) for n in primitive_nodes),
            "primitive_nodes": len(primitive_nodes),
            "edges_with_provenance": sum(
                bool(e.get("attributes", {}).get("source_evidence")) for e in graph["edges"]
            ),
            "edge_types": dict(edge_types),
            "physical_edges": edge_types.get("FLOWS_TO", 0),
            "signal_edges": edge_types.get("SIGNAL_TO", 0),
            "part_of_edges": edge_types.get("PART_OF", 0),
            "semantic_relationship_edges": edge_types.get("FEEDS", 0),
        },
        "semantic_reconciliation": graph_qa.get("semantic_reconciliation", {}),
        "connector_qa": {
            "reconciliation_path": reconciliation_path.relative_to(ROOT).as_posix(),
            "verified_matches": graph_qa.get("verified_connector_matches"),
            "unresolved": graph_qa.get("unresolved_connectors", []),
            "unresolved_count": len(graph_qa.get("unresolved_connectors", [])),
            "duplicate_connector_tags": graph_qa.get("duplicate_connector_tags", {}),
        },
        "duplicate_tag_qa": {
            "duplicate_tag_count": len(duplicate_tags),
            "items": duplicate_tags,
        },
        "approved_page_extraction_hashes": {
            str(page): extraction_hashes[page] for page in approved_pages
        },
        "warnings": warnings,
        "errors": errors,
    }
    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"{report['status']}: {len(reviewed_pages)} reviewed pages, "
        f"{len(approved_pages)} contributing pages, "
        f"{len(graph['nodes'])} nodes, {len(graph['edges'])} edges"
    )
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
