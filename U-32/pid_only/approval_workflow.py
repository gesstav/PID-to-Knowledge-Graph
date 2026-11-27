#!/usr/bin/env python3
"""U-32 P&ID-only approval consolidation and graph-admission gate.

This local workflow deliberately does not run extraction or build a graph. It
preserves each batch worker's disposition, classifies review state, and admits
only topology-approved pages to a future approved build.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PID_ONLY = ROOT / "U-32" / "pid_only"
SCRIPT_ROOT = ROOT / "skills" / "pid-to-kg" / "scripts"
sys.path.insert(0, str(SCRIPT_ROOT))

from pidkg.build import build_graph  # noqa: E402
from pidkg.isa import normalize_tag  # noqa: E402
from pidkg.models import PageExtraction  # noqa: E402

ENTITY_REVIEWED = "ENTITY_REVIEWED"
TOPOLOGY_PARTIAL = "TOPOLOGY_PARTIAL"
TOPOLOGY_UNRESOLVED = "TOPOLOGY_UNRESOLVED"
TOPOLOGY_APPROVED = "TOPOLOGY_APPROVED"
REJECTED = "REJECTED"
APPROVED_GRAPH_DISPOSITIONS = {TOPOLOGY_APPROVED}
STATES = {
    ENTITY_REVIEWED,
    TOPOLOGY_PARTIAL,
    TOPOLOGY_UNRESOLVED,
    TOPOLOGY_APPROVED,
    REJECTED,
}

BATCH_MANIFESTS = (
    "checkpoint1/approved_manifest.json",
    "review_manifest_002_035.json",
    "review_manifest_036_069.json",
    "review_manifest_070_103.json",
    "review_manifest_104_136.json",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_map() -> dict[int, dict[str, str]]:
    path = ROOT / "work" / "U-32" / "source_map.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return {
        int(row["page"]): row
        for row in rows
        if row["category"] in {"pids-process", "pids-utilities"}
    }


def original_batch_rows() -> dict[int, tuple[Path, dict[str, Any]]]:
    result: dict[int, tuple[Path, dict[str, Any]]] = {}
    for relative in BATCH_MANIFESTS:
        manifest_path = PID_ONLY / relative
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("pfd_inputs_used") is not False:
            raise ValueError(f"{manifest_path}: PFD isolation is not explicit")
        for row in manifest["queue"]:
            page = int(row["page_number"])
            if page in result:
                raise ValueError(f"page {page} appears in more than one batch manifest")
            result[page] = (manifest_path, row)
    if sorted(result) != list(range(1, 137)):
        raise ValueError("batch manifests do not cover exactly P&ID pages 1-136")
    return result


def endpoint_ids(ext: PageExtraction) -> set[str]:
    return {
        item.id
        for group in (
            ext.equipment,
            ext.components,
            ext.instruments,
            ext.off_page_connectors,
            ext.boundaries,
        )
        for item in group
    }


def endpoint_json(endpoint: Any) -> Any:
    if isinstance(endpoint, str):
        return endpoint
    return endpoint.model_dump(mode="json", by_alias=True, exclude_none=True)


def item_crop_references(item: Any) -> list[str]:
    attributes = item.attributes if hasattr(item, "attributes") else {}
    values = [
        attributes.get("source_crop"),
        attributes.get("evidence_crop"),
        attributes.get("crop"),
    ]
    return [str(value) for value in values if isinstance(value, str) and value]


def crop_references(
    ext: PageExtraction, manifest_row: dict[str, Any]
) -> list[str]:
    references = [
        manifest_row[key]
        for key in ("source_crop", "evidence_crop")
        if isinstance(manifest_row.get(key), str)
    ]
    for group in (
        ext.equipment,
        ext.components,
        ext.instruments,
        ext.off_page_connectors,
        ext.lines,
        ext.signals,
    ):
        for item in group:
            references.extend(item_crop_references(item))
    return list(dict.fromkeys(references))


def existing_crop_references(
    ext: PageExtraction, manifest_row: dict[str, Any]
) -> list[str]:
    return [
        reference
        for reference in crop_references(ext, manifest_row)
        if (ROOT / reference).is_file()
    ]


def topology_errors(ext: PageExtraction, manifest_row: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    valid_ids = endpoint_ids(ext)
    line_by_id = {line.id: line for line in ext.lines}
    existing_crops = existing_crop_references(ext, manifest_row)
    reviewed_regions = set(ext.tiles_reviewed)

    for line in ext.lines:
        if not line.notes or not line.notes.strip():
            errors.append(f"line {line.id}: missing evidence note")
        if not set(line.path) <= valid_ids:
            errors.append(f"line {line.id}: undefined path item")
        for endpoint in (line.from_, line.to):
            if isinstance(endpoint, str):
                valid = endpoint in valid_ids
            elif endpoint.item:
                valid = endpoint.item in valid_ids
            else:
                prior = line_by_id.get(endpoint.line)
                valid = prior is not None and (
                    not endpoint.after or endpoint.after in prior.path
                )
            if not valid:
                errors.append(f"line {line.id}: invalid endpoint {endpoint}")
        if not existing_crops and not reviewed_regions:
            errors.append(f"line {line.id}: no reviewed source region")

    for signal in ext.signals:
        if not signal.notes or not signal.notes.strip():
            errors.append(f"signal {signal.from_}->{signal.to}: missing evidence note")
        if signal.from_ not in valid_ids or signal.to not in valid_ids:
            errors.append(f"signal {signal.from_}->{signal.to}: invalid endpoint")
        if not existing_crops and not reviewed_regions:
            errors.append(
                f"signal {signal.from_}->{signal.to}: no reviewed source region"
            )

    for connector in ext.off_page_connectors:
        if not connector.notes or not connector.notes.strip():
            errors.append(f"connector {connector.id}: missing evidence note")
        if not connector.direction:
            errors.append(f"connector {connector.id}: missing direction")
        if not existing_crops and not reviewed_regions:
            errors.append(f"connector {connector.id}: no reviewed source region")

    return errors


def crop_count(ext: PageExtraction, manifest_row: dict[str, Any]) -> int:
    return len(existing_crop_references(ext, manifest_row))


def no_topology_expected(
    ext: PageExtraction, manifest_row: dict[str, Any]
) -> tuple[bool, str]:
    marker = manifest_row.get("topology_expectation")
    if marker == "none_by_review":
        evidence = manifest_row.get("topology_absence_evidence")
        if isinstance(evidence, str) and evidence.strip():
            return True, evidence
    text = " ".join(ext.unreadable).lower()
    explicit = (
        "no graph topology is expected" in text
        or "no process topology exists on this sheet" in text
    )
    if explicit:
        return True, "Explicit page-level review note: no graph topology expected."
    return False, ""


def classify_page(
    ext: PageExtraction, manifest_row: dict[str, Any]
) -> dict[str, Any]:
    entities = len(ext.equipment) + len(ext.components) + len(ext.instruments)
    topology = (
        len(ext.lines) + len(ext.signals) + len(ext.off_page_connectors)
    )
    worker_disposition = str(manifest_row.get("disposition") or "MISSING")
    worker_status = str(manifest_row.get("review_status") or "MISSING")
    failures: list[str] = []

    if worker_disposition == REJECTED:
        state = REJECTED
        reason = "Batch worker explicitly rejected the page."
    elif topology:
        failures.extend(topology_errors(ext, manifest_row))
        if failures:
            state = TOPOLOGY_PARTIAL
            reason = (
                "Topology records exist, but one or more U-34-equivalent "
                "evidence, crop, or endpoint checks failed."
            )
        else:
            state = TOPOLOGY_APPROVED
            reason = (
                "Populated topology passed note, crop/region, and endpoint checks."
            )
    else:
        no_topology, no_topology_reason = no_topology_expected(ext, manifest_row)
        if no_topology:
            state = TOPOLOGY_APPROVED
            reason = no_topology_reason
        elif (
            worker_disposition == "APPROVED_SYMBOLS_WITH_UNRESOLVED_TOPOLOGY"
            or worker_status == "reviewed_partial"
        ):
            state = TOPOLOGY_PARTIAL
            reason = (
                "Batch preserved symbol review but explicitly left topology "
                "unresolved or partial."
            )
        elif entities:
            state = ENTITY_REVIEWED
            reason = (
                "Only entity/tag inventory is retained; no line, signal, or "
                "off-page connector passed topology review."
            )
        else:
            state = TOPOLOGY_UNRESOLVED
            reason = (
                "No topology and no approved entity inventory; the persisted "
                "record documents unresolved or rejected source evidence."
            )

    notes = sum(
        bool(item.notes)
        for group in (
            ext.equipment,
            ext.components,
            ext.instruments,
            ext.lines,
            ext.signals,
            ext.off_page_connectors,
        )
        for item in group
    )
    notes += sum(bool(text) for text in ext.unreadable)
    validation = manifest_row.get("last_validation_result") or {}
    has_reusable_reviewed_topology = bool(topology) and not failures
    graph_approved = (
        state == TOPOLOGY_APPROVED
        and has_reusable_reviewed_topology
        and validation.get("graph_approved") is True
    )
    if graph_approved:
        disposition_reason = "Eligible for graph admission."
    elif state == REJECTED:
        disposition_reason = "Rejected pages are excluded from graph admission."
    else:
        disposition_reason = (
            "Excluded from graph admission until source-reviewed topology, "
            "valid endpoints, and an explicit approval note are present."
        )

    return {
        "state": state,
        "graph_approved": graph_approved,
        "has_reusable_reviewed_topology": has_reusable_reviewed_topology,
        "reason": reason,
        "gate_reason": disposition_reason,
        "worker_disposition": worker_disposition,
        "worker_review_status": worker_status,
        "entity_count": entities,
        "equipment_count": len(ext.equipment),
        "line_count": len(ext.lines),
        "signal_count": len(ext.signals),
        "off_page_connector_count": len(ext.off_page_connectors),
        "evidence_note_count": notes,
        "source_crop_count": crop_count(ext, manifest_row),
        "topology_gate_failures": failures,
    }


def corrected_rows() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    sources = source_map()
    originals = original_batch_rows()
    rows = []
    details = {}
    for page in range(1, 137):
        source = sources[page]
        manifest_path, worker = originals[page]
        extraction_path = ROOT / worker["extraction_json_path"]
        if not extraction_path.is_file():
            raise ValueError(f"page {page}: missing extraction {extraction_path}")
        extraction = PageExtraction.model_validate_json(
            extraction_path.read_text(encoding="utf-8")
        )
        if extraction.page != page:
            raise ValueError(f"page {page}: extraction identity mismatch")
        if extraction.sheet.drawing_number != source["drawing_stem"]:
            raise ValueError(f"page {page}: drawing identity mismatch")
        if not extraction.tiles_reviewed:
            raise ValueError(f"page {page}: no reviewed source regions")

        result = classify_page(extraction, worker)
        source_pdf = ROOT / source["source_pdf"]
        if not source_pdf.is_file():
            raise ValueError(f"page {page}: missing source PDF")
        source_revision = {
            "drawing_number": source["drawing_stem"],
            "source_pdf_path": source["source_pdf"],
            "source_pdf_page": int(source["source_page"]),
            "source_pdf_sha256": sha256(source_pdf),
            "extraction_path": worker["extraction_json_path"],
            "extraction_sha256": sha256(extraction_path),
            "reviewed_source_regions": extraction.tiles_reviewed,
        }
        row = {
            **worker,
            "page_number": page,
            "source_pdf_path": source["source_pdf"],
            "source_pdf_page": int(source["source_page"]),
            "drawing_number": source["drawing_stem"],
            "worker_manifest": str(manifest_path.relative_to(ROOT)),
            "worker_disposition": result["worker_disposition"],
            "worker_review_status": result["worker_review_status"],
            "disposition": result["state"],
            "review_status": result["state"].lower(),
            "source_revision_evidence": source_revision,
            "graph_approved": result["graph_approved"],
            "approval_reason": result["reason"],
            "graph_gate_reason": result["gate_reason"],
            "last_validation_result": {
                "schema_valid": True,
                "source_reviewed": bool(extraction.tiles_reviewed),
                "topology_gate_failures": result["topology_gate_failures"],
                "graph_approved": result["graph_approved"],
            },
            "existing_usable_review": {
                "lines": [
                    {
                        "id": line.id,
                        "from": endpoint_json(line.from_),
                        "to": endpoint_json(line.to),
                        "line_number": line.line_number,
                        "has_note": bool(line.notes),
                    }
                    for line in extraction.lines
                ],
                "signals": [
                    {"from": signal.from_, "to": signal.to, "type": signal.type}
                    for signal in extraction.signals
                ],
                "off_page_connectors": [
                    {
                        "id": connector.id,
                        "direction": connector.direction,
                        "other_drawing": connector.other_drawing,
                        "line_number": connector.line_number,
                    }
                    for connector in extraction.off_page_connectors
                ],
                "evidence_note_count": result["evidence_note_count"],
                "valid_source_crop_count": result["source_crop_count"],
            },
            "needs_source_retrace": not result["has_reusable_reviewed_topology"],
            "retrace_reason": (
                None
                if result["has_reusable_reviewed_topology"]
                else result["reason"]
            ),
        }
        rows.append(row)
        details[str(page)] = result
    return rows, details


def write_corrected_manifest(rows: list[dict[str, Any]]) -> Path:
    states = Counter(row["disposition"] for row in rows)
    graph_rows = [row for row in rows if row["graph_approved"]]
    manifest = {
        "schema_version": "1.0",
        "plant_id": "u-32",
        "plant_name": "U-32 P&ID-only",
        "scope": "136 original U-32 P&ID pages only; no PFD input",
        "pfd_inputs_used": False,
        "page_count": 136,
        "state_counts": {state: states[state] for state in sorted(STATES)},
        "approved_graph_dispositions": [TOPOLOGY_APPROVED],
        "graph_admission_dispositions": [TOPOLOGY_APPROVED],
        "graph_approved_page_count": len(graph_rows),
        "graph_approved_pages": [row["page_number"] for row in graph_rows],
        "queue": rows,
    }
    path = PID_ONLY / "approval_manifest.contract.json"
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def reviewed_path(root: Path, relative: Any, field: str, page: int) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError(f"Page {page}: missing {field}")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Page {page}: missing or unsafe {field}: {path}")
    return path


def load_approved(
    root: Path, manifest: dict[str, Any]
) -> list[tuple[dict[str, Any], PageExtraction]]:
    if manifest.get("pfd_inputs_used") is not False:
        raise ValueError("PFD input is forbidden")
    allowed = set(manifest.get("approved_graph_dispositions") or ())
    if allowed != APPROVED_GRAPH_DISPOSITIONS:
        raise ValueError("Manifest contains an unsafe graph approval policy")
    queue = manifest.get("queue")
    if not isinstance(queue, list):
        raise ValueError("Manifest queue is missing")
    pages = [entry.get("page_number") for entry in queue]
    if len(pages) != manifest.get("page_count") or len(set(pages)) != len(pages):
        raise ValueError("Manifest page count or uniqueness is invalid")

    approved: list[tuple[dict[str, Any], PageExtraction]] = []
    seen_tags: dict[str, tuple[int, str, str | None, str]] = {}
    for entry in queue:
        disposition = entry.get("disposition")
        if disposition not in allowed or entry.get("graph_approved") is not True:
            continue
        page = entry["page_number"]
        validation = entry.get("last_validation_result") or {}
        if validation.get("schema_valid") is not True or validation.get("source_reviewed") is not True:
            raise ValueError(f"Page {page}: schema and source review are required")
        if validation.get("graph_approved") is not True:
            raise ValueError(f"Page {page}: validation graph approval is required")
        if validation.get("topology_gate_failures"):
            raise ValueError(f"Page {page}: topology gate failed")

        evidence = entry.get("source_revision_evidence") or {}
        for field in ("source_pdf_path", "source_pdf_sha256", "extraction_sha256"):
            if not evidence.get(field):
                raise ValueError(f"Page {page}: missing source revision evidence {field}")
        if evidence.get("source_pdf_path") != entry.get("source_pdf_path"):
            raise ValueError(f"Page {page}: source PDF does not match reviewed revision")
        if evidence.get("extraction_path") != entry.get("extraction_json_path"):
            raise ValueError(f"Page {page}: extraction does not match reviewed revision")
        source_pdf = reviewed_path(root, entry.get("source_pdf_path"), "source_pdf_path", page)
        reviewed_path(root, entry.get("render_path"), "render_path", page)
        extraction_path = reviewed_path(
            root, entry.get("extraction_json_path"), "extraction_json_path", page
        )
        if sha256(source_pdf) != evidence["source_pdf_sha256"]:
            raise ValueError(f"Page {page}: source PDF changed after review")
        if sha256(extraction_path) != evidence["extraction_sha256"]:
            raise ValueError(f"Page {page}: extraction changed after review")

        extraction = PageExtraction.model_validate_json(
            extraction_path.read_text(encoding="utf-8")
        )
        if extraction.page != page or not extraction.sheet.drawing_number:
            raise ValueError(f"Page {page}: extraction identity does not match manifest")
        if extraction.sheet.drawing_number != evidence.get("drawing_number"):
            raise ValueError(f"Page {page}: drawing number does not match reviewed source")
        if evidence.get("source_pdf_page") != entry.get("source_pdf_page"):
            raise ValueError(f"Page {page}: source PDF page changed after review")
        if not extraction.tiles_reviewed:
            raise ValueError(f"Page {page}: no reviewed source regions")
        if set(evidence.get("reviewed_source_regions") or ()) != set(extraction.tiles_reviewed):
            raise ValueError(f"Page {page}: reviewed source regions changed after review")
        if not (extraction.lines or extraction.signals):
            raise ValueError(f"Page {page}: topology approval has no reviewed relationship")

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

        item_ids = endpoint_ids(extraction)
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
        if any(signal.from_ not in item_ids or signal.to not in item_ids for signal in extraction.signals):
            raise ValueError(f"Page {page}: signal has an undefined local endpoint")
        approved.append((entry, extraction))

    if not approved:
        raise ValueError("No authorized topology-approved source revisions")
    return approved


def load_graph_approved(manifest_path: Path) -> list[tuple[dict[str, Any], PageExtraction]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return load_approved(ROOT, manifest)


def build_approved_graph(root: Path, manifest: dict[str, Any]):
    approved = load_approved(root, manifest)
    pages = [extraction for _, extraction in approved]
    return build_graph(
        pages,
        manifest["plant_id"],
        manifest["plant_name"],
    )


def dry_run_report(
    rows: list[dict[str, Any]], details: dict[str, dict[str, Any]]
) -> Path:
    states = Counter(row["disposition"] for row in rows)
    state_counts = {state: states[state] for state in sorted(STATES)}
    graph_true = sum(row["graph_approved"] for row in rows)
    usable = [row for row in rows if not row["needs_source_retrace"]]
    zero = [
        row
        for row in rows
        if row["existing_usable_review"]["lines"] == []
        and row["existing_usable_review"]["signals"] == []
        and row["existing_usable_review"]["off_page_connectors"] == []
    ]
    report = {
        "mode": "dry_run_only",
        "graph_built": False,
        "duckdb_built": False,
        "explorer_built": False,
        "pfd_inputs_used": False,
        "state_counts": state_counts,
        "graph_approved_true": graph_true,
        "graph_approved_false": len(rows) - graph_true,
        "needs_retrace_count": sum(row["needs_source_retrace"] for row in rows),
        "usable_review_pages": [
            {
                "page": row["page_number"],
                "drawing_number": row["drawing_number"],
                "graph_approved": row["graph_approved"],
                **row["existing_usable_review"],
            }
            for row in usable
        ],
        "currently_approved_zero_relationships": [
            {
                "page": row["page_number"],
                "drawing_number": row["drawing_number"],
                "worker_disposition": row["worker_disposition"],
                "restored_state": row["disposition"],
                "graph_approved": row["graph_approved"],
                "reason": row["approval_reason"],
                "requires_new_source_review": row["needs_source_retrace"],
            }
            for row in zero
        ],
        "pages": details,
    }
    path = PID_ONLY / "approval_contract_dry_run.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return path


def markdown_report(data_path: Path) -> Path:
    data = json.loads(data_path.read_text(encoding="utf-8"))
    lines = [
        "# U-32 P&ID approval dry run",
        "",
        "No graph, DuckDB, or explorer was generated.",
        "",
        "| State | Count |",
        "|---|---:|",
    ]
    for state in (ENTITY_REVIEWED, TOPOLOGY_PARTIAL, TOPOLOGY_UNRESOLVED,
                  TOPOLOGY_APPROVED, REJECTED):
        lines.append(f"| {state} | {data['state_counts'][state]} |")
    lines += [
        "",
        f"- `graph_approved: true`: {data['graph_approved_true']}",
        f"- `graph_approved: false`: {data['graph_approved_false']}",
        f"- New source-review/topology reconstruction required: "
        f"{data['needs_retrace_count']}",
        "",
        "## Existing usable reviewed topology",
        "",
        "| Page | Drawing | Lines | Signals | Connectors | Evidence notes | Crops | Graph approved |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in data["usable_review_pages"]:
        approved = str(row["graph_approved"]).lower()
        lines.append(
            f"| {row['page']} | {row['drawing_number']} | {len(row['lines'])} | "
            f"{len(row['signals'])} | {len(row['off_page_connectors'])} | "
            f"{row['evidence_note_count']} | {row['valid_source_crop_count']} | "
            f"{approved} |"
        )
    lines += [
        "",
        "## Currently APPROVED pages with zero topology",
        "",
        "These pages do not qualify for graph admission under the restored gate. "
        "The complete per-page reason list is in `approval_contract_dry_run.json`.",
        "",
        "| Page | Drawing | Restored state | Why excluded |",
        "|---:|---|---|---|",
    ]
    for row in data["currently_approved_zero_relationships"]:
        lines.append(
            f"| {row['page']} | {row['drawing_number']} | "
            f"{row['restored_state']} | {row['reason'].replace('|', '/')} |"
        )
    path = PID_ONLY / "approval_contract_dry_run.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--write-corrected-manifest",
        action="store_true",
        help="Write the corrected full queue plus graph admission flags.",
    )
    parser.add_argument(
        "--validate-corrected-manifest",
        action="store_true",
        help="Verify the corrected manifest and return the graph-approved pages.",
    )
    args = parser.parse_args()
    rows, details = corrected_rows()
    report_path = dry_run_report(rows, details)
    markdown_report(report_path)
    manifest_path = None
    if args.write_corrected_manifest:
        manifest_path = write_corrected_manifest(rows)
    if args.validate_corrected_manifest:
        if manifest_path is None:
            manifest_path = PID_ONLY / "approval_manifest.contract.json"
        approved = load_graph_approved(manifest_path)
        print("validated graph-approved pages:", [row["page_number"] for row, _ in approved])
    counts = Counter(row["disposition"] for row in rows)
    print("state counts:", dict(sorted(counts.items())))
    print("graph_approved true:", sum(row["graph_approved"] for row in rows))
    print("graph_approved false:", sum(not row["graph_approved"] for row in rows))
    print("dry-run report:", report_path.relative_to(ROOT))
    if manifest_path:
        print("corrected manifest:", manifest_path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
