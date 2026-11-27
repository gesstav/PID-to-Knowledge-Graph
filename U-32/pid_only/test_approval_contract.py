import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = ROOT / "U-32" / "pid_only" / "approval_workflow.py"
spec = importlib.util.spec_from_file_location("u32_approval_workflow", WORKFLOW_PATH)
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)


def extraction(page: int = 1, *, with_line: bool = True):
    equipment = [
        {"id": "A", "tag": "A", "kind": "pump", "notes": "reviewed symbol A"},
        {"id": "B", "tag": "B", "kind": "vessel", "notes": "reviewed symbol B"},
    ]
    data = {
        "page": page,
        "sheet": {"drawing_number": f"sheet-{page}"},
        "equipment": equipment,
        "tiles_reviewed": [f"review/page_{page}.png"],
    }
    if with_line:
        data["lines"] = [
            {
                "id": "line",
                "from": "A",
                "to": "B",
                "line_number": '1"-PL-1',
                "notes": "reviewed both attachments",
            }
        ]
    return workflow.PageExtraction.model_validate(data)


def approved_row(root: Path, page: int = 1, *, graph_approved: bool = True):
    ext = extraction(page)
    source_path = root / f"source_{page}.pdf"
    render_path = root / f"render_{page}.png"
    extraction_path = root / f"page_{page}.json"
    source_path.write_bytes(f"source-{page}".encode())
    render_path.write_bytes(f"render-{page}".encode())
    extraction_path.write_text(ext.model_dump_json(by_alias=True) + "\n", encoding="utf-8")
    row = {
        "page_number": page,
        "drawing_number": ext.sheet.drawing_number,
        "source_pdf_path": source_path.name,
        "source_pdf_page": 1,
        "render_path": render_path.name,
        "extraction_json_path": extraction_path.name,
        "disposition": workflow.TOPOLOGY_APPROVED,
        "graph_approved": graph_approved,
        "last_validation_result": {
            "schema_valid": True,
            "source_reviewed": True,
            "topology_gate_failures": [],
            "graph_approved": graph_approved,
        },
        "source_revision_evidence": {
            "drawing_number": ext.sheet.drawing_number,
            "source_pdf_path": source_path.name,
            "source_pdf_page": 1,
            "source_pdf_sha256": workflow.sha256(source_path),
            "extraction_path": extraction_path.name,
            "extraction_sha256": workflow.sha256(extraction_path),
            "reviewed_source_regions": ext.tiles_reviewed,
        },
    }
    return row, ext


def manifest(*rows):
    return {
        "plant_id": "test-u32",
        "plant_name": "Test U-32",
        "pfd_inputs_used": False,
        "page_count": len(rows),
        "approved_graph_dispositions": [workflow.TOPOLOGY_APPROVED],
        "queue": list(rows),
    }


def test_zero_relationship_approval_does_not_become_topology_approved():
    result = workflow.classify_page(
        extraction(with_line=False),
        {
            "disposition": "APPROVED",
            "review_status": "approved",
            "approved_relationship_count": 0,
            "last_validation_result": {"schema_valid": True, "source_reviewed": True},
        },
    )

    assert result["state"] == workflow.ENTITY_REVIEWED
    assert result["graph_approved"] is False
    assert result["has_reusable_reviewed_topology"] is False


def test_entity_reviewed_cannot_enter_approved_loader(tmp_path):
    valid, _ = approved_row(tmp_path)
    entity = dict(valid)
    entity.update(
        page_number=2,
        disposition=workflow.ENTITY_REVIEWED,
        graph_approved=True,
    )
    entity["last_validation_result"] = {
        **valid["last_validation_result"],
        "graph_approved": True,
    }

    loaded = workflow.load_approved(tmp_path, manifest(valid, entity))

    assert [row["page_number"] for row, _ in loaded] == [1]


def test_partial_and_unresolved_worker_dispositions_survive_consolidation():
    rows, _ = workflow.corrected_rows()
    by_page = {row["page_number"]: row for row in rows}

    assert by_page[70]["disposition"] == workflow.TOPOLOGY_PARTIAL
    assert by_page[70]["worker_disposition"] == "APPROVED_SYMBOLS_WITH_UNRESOLVED_TOPOLOGY"
    assert by_page[78]["disposition"] == workflow.TOPOLOGY_UNRESOLVED
    assert by_page[78]["worker_disposition"] == "NO_TOPOLOGY_RETAINED"
    assert by_page[70]["graph_approved"] is False
    assert by_page[78]["graph_approved"] is False


def test_graph_approval_defaults_false():
    result = workflow.classify_page(
        extraction(),
        {"disposition": "APPROVED", "review_status": "approved"},
    )

    assert result["state"] == workflow.TOPOLOGY_APPROVED
    assert result["graph_approved"] is False
    assert result["has_reusable_reviewed_topology"] is True


@pytest.mark.parametrize("changed_revision", ["source_pdf", "extraction"])
def test_stale_source_or_extraction_revision_is_rejected(tmp_path, changed_revision):
    row, _ = approved_row(tmp_path)
    if changed_revision == "source_pdf":
        (tmp_path / row["source_pdf_path"]).write_bytes(b"changed source")
        expected = "source PDF changed"
    else:
        path = tmp_path / row["extraction_json_path"]
        path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        expected = "extraction changed"

    with pytest.raises(ValueError, match=expected):
        workflow.load_approved(tmp_path, manifest(row))


def test_valid_approved_topology_reaches_graph_builder_unchanged(tmp_path, monkeypatch):
    row, expected = approved_row(tmp_path)
    captured = []

    def capture_build(pages, plant_id, plant_name, source_file=None):
        captured.extend(pages)
        return {"plant_id": plant_id, "plant_name": plant_name}

    monkeypatch.setattr(workflow, "build_graph", capture_build)
    result = workflow.build_approved_graph(tmp_path, manifest(row))

    assert result == {"plant_id": "test-u32", "plant_name": "Test U-32"}
    assert captured == [expected]
    assert captured[0] is not expected
    assert captured[0].model_dump(mode="json", by_alias=True) == expected.model_dump(
        mode="json", by_alias=True
    )


def test_valid_approved_topology_builds_with_existing_graph_builder(tmp_path):
    row, _ = approved_row(tmp_path)

    graph = workflow.build_approved_graph(tmp_path, manifest(row))

    assert graph.plant.id == "test-u32"
    assert any(edge.type == "FLOWS_TO" for edge in graph.edges)
    assert len([node for node in graph.nodes if node.type == "Sheet"]) == 1
