import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
WORKFLOW_PATH = ROOT / "U-32" / "pid_only" / "route_first" / "route_review_workflow.py"
spec = importlib.util.spec_from_file_location("u32_route_review_workflow", WORKFLOW_PATH)
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)


def test_validation_manifest_is_three_pid_pages_only():
    manifest = json.loads(workflow.DEFAULT_MANIFEST.read_text(encoding="utf-8"))

    assert manifest["pfd_inputs_used"] is False
    assert [page["page"] for page in manifest["pages"]] == [7, 30, 33]

    sources = workflow.source_rows()
    for review in manifest["pages"]:
        assert review["page"] in sources
        assert review["drawing_number"] == sources[review["page"]]["drawing_stem"]


@pytest.mark.parametrize("page_number", [7, 30, 33])
def test_each_validation_review_has_material_route_evidence(page_number):
    manifest = json.loads(workflow.DEFAULT_MANIFEST.read_text(encoding="utf-8"))
    review = next(page for page in manifest["pages"] if page["page"] == page_number)

    checked, extraction_path = workflow.validate_review(review, workflow.source_rows())
    original = json.loads(extraction_path.read_text(encoding="utf-8"))
    summary = workflow.review_summary(checked, [], original)

    assert summary["material_recovery"] is True
    assert summary["lines_populated"] + summary["signals_populated"] > 0
    assert summary["targeted_source_regions_created"] == 0
    assert checked["discovered_endpoints"]
    assert all(route["page"] == page_number for route in checked["routes"])
    assert all(
        route["drawing_number"] == checked["drawing_number"]
        for route in checked["routes"]
    )


def test_page_change_is_rejected_by_drawing_identity():
    manifest = json.loads(workflow.DEFAULT_MANIFEST.read_text(encoding="utf-8"))
    review = manifest["pages"][0]
    review["page"] = 6

    with pytest.raises(ValueError, match="drawing number does not match"):
        workflow.validate_review(review, workflow.source_rows())


def _route(direction, orientation=None):
    route = {"source_endpoint": "A", "target_endpoint": "B", "direction": direction}
    if orientation is not None:
        route["orientation"] = orientation
    return route


def test_shown_orientation_must_name_route_endpoints_with_evidence():
    good = {"state": "SHOWN", "source_endpoint": "B", "target_endpoint": "A", "drawing_evidence": "arrow"}
    workflow.validate_orientation(_route("shown", good), "r")
    with pytest.raises(ValueError):
        workflow.validate_orientation(
            _route("shown", {**good, "target_endpoint": "C"}), "r"
        )
    with pytest.raises(ValueError):
        workflow.validate_orientation(_route("shown", {**good, "drawing_evidence": " "}), "r")


def test_unknown_orientation_requires_unknown_direction():
    with pytest.raises(ValueError):
        workflow.validate_orientation(_route("shown", {"state": "UNKNOWN"}), "r")
    workflow.validate_orientation(_route("unknown", {"state": "UNKNOWN"}), "r")
