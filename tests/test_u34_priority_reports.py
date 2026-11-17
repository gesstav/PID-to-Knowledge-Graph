import importlib.util
import json
import sys
from pathlib import Path


def test_priority_report_records_signal_and_branch_provenance(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "u34_report", root / "tools" / "report_u34_priority_batch.py"
    )
    report = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(report)

    rebuild = tmp_path / "rebuild"
    rebuild.mkdir()
    queue = []
    for page in report.PRIORITY_PAGES:
        extraction = {
            "page": page,
            "sheet": {"drawing_number": f"sheet-{page}"},
            "signals": [{"from": "IS-151", "to": "XV-165"}] if page == 3 else [],
            "lines": [{
                "id": "branch",
                "from": {"line": "header"},
                "to": "pump",
            }] if page == 4 else [],
            "tiles_reviewed": ["tile.png"],
        }
        (tmp_path / f"page_{page}.json").write_text(json.dumps(extraction))
        (tmp_path / f"legacy_{page}.json").write_text("{}")
        queue.append({
            "page_number": page,
            "extraction_json_path": f"page_{page}.json",
            "legacy_placeholder_path": f"legacy_{page}.json",
            "source_pdf_path": f"source_{page}.pdf",
            "render_path": f"render_{page}.png",
            "pdf_filename": f"source_{page}.pdf",
            "disposition": "REVIEW_REQUIRED",
            "processed_status": "partial_review",
        })
    manifest = {
        "queue": queue,
        "approved_graph_dispositions": ["NEW_EXTRACTED"],
        "pdf_count": len(queue),
        "page_count": len(queue),
    }
    queue[0]["disposition"] = "NEW_EXTRACTED"
    queue[0]["last_validation_result"] = {"graph_approved": False}
    (rebuild / "input_pid_manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(report, "ROOT", tmp_path)
    monkeypatch.setattr(report, "REBUILD", rebuild)
    monkeypatch.setattr(sys, "argv", ["report", "--batch", "test"])

    report.main()

    qa = json.loads((rebuild / "qa" / "test.json").read_text())
    updated_manifest = json.loads((rebuild / "input_pid_manifest.json").read_text())
    provenance = json.loads((rebuild / "provenance" / "test.json").read_text())
    reconciliation = json.loads((rebuild / "connector_reconciliation" / "test.json").read_text())
    assert qa["signal_relationships"] == 1
    assert qa["graph_approved_pages"] == 0
    assert not updated_manifest["queue"][0]["last_validation_result"]["graph_approved"]
    assert provenance["relationships"][0]["local_id"] == "signal_1"
    assert provenance["relationships"][0]["source_pdf"] == "source_3.pdf"
    assert provenance["items"][0]["local_id"] == "signal_1"
    assert provenance["relationships"][1]["from"]["line"] == "header"
    assert not any(
        match["outgoing"]["page"] == 21 and match["incoming"]["page"] == 23
        for match in reconciliation["matched"]
    )
