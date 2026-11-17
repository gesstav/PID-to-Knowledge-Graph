#!/usr/bin/env python3
"""Generate durable QA, provenance, coverage, build, and connector reports."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REBUILD = ROOT / "work" / "U-34" / "rebuild"
sys.path.insert(0, str(ROOT / "skills" / "pid-to-kg" / "scripts"))
from pidkg.models import PageExtraction  # noqa: E402


PRIORITY_PAGES = [3, 4, 8, 19, 20, 21, 23, 29]
GROUPS = (
    "equipment",
    "components",
    "instruments",
    "lines",
    "signals",
    "off_page_connectors",
    "boundaries",
)


def write_json(relative_path: str, data: dict) -> None:
    target = REBUILD / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", default="priority_batch_001")
    batch = parser.parse_args().batch
    manifest_path = REBUILD / "input_pid_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    queue = {item["page_number"]: item for item in manifest["queue"]}
    source_items: list[dict] = []
    relationships: list[dict] = []
    counts: Counter[str] = Counter()

    for page in PRIORITY_PAGES:
        entry = queue[page]
        extraction_path = ROOT / entry["extraction_json_path"]
        extraction = PageExtraction.model_validate_json(extraction_path.read_text(encoding="utf-8"))
        approved = (
            entry["disposition"] in manifest["approved_graph_dispositions"]
            and bool((entry.get("last_validation_result") or {}).get("graph_approved"))
        )
        entry["last_validation_result"] = {
            "schema_valid": True,
            "status": entry["processed_status"],
            "graph_approved": approved,
            "notes": (
                "PageExtraction schema validation passed; unresolved items remain recorded."
            ),
        }
        legacy = json.loads((ROOT / entry["legacy_placeholder_path"]).read_text(encoding="utf-8"))
        entry["unreadable_unresolved_items"] = [] if approved else list(legacy.get("unreadable", []))
        for note in extraction.unreadable:
            if note not in entry["unreadable_unresolved_items"]:
                entry["unreadable_unresolved_items"].append(note)
        for group in GROUPS:
            for index, item in enumerate(getattr(extraction, group), start=1):
                counts[group] += 1
                source_items.append(
                    {
                        "page": page,
                        "drawing_number": extraction.sheet.drawing_number,
                        "source_pdf": entry["source_pdf_path"],
                        "render": entry["render_path"],
                        "reviewed_regions": extraction.tiles_reviewed,
                        "group": group,
                        "local_id": f"signal_{index}" if group == "signals" else item.id,
                        "tag": getattr(item, "tag", None),
                        "bbox": getattr(item, "bbox", None),
                    }
                )
        for line in extraction.lines:
            serialized_line = line.model_dump(mode="json", by_alias=True)
            relationships.append(
                {
                    "page": page,
                    "drawing_number": extraction.sheet.drawing_number,
                    "source_pdf": entry["source_pdf_path"],
                    "reviewed_regions": extraction.tiles_reviewed,
                    "local_id": line.id,
                    "relationship_type": "physical_line",
                    "line_number": line.line_number,
                    "from": serialized_line["from"],
                    "to": serialized_line["to"],
                    "path": line.path,
                    "flow_direction": line.flow_direction,
                }
            )
        for index, signal in enumerate(extraction.signals, start=1):
            relationships.append(
                {
                    "page": page,
                    "drawing_number": extraction.sheet.drawing_number,
                    "source_pdf": entry["source_pdf_path"],
                    "reviewed_regions": extraction.tiles_reviewed,
                    "local_id": f"signal_{index}",
                    "relationship_type": "signal",
                    "from": signal.from_,
                    "to": signal.to,
                    "type": signal.type,
                    "purpose": signal.purpose,
                }
            )

    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    page_reports = [
        {
            "page": page,
            "disposition": queue[page]["disposition"],
            "processed_status": queue[page]["processed_status"],
            "schema_valid": True,
            "graph_approved": queue[page]["last_validation_result"]["graph_approved"],
        }
        for page in PRIORITY_PAGES
    ]
    primitive_count = sum(counts[group] for group in GROUPS)
    bbox_count = sum(item["bbox"] is not None for item in source_items)
    tagged: dict[str, list[dict]] = {}
    for item in source_items:
        if item["tag"]:
            tagged.setdefault(item["tag"], []).append(
                {"page": item["page"], "group": item["group"], "local_id": item["local_id"]}
            )
    duplicate_tags = [
        {"tag": tag, "occurrences": occurrences, "status": "reported_not_merged"}
        for tag, occurrences in sorted(tagged.items())
        if len(occurrences) > 1
    ]
    write_json(
        f"qa/{batch}.json",
        {
            "batch": batch,
            "pages": page_reports,
            "schema_valid_pages": len(page_reports),
            "schema_errors": [],
            "graph_approved_pages": sum(item["graph_approved"] for item in page_reports),
            "topology_edges_asserted": counts["lines"] + counts["signals"],
            "physical_relationships": counts["lines"],
            "signal_relationships": counts["signals"],
            "primitive_item_counts": dict(counts),
            "primitive_items_total": primitive_count,
            "items_with_page_and_source_pdf_provenance": len(source_items),
            "items_with_bbox": bbox_count,
            "duplicate_tags": duplicate_tags,
            "provenance_note": (
                "Each recorded item is tied to its source PDF, page, and reviewed render; "
                "most item locations have not yet been narrowed to a page-coordinate bbox."
            ),
            "result": "valid_verified_subset" if any(p["graph_approved"] for p in page_reports)
            else "valid_partial_review_not_graph_ready",
        },
    )
    write_json(
        f"provenance/{batch}.json",
        {
            "batch": batch,
            "items": source_items,
            "relationships": relationships,
            "relationship_note": (
                "Each asserted physical line or signal is tied to its source PDF, page, "
                "reviewed render regions, and local extraction identifier."
            ),
        },
    )
    write_json(
        f"connector_reconciliation/{batch}.json",
        {
            "batch": batch,
            "matched": [
                {
                    "connector_id": "34-50-008 / 34-50-020",
                    "line_number": '10"-PG-3402001-FA21',
                    "outgoing": {"page": 20, "to": "34-E-018A/B/C"},
                    "incoming": {"page": 8, "from": "34-K-005"},
                    "match_evidence": [
                        "same printed line number",
                        "reciprocal recycle-gas endpoint descriptions",
                        "each connector references the other drawing",
                    ],
                    "status": "source_verified_match",
                },
                {
                    "connector_id": "34-50-020 / 34-50-019",
                    "line_number": '16"-PG-3401901-FA21',
                    "outgoing": {"page": 19, "to": "34-K-005"},
                    "incoming": {"page": 20, "from": "34-V-033"},
                    "match_evidence": [
                        "same printed line number",
                        "reciprocal recycle-gas endpoint descriptions",
                        "each connector references the other drawing",
                    ],
                    "status": "source_verified_match",
                },
                {
                    "connector_id": "34-50-004 / 34-50-003",
                    "line_number": '8"-PL-3400402-AA22',
                    "outgoing": {"page": 4, "to": "34-V-021"},
                    "incoming": {"page": 3, "from": "34-P-012A/B"},
                    "match_evidence": [
                        "same printed line number",
                        "reciprocal spillback descriptions",
                        "each connector references the other drawing",
                    ],
                    "status": "source_verified_match",
                },
                {
                    "connector_id": "34-50-004 / 34-50-003",
                    "line_number": '16"-PL-3400304-GA21',
                    "outgoing": {"page": 3, "to": "34-P-012A/B"},
                    "incoming": {"page": 4, "from": "34-V-021"},
                    "match_evidence": [
                        "same printed line number",
                        "reciprocal feed descriptions",
                        "each connector references the other drawing",
                    ],
                    "status": "source_verified_match",
                },
                {
                    "connector_id": "34-50-003 / 34-50-029",
                    "line_number": '2"-CH-3402904-AA22',
                    "outgoing": {"page": 29, "to": "34-P-012A/B"},
                    "incoming": {"page": 3, "from": "34-P-015"},
                    "match_evidence": [
                        "same printed line number",
                        "reciprocal drawing references and endpoint descriptions",
                        "both source PDFs show 40°C-NI; the earlier 029 ND reading was incorrect",
                    ],
                    "status": "source_verified_match",
                },
            ],
            "candidates": [],
            "unresolved": [
                {
                    "page": 21,
                    "connector_id": "34-50-030",
                    "line_number": '3"-H-3403009-BA22',
                    "reason": "The partner sheet 030 is outside this priority-only report.",
                },
                {
                    "page": 19,
                    "connector_id": "34-50-018",
                    "line_number": '16"-PG-3401801-FA51',
                    "reason": "The partner sheet 018 is outside this priority-only report.",
                },
                {
                    "page": 20,
                    "connector_id": "34-50-012",
                    "line_number": '12"-PG-3402003-FA21',
                    "reason": "The partner sheet 012 is outside this priority-only report.",
                },
                {
                    "page": 20,
                    "connector_id": "34-50-019",
                    "line_number": None,
                    "reason": "The unlabelled connector to 34-J-010 may correspond to the 4-inch outlet on sheet 019, but its line number and source description are not printed; the match remains unverified.",
                },
                {
                    "page": 21,
                    "connector_id": "34-50-022",
                    "line_number": '8"-H-3402129-DA22',
                    "reason": "The intermediate sheet 022 is outside this priority-only report.",
                },
                {
                    "page": 23,
                    "connector_id": "34-50-022",
                    "line_number": '8"-H-3402129-DA22',
                    "reason": "The intermediate sheet 022 is outside this priority-only report.",
                },
                {
                    "page": 19,
                    "connector_id": "34-50-020",
                    "line_number": '4"-PG-3402004-AA22',
                    "reason": (
                        "A second callout with this identifier and an outflow arrow is verified, "
                        "but the destination description and partner endpoint are not printed."
                    ),
                },
                {
                    "page": 3,
                    "connector_id": "34-50-104",
                    "line_number": '8"-PL-3410404-BA22',
                    "reason": "The referenced fractionation-sheet partner has not been reviewed.",
                },
                {
                    "page": 3,
                    "connector_id": "34-50-002",
                    "line_number": '10"-PL-3400203-AA22',
                    "reason": "The feed continuation to 34-F-005A/B references the sheet-002 partner, which has not been reviewed.",
                },
                {
                    "page": 3,
                    "connector_id": "34-50-001",
                    "line_number": '2"-PL-3400110-AA22',
                    "reason": "The hydrocracking continuation from 34-V-020 references the sheet-001 partner, which has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-009",
                    "line_number": '24"-PZ-3400807-GL21',
                    "reason": "The effluent continuation to 34-E-012A/B has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-010",
                    "line_number": '18"-PZ-3401001-FD21',
                    "reason": "The hot-separator overhead from 34-E-017 A/B has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-009",
                    "line_number": '24"-PZ-3400808-GL21',
                    "reason": "The effluent continuation to 34-E-014A/B has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-011",
                    "line_number": '24"-PZ-3400809-FE71',
                    "reason": "The effluent continuation to 34-V-023 has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-009",
                    "line_number": '24"-PZ-3400906-FE91',
                    "reason": "The effluent source 34-E-014 A/B has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-009",
                    "line_number": '24"-PZ-3400905-GL21',
                    "reason": "The effluent source 34-E-012 A/B has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-009",
                    "line_number": '4"-PG-3400806-FA21',
                    "reason": "The recycle-gas continuation to 34-E-016 has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-010",
                    "line_number": '18"-PZ-3400810-FD21',
                    "reason": "The hot-separator overhead continuation to 34-E-019 has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-007",
                    "line_number": '24"-PZ-3400707-GL21',
                    "reason": "The effluent source 34-R-006 has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 8,
                    "connector_id": "34-50-005",
                    "line_number": '12"-PG-3400804-GE21',
                    "reason": "The recycle-gas continuation to 34-H-005 has a verified callout, but its partner sheet has not been reviewed.",
                },
                {
                    "page": 21,
                    "connector_id": "34-50-024",
                    "line_number": '8"-H-3402114-DA22',
                    "reason": "The referenced makeup-gas compressor sheet has not been reviewed.",
                },
                {
                    "page": 21,
                    "connector_id": "34-50-026",
                    "line_number": '8"-H-3402115-DA22',
                    "reason": "The referenced makeup-gas compressor sheet has not been reviewed.",
                },
                {
                    "page": 29,
                    "connector_id": "34-50-203",
                    "line_number": '1½"-CH-3402908-AA22',
                    "reason": "The referenced distillate-unifining partner sheet has not been reviewed.",
                },
                {
                    "page": 23,
                    "connector_id": "34-50-022",
                    "line_number": '6"-H-3402220-DA22',
                    "reason": "The 34-V-031A source sheet has not been reviewed.",
                },
                {
                    "page": 23,
                    "connector_id": "34-50-022",
                    "line_number": '6"-H-3402222-EA21',
                    "reason": "The 34-V-032A source sheet has not been reviewed.",
                },
            ],
            "unresolved_signal_continuations": [
                {
                    "page": 3,
                    "callouts": [{"id": "34-50-001", "endpoint": "LY-152"}],
                    "reason": "The visible signal continuation route and counterpart endpoint have not been traced.",
                },
                {
                    "page": 21,
                    "callouts": [
                        {"id": "34-50-026", "endpoint": "PY-183C"},
                        {"id": "34-50-022", "endpoint": "PY-177C"},
                        {"id": "34-50-024", "endpoint": "PY-180C"},
                    ],
                    "reason": "Signal routes and counterpart endpoints have not been traced.",
                }
            ],
        },
    )
    dispositions = Counter(item["disposition"] for item in manifest["queue"])
    write_json(
        f"coverage/{batch}.json",
        {
            "batch": batch,
            "authoritative_pdf_count": manifest["pdf_count"],
            "authoritative_page_count": manifest["page_count"],
            "queue_entries": len(manifest["queue"]),
            "queue_pdf_identifiers": len({item["pdf_filename"] for item in manifest["queue"]}),
            "disposition_counts": dict(dispositions),
            "priority_pages_reviewed_partially": sum(
                item["processed_status"] == "partial_review" for item in page_reports
            ),
            "priority_pages_graph_approved": sum(item["graph_approved"] for item in page_reports),
            "pages_remaining_after_priority_batch": manifest["page_count"] - len(page_reports),
        },
    )
    write_json(
        f"build/{batch}.json",
        {
            "batch": batch,
            "status": "not_run",
            "graph_written": False,
            "reason": "Batch reporting does not build the graph; use the approved-only builder.",
            "approved_input_pages": sum(item["graph_approved"] for item in page_reports),
        },
    )
    print(
        f"Reports written to {batch}: {len(page_reports)} schema-valid pages, "
        f"{primitive_count} source-linked items, {counts['lines'] + counts['signals']} relationships."
    )


if __name__ == "__main__":
    main()
