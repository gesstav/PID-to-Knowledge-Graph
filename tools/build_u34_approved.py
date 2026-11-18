#!/usr/bin/env python3
"""Build a U-34 graph from approved, source-verified extraction subsets only."""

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

from pidkg.build import GraphBuilder  # noqa: E402
from pidkg.isa import normalize_tag  # noqa: E402
from pidkg.models import Edge, PageExtraction, Provenance  # noqa: E402
from pidkg.qa import run_qa  # noqa: E402

APPROVED = {"NEW_EXTRACTED", "CARRIED_FORWARD_VERIFIED"}


def load_approved(root: Path, manifest: dict) -> list[tuple[dict, PageExtraction]]:
    allowed = set(manifest["approved_graph_dispositions"])
    if not allowed or not allowed <= APPROVED:
        raise ValueError("Manifest contains unsafe approved dispositions")
    queue = manifest["queue"]
    pages = [entry["page_number"] for entry in queue]
    if len(pages) != manifest["page_count"] or len(set(pages)) != len(pages):
        raise ValueError("Manifest page count or uniqueness is invalid")
    if len({entry["pdf_filename"] for entry in queue}) != manifest["pdf_count"]:
        raise ValueError("Manifest PDF count is invalid")

    approved = []
    seen_tags: dict[str, tuple[int, str, str, str]] = {}
    for entry in queue:
        if entry["disposition"] not in allowed:
            continue
        page = entry["page_number"]
        result = entry.get("last_validation_result") or {}
        if not result.get("schema_valid") or not result.get("graph_approved"):
            raise ValueError(f"Page {page}: approval and schema validation are required")
        for field in ("source_pdf_path", "render_path", "extraction_json_path"):
            path = (root / entry[field]).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                raise ValueError(f"Page {page}: missing or unsafe {field}: {path}")
        extraction = PageExtraction.model_validate_json(
            (root / entry["extraction_json_path"]).read_text(encoding="utf-8")
        )
        if extraction.page != page or not extraction.sheet.drawing_number:
            raise ValueError(f"Page {page}: extraction identity does not match manifest")
        if extraction.sheet.drawing_number != entry["source_revision_evidence"]["drawing_number"]:
            raise ValueError(f"Page {page}: drawing number does not match source evidence")
        if not extraction.tiles_reviewed:
            raise ValueError(f"Page {page}: no source review regions")
        for group_name, group in (
            ("equipment", extraction.equipment),
            ("components", extraction.components),
            ("instruments", extraction.instruments),
        ):
            for item in group:
                if not item.notes:
                    raise ValueError(f"Page {page}: {item.id} has no source evidence note")
                tag = normalize_tag(item.tag) if item.tag else None
                item_kind = getattr(item, "kind", None)
                if tag and tag in seen_tags:
                    prior_page, prior_group, prior_kind, _ = seen_tags[tag]
                    duplicate_page = item.attributes.get("identity_verified_duplicate_of_page")
                    identity_evidence = item.attributes.get("identity_verification_evidence")
                    if (
                        prior_group != group_name
                        or prior_kind != item_kind
                        or duplicate_page != prior_page
                        or not isinstance(identity_evidence, str)
                        or not identity_evidence.strip()
                    ):
                        raise ValueError(
                            f"Duplicate tag {tag} requires explicit identity review: "
                            f"{seen_tags[tag][:3]} and {(page, group_name, item_kind, item.id)}"
                        )
                if tag:
                    seen_tags.setdefault(tag, (page, group_name, item_kind, item.id))
        if extraction.boundaries:
            raise ValueError(f"Page {page}: boundary identity requires explicit review")
        if any(not item.notes for item in extraction.off_page_connectors + extraction.lines):
            raise ValueError(f"Page {page}: line or connector has no source evidence note")
        if any(not signal.notes for signal in extraction.signals):
            raise ValueError(f"Page {page}: signal has no source evidence note")
        item_ids = {
            item.id
            for group in (extraction.equipment, extraction.components, extraction.instruments,
                          extraction.off_page_connectors, extraction.boundaries)
            for item in group
        }
        line_by_id = {line.id: line for line in extraction.lines}
        for line in extraction.lines:
            if not set(line.path) <= item_ids:
                raise ValueError(f"Page {page}: line {line.id} has an undefined local path item")
            for endpoint in (line.from_, line.to):
                if isinstance(endpoint, str):
                    valid = endpoint in item_ids
                elif endpoint.item:
                    valid = endpoint.item in item_ids
                else:
                    referenced = line_by_id.get(endpoint.line)
                    valid = referenced is not None and (
                        not endpoint.after or endpoint.after in referenced.path
                    )
                if not valid:
                    raise ValueError(f"Page {page}: line {line.id} has an undefined local endpoint")
        if any(s.from_ not in item_ids or s.to not in item_ids for s in extraction.signals):
            raise ValueError(f"Page {page}: signal has an undefined local endpoint")
        approved.append((entry, extraction))
    if not approved:
        raise ValueError("No approved source-verified extractions")
    return approved


def evidence(entry: dict, extraction: PageExtraction, local_id: str) -> dict:
    return {
        "page": extraction.page,
        "drawing_number": extraction.sheet.drawing_number,
        "source_pdf": entry["source_pdf_path"],
        "reviewed_regions": extraction.tiles_reviewed,
        "local_id": local_id,
    }


def build_verified(
    manifest: dict, approved: list[tuple[dict, PageExtraction]], reconciliation: dict
):
    builder = GraphBuilder(manifest["plant_id"], manifest["plant_name"])
    by_page = {extraction.page: (entry, extraction) for entry, extraction in approved}

    for entry, extraction in approved:
        builder.add_items(extraction)
        sheet = builder._sheet_of_page[extraction.page]
        builder.nodes[sheet].provenance = [
            Provenance(sheet=sheet, page=extraction.page, local_id="sheet")
        ]
    for _, extraction in approved:
        builder.add_connectivity(extraction)
    if any(edge.type not in {"FLOWS_TO", "SIGNAL_TO"} for edge in builder.edges):
        raise ValueError("Builder produced an unsupported or inferred relationship")
    if any(issue["severity"] == "error" for issue in builder.issues):
        raise ValueError(f"Invalid extraction references: {builder.issues}")

    segments = {
        segment: (page, line_id)
        for (page, line_id), values in builder._segments.items()
        for segment in values
    }
    for edge in builder.edges:
        if edge.type == "FLOWS_TO":
            segment = edge.target if edge.target in segments else edge.source
            if segment not in segments:
                raise ValueError(f"Unattributed physical edge {edge.id}")
            page, local_id = segments[segment]
        else:
            page = next(
                (p for p, sheet in builder._sheet_of_page.items() if sheet == edge.sheet),
                None,
            )
            if page is None:
                raise ValueError(f"Unattributed signal edge {edge.id}")
            _, extraction = by_page[page]
            matching = [
                index
                for index, signal in enumerate(extraction.signals, start=1)
                if builder.resolve(page, signal.from_) == edge.source
                and builder.resolve(page, signal.to) == edge.target
            ]
            if len(matching) != 1:
                raise ValueError(f"Ambiguous signal edge {edge.id}")
            local_id = f"signal_{matching[0]}"
        entry, extraction = by_page[page]
        edge.attributes["source_evidence"] = [evidence(entry, extraction, local_id)]

    linked: set[str] = set()
    for match in reconciliation["matched"]:
        if match.get("status") != "source_verified_match" or not match.get("match_evidence"):
            raise ValueError("Connector reconciliation contains an unverified match")
        out_page, in_page = match["outgoing"]["page"], match["incoming"]["page"]
        if out_page not in by_page or in_page not in by_page:
            continue
        pair = []
        for page, other_page, direction, side, endpoint_key in (
            (out_page, in_page, "out", match["outgoing"], "to"),
            (in_page, out_page, "in", match["incoming"], "from"),
        ):
            entry, extraction = by_page[page]
            connectors = [
                item for item in extraction.off_page_connectors
                if item.direction == direction and item.line_number == match["line_number"]
            ]
            if len(connectors) != 1:
                raise ValueError(f"Ambiguous connector for {page}: {match['line_number']}")
            connector = connectors[0]
            if not side.get(endpoint_key) or side[endpoint_key] != connector.other_item:
                raise ValueError(f"Stale connector endpoint for {page}: {connector.id}")
            other_drawing = by_page[other_page][1].sheet.drawing_number
            if not connector.tag or not other_drawing or not other_drawing.endswith(connector.tag):
                raise ValueError(f"Connector drawing reference mismatch for {page}: {connector.id}")
            gid = builder.resolve(page, connector.id)
            if not gid or gid in linked:
                raise ValueError(f"Duplicate or unresolved connector {page}: {connector.id}")
            pair.append((gid, evidence(entry, extraction, connector.id)))
        edge = builder._edge(
            pair[0][0], pair[1][0], "FLOWS_TO", off_page=True,
            line_number=match["line_number"], match_evidence=match["match_evidence"],
            source_evidence=[pair[0][1], pair[1][1]],
        )
        if edge is None:
            raise ValueError(f"Duplicate connector edge: {match['line_number']}")
        linked.update((pair[0][0], pair[1][0]))

    # Each exchanger node represents only its explicitly reviewed circuit.
    for _, extraction in approved:
        services: dict[str, set[str | None]] = defaultdict(set)
        incident_lines: dict[str, set[str]] = defaultdict(set)
        circuit_ends: dict[str, dict[str, tuple[str | None, str]]] = defaultdict(dict)
        exchangers = {item.id for item in extraction.equipment if item.kind == "heat_exchanger"}
        for line in extraction.lines:
            if exchangers.intersection(line.path):
                raise ValueError(f"Page {extraction.page}: exchanger in line path needs circuit separation")
            for direction, endpoint in (("out", line.from_), ("in", line.to)):
                item_id = endpoint if isinstance(endpoint, str) else endpoint.item
                if item_id in exchangers:
                    services[item_id].add(line.service)
                    incident_lines[item_id].add(line.id)
                    circuit_ends[item_id][line.id] = (line.service, direction)
        for item in extraction.equipment:
            if item.id in exchangers and incident_lines[item.id]:
                reviewed = item.attributes.get("verified_single_circuit_lines")
                independent = item.attributes.get("verified_independent_process_lines", [])
                if (
                    not isinstance(reviewed, list)
                    or not all(isinstance(line_id, str) for line_id in reviewed)
                    or not isinstance(independent, list)
                    or not all(isinstance(line_id, str) for line_id in independent)
                    or set(reviewed) & set(independent)
                    or set(reviewed) | set(independent) != incident_lines[item.id]
                    or any(
                        circuit_ends[item.id][line_id][0] is None
                        for line_id in set(reviewed) | set(independent)
                    )
                ):
                    raise ValueError(
                        f"Page {extraction.page}: exchanger {item.id} needs circuit separation"
                    )
                sides = item.attributes.get("verified_process_sides")
                if sides is not None:
                    if not isinstance(sides, dict) or not sides:
                        raise ValueError(
                            f"Page {extraction.page}: exchanger {item.id} has invalid process sides"
                        )
                    side_lines: list[str] = []
                    for side_name, side in sides.items():
                        if (
                            not isinstance(side_name, str)
                            or not side_name.strip()
                            or not isinstance(side, dict)
                            or set(side) != {"inlet", "outlet"}
                        ):
                            raise ValueError(
                                f"Page {extraction.page}: exchanger {item.id} "
                                "has incomplete process-side evidence"
                            )
                        inlet, outlet = side["inlet"], side["outlet"]
                        if (
                            inlet not in circuit_ends[item.id]
                            or outlet not in circuit_ends[item.id]
                            or circuit_ends[item.id][inlet][1] != "in"
                            or circuit_ends[item.id][outlet][1] != "out"
                        ):
                            raise ValueError(
                                f"Page {extraction.page}: exchanger {item.id} "
                                f"has an invalid {side_name} process side"
                            )
                        side_lines.extend((inlet, outlet))
                    if len(side_lines) != len(set(side_lines)) or set(side_lines) != set(reviewed):
                        raise ValueError(
                            f"Page {extraction.page}: exchanger {item.id} process sides "
                            "must partition the verified circuit lines"
                        )
                reviewed_services = {
                    circuit_ends[item.id][line_id][0] for line_id in reviewed
                }
                if len(reviewed_services) > 1:
                    transition = item.attributes.get("verified_service_transition")
                    ends = {
                        line_id: circuit_ends[item.id][line_id]
                        for line_id in reviewed
                    }
                    if (
                        not isinstance(transition, dict)
                        or not isinstance(transition.get("evidence"), str)
                        or not transition["evidence"].strip()
                        or transition.get("line_services") != {
                            line_id: service for line_id, (service, _) in ends.items()
                        }
                        or len(ends) != 2
                        or {direction for _, direction in ends.values()} != {"in", "out"}
                    ):
                        raise ValueError(
                            f"Page {extraction.page}: exchanger {item.id} needs circuit separation"
                        )

    graph = builder.finalize()
    for node in graph.nodes:
        if node.type != "Plant":
            if not node.provenance:
                raise ValueError(f"Missing node provenance: {node.id}")
            node.attributes["source_pdfs"] = sorted({
                by_page[provenance.page][0]["source_pdf_path"]
                for provenance in node.provenance
            })
    for edge in graph.edges:
        if edge.type == "PART_OF" and edge.source.startswith("SHEET:"):
            page = graph_node_page(builder, edge.source)
            entry, extraction = by_page[page]
            edge.attributes["source_evidence"] = [evidence(entry, extraction, "sheet")]
        if not edge.attributes.get("source_evidence"):
            raise ValueError(f"Missing edge provenance: {edge.id}")
    graph.stats["semantic_reconciliation"] = reconcile_equipment_relationships(
        graph, reconciliation
    )
    graph.issues.extend(run_qa(graph))
    if any(issue["severity"] == "error" for issue in graph.issues):
        raise ValueError(f"Graph QA errors: {graph.issues}")
    graph.stats["issues_by_severity"] = dict(Counter(issue["severity"] for issue in graph.issues))
    return graph, linked


def reconcile_equipment_relationships(graph, reconciliation: dict) -> dict:
    """Collapse source-traced routes to one evidence-rich equipment relationship."""

    nodes = {node.id: node for node in graph.nodes}
    records = reconciliation.get("equipment_relationships", [])
    grouped: dict[tuple[str, str, str | None, str | None], list[dict]] = defaultdict(list)
    for record in records:
        key = (
            record["upstream_equipment"],
            record["downstream_equipment"],
            record.get("service"),
            record.get("line_number"),
        )
        grouped[key].append(record)

    stats = {
        "relationships_enriched_with_pid": 0,
        "relationships_enriched_with_line_number": 0,
        "duplicate_semantic_relationships_merged": 0,
        "relationships_remaining_text_only": 0,
        "semantic_feeds_edges": 0,
    }
    adjacency: dict[str, list[Edge]] = defaultdict(list)
    for edge in graph.edges:
        if edge.type == "FLOWS_TO":
            adjacency[edge.source].append(edge)

    def route(source: str, target: str, expected_line: str | None) -> list[Edge]:
        queue: list[tuple[str, list[Edge]]] = [(source, [])]
        seen = {source}
        while queue:
            current, path = queue.pop(0)
            for edge in adjacency[current]:
                next_node = edge.target
                if next_node in seen:
                    continue
                next_path = [*path, edge]
                if next_node == target:
                    if not expected_line or any(
                        item.attributes.get("line_number") == expected_line
                        for item in next_path
                    ):
                        return next_path
                node = nodes[next_node]
                if node.type in {"Equipment", "Boundary"}:
                    continue
                seen.add(next_node)
                queue.append((next_node, next_path))
        return []

    existing: dict[tuple[str, str, str | None, str | None], Edge] = {}
    existing_by_endpoints: dict[tuple[str, str], list[Edge]] = defaultdict(list)
    for edge in graph.edges:
        if edge.type == "FEEDS":
            key = (
                edge.source,
                edge.target,
                edge.attributes.get("service"),
                edge.attributes.get("line_number"),
            )
            if key in existing:
                stats["duplicate_semantic_relationships_merged"] += 1
                merge_relationship_evidence(existing[key], edge)
                graph.edges.remove(edge)
            else:
                existing[key] = edge
                existing_by_endpoints[(edge.source, edge.target)].append(edge)

    for key, candidates in grouped.items():
        source, target, service, line_number = key
        if source not in nodes or target not in nodes:
            raise ValueError(
                f"Semantic reconciliation endpoints are undefined: {source} -> {target}"
            )
        if nodes[source].type != "Equipment" or nodes[target].type != "Equipment":
            raise ValueError(
                f"Semantic reconciliation requires equipment endpoints: {source} -> {target}"
            )
        path = route(source, target, line_number)
        edge = existing.get(key)
        if edge is None:
            compatible = [
                candidate
                for candidate in existing_by_endpoints.get((source, target), [])
                if (
                    candidate.attributes.get("service") in (None, service)
                    and candidate.attributes.get("line_number") in (None, line_number)
                )
            ]
            if len(compatible) > 1:
                edge = compatible[0]
                for duplicate in compatible[1:]:
                    merge_relationship_evidence(edge, duplicate)
                    graph.edges.remove(duplicate)
                    stats["duplicate_semantic_relationships_merged"] += 1
            elif compatible:
                edge = compatible[0]
        if not path:
            if edge is not None:
                stats["relationships_remaining_text_only"] += 1
            continue
        evidence_items = []
        evidence_sources = []
        underlying_ids = []
        drawings: set[str] = set()
        line_numbers: list[str] = []
        for path_edge in path:
            underlying_ids.append(path_edge.id)
            path_line = path_edge.attributes.get("line_number")
            if path_line and path_line not in line_numbers:
                line_numbers.append(path_line)
            for item in path_edge.attributes.get("source_evidence", []):
                marker = json.dumps(item, sort_keys=True)
                if marker not in evidence_sources:
                    evidence_sources.append(marker)
                    evidence_items.append(item)
                    if item.get("drawing_number"):
                        drawings.add(item["drawing_number"])
        relationship_evidence = []
        existing_document_evidence = []
        pid_sheets = []
        for candidate in candidates:
            relationship_evidence.extend(candidate.get("source_evidence", []))
            existing_document_evidence.extend(candidate.get("existing_evidence", []))
            if candidate.get("pid_sheet"):
                for drawing in candidate["pid_sheet"].split(" -> "):
                    if drawing not in pid_sheets:
                        pid_sheets.append(drawing)
                    drawings.add(drawing)
        if not evidence_items:
            raise ValueError(
                f"Semantic reconciliation lacks P&ID provenance: {source} -> {target}"
            )
        attributes = {
            "service": service,
            "line_number": line_number,
            "via_lines": line_numbers,
            "pid_drawings": sorted(drawings),
            "pid_sheets": pid_sheets,
            "source_evidence": evidence_items,
            "relationship_evidence": relationship_evidence,
            "existing_document_evidence": existing_document_evidence,
            "underlying_edge_ids": underlying_ids,
            "semantic_relationship": True,
        }
        if edge is None:
            edge = Edge(
                id=f"E{len(graph.edges) + 1:05d}",
                source=source,
                target=target,
                type="FEEDS",
                confidence=1.0,
                derived=True,
                attributes=attributes,
            )
            graph.edges.append(edge)
            existing[key] = edge
        else:
            enrich_relationship_evidence(edge, attributes)
        stats["relationships_enriched_with_pid"] += 1
        if line_number:
            stats["relationships_enriched_with_line_number"] += 1
        if len(candidates) > 1:
            stats["duplicate_semantic_relationships_merged"] += len(candidates) - 1

    stats["semantic_feeds_edges"] = len(
        [edge for edge in graph.edges if edge.type == "FEEDS"]
    )
    return stats


def merge_relationship_evidence(primary: Edge, duplicate: Edge) -> None:
    for field in (
        "source_evidence",
        "relationship_evidence",
        "existing_document_evidence",
        "underlying_edge_ids",
        "via_lines",
        "pid_drawings",
        "pid_sheets",
    ):
        values = list(primary.attributes.get(field, []))
        for value in duplicate.attributes.get(field, []):
            if value not in values:
                values.append(value)
        primary.attributes[field] = values


def enrich_relationship_evidence(primary: Edge, attributes: dict) -> None:
    for field, value in attributes.items():
        if isinstance(value, list):
            merged = list(primary.attributes.get(field, []))
            for item in value:
                if item not in merged:
                    merged.append(item)
            primary.attributes[field] = merged
        else:
            primary.attributes[field] = value


def graph_node_page(builder: GraphBuilder, sheet: str) -> int:
    return next(page for page, sheet_id in builder._sheet_of_page.items() if sheet_id == sheet)


def corpus_accounting(root: Path, manifest: dict) -> dict:
    with (root / manifest["source_of_truth"]).open(encoding="utf-8", newline="") as stream:
        sources = list(csv.DictReader(stream))
    expected = {
        (row["source_pdf"], int(row["first_merged_page"]) + offset)
        for row in sources for offset in range(int(row["page_count"]))
    }
    actual = {(entry["pdf_filename"], entry["page_number"]) for entry in manifest["queue"]}
    if len(sources) != manifest["pdf_count"] or expected != actual:
        raise ValueError("Manifest queue does not match the authoritative source map")
    missing = [entry["source_pdf_path"] for entry in manifest["queue"]
               if not (root / entry["source_pdf_path"]).is_file()]
    if missing:
        raise ValueError(f"Source PDFs missing: {sorted(set(missing))}")
    return {"pdf_count": len(sources), "page_count": len(expected), "queue_entries": len(actual)}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reconciliation", type=Path, required=True,
                        help="Source-verified connector reconciliation report")
    args = parser.parse_args()
    reconciliation_path = args.reconciliation.resolve()
    if not reconciliation_path.is_relative_to((REBUILD / "connector_reconciliation").resolve()):
        raise ValueError("Reconciliation report must be under the rebuild directory")
    manifest = json.loads((REBUILD / "input_pid_manifest.json").read_text(encoding="utf-8"))
    reconciliation = json.loads(reconciliation_path.read_text(encoding="utf-8"))
    accounting = corpus_accounting(ROOT, manifest)
    approved = load_approved(ROOT, manifest)
    graph, linked = build_verified(manifest, approved, reconciliation)
    unresolved = [
        {"page": p.page, "id": item.id, "tag": item.tag, "line_number": item.line_number}
        for _, p in approved for item in p.off_page_connectors
        if f"P{p.page:02d}.{item.id}" not in linked
    ]
    tags: dict[str, list[dict]] = defaultdict(list)
    for _, page in approved:
        for group in (page.equipment, page.components, page.instruments):
            for item in group:
                if item.tag:
                    tags[normalize_tag(item.tag)].append(
                        {
                            "page": page.page,
                            "id": item.id,
                            "identity_verification_evidence": item.attributes.get(
                                "identity_verification_evidence"
                            ),
                        }
                    )
        for item in page.off_page_connectors:
            if item.tag:
                tags[f"connector:{item.tag}"].append({"page": page.page, "id": item.id})
    qa = {
        "status": "passed",
        "corpus": accounting,
        "reconciliation_path": reconciliation_path.relative_to(ROOT).as_posix(),
        "reconciliation_sha256": hashlib.sha256(reconciliation_path.read_bytes()).hexdigest(),
        "dispositions": dict(Counter(entry["disposition"] for entry in manifest["queue"])),
        "contributing_pages": [
            {"page": p.page, "drawing_number": p.sheet.drawing_number,
             "source_pdf": entry["source_pdf_path"], "disposition": entry["disposition"],
             "extraction_path": entry["extraction_json_path"],
             "extraction_sha256": hashlib.sha256(
                 (ROOT / entry["extraction_json_path"]).read_bytes()
             ).hexdigest(),
             "unresolved": p.unreadable}
            for entry, p in approved
        ],
        "nodes": len(graph.nodes),
        "edges": len(graph.edges),
        "edges_by_type": dict(Counter(edge.type for edge in graph.edges)),
        "verified_connector_matches": len(linked) // 2,
        "unresolved_connectors": unresolved,
        "duplicate_item_tags": {
            tag: items for tag, items in tags.items()
            if not tag.startswith("connector:") and len(items) > 1
        },
        "duplicate_connector_tags": {
            tag.removeprefix("connector:"): items for tag, items in tags.items()
            if tag.startswith("connector:") and len(items) > 1
        },
        "nodes_with_provenance": sum(bool(n.provenance) for n in graph.nodes if n.type != "Plant"),
        "primitive_nodes": sum(n.type != "Plant" for n in graph.nodes),
        "edges_with_provenance": sum(bool(e.attributes.get("source_evidence")) for e in graph.edges),
        "derived_edges": sum(edge.derived for edge in graph.edges),
        "semantic_reconciliation": graph.stats["semantic_reconciliation"],
        "issues": graph.issues,
    }
    output = REBUILD / "kg" / "graph.json"
    write_json(output, graph.model_dump(mode="json", by_alias=True, exclude_none=True))
    write_json(REBUILD / "qa" / "approved_graph.json", qa)
    write_json(REBUILD / "build" / "approved_graph.json", {
        "status": "built", "graph_written": True,
        "graph_path": output.relative_to(ROOT).as_posix(),
        "approved_input_pages": len(approved),
        "nodes": len(graph.nodes), "edges": len(graph.edges),
        "qa_path": (REBUILD / "qa" / "approved_graph.json").relative_to(ROOT).as_posix(),
    })
    print(f"Built {len(graph.nodes)} nodes and {len(graph.edges)} edges from {len(approved)} approved pages")


if __name__ == "__main__":
    main()
