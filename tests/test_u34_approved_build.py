import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("u34_build", ROOT / "tools" / "build_u34_approved.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def fixture_page(root, page, direction, equipment):
    extraction = {
        "page": page,
        "sheet": {"drawing_number": f"sheet-{page}"},
        "equipment": [{"id": equipment, "tag": equipment, "kind": "pump", "notes": "visible"}],
        "off_page_connectors": [{
            "id": "connector", "tag": f"sheet-{3 - page}", "direction": direction,
            "line_number": '8"-PG-1', "other_item": f"P-00{3 - page}", "notes": "visible",
        }],
        "lines": [{
            "id": "line", "from": equipment if direction == "out" else "connector",
            "to": "connector" if direction == "out" else equipment, "notes": "traced",
        }],
        "tiles_reviewed": ["tile.png"],
    }
    (root / f"page_{page}.json").write_text(json.dumps(extraction))
    (root / f"source_{page}.pdf").write_bytes(b"source")
    (root / f"render_{page}.png").write_bytes(b"render")
    return {
        "page_number": page, "pdf_filename": f"source_{page}.pdf",
        "source_pdf_path": f"source_{page}.pdf", "render_path": f"render_{page}.png",
        "extraction_json_path": f"page_{page}.json",
        "disposition": "NEW_EXTRACTED",
        "source_revision_evidence": {"drawing_number": f"sheet-{page}"},
        "last_validation_result": {"schema_valid": True, "graph_approved": True},
    }


def fixture_manifest(root):
    return {
        "plant_id": "test", "plant_name": "Test",
        "approved_graph_dispositions": ["NEW_EXTRACTED", "CARRIED_FORWARD_VERIFIED"],
        "page_count": 3, "pdf_count": 3,
        "queue": [
            fixture_page(root, 1, "out", "P-001"),
            fixture_page(root, 2, "in", "P-002"),
            {"page_number": 3, "pdf_filename": "unapproved.pdf",
             "disposition": "REVIEW_REQUIRED", "extraction_json_path": "does-not-exist.json"},
        ],
    }


def test_approved_only_build_requires_explicit_connector_match(tmp_path):
    manifest = fixture_manifest(tmp_path)
    approved = build.load_approved(tmp_path, manifest)
    graph, linked = build.build_verified(manifest, approved, {"matched": []})
    assert len(approved) == 2
    assert not linked
    assert not any(e.attributes.get("off_page") for e in graph.edges)

    match = {
        "status": "source_verified_match", "match_evidence": ["reviewed both drawings"],
        "line_number": '8"-PG-1', "outgoing": {"page": 1, "to": "P-002"},
        "incoming": {"page": 2, "from": "P-001"},
    }
    graph, linked = build.build_verified(manifest, approved, {"matched": [match]})
    assert len(linked) == 2
    edge = next(e for e in graph.edges if e.attributes.get("off_page"))
    assert len(edge.attributes["source_evidence"]) == 2
    assert all(e.attributes.get("source_evidence") and not e.derived for e in graph.edges)
    assert all(n.provenance for n in graph.nodes if n.type != "Plant")
    assert {p.page for n in graph.nodes for p in n.provenance} == {1, 2}
    match["incoming"]["from"] = "stale"
    with pytest.raises(ValueError, match="Stale connector"):
        build.build_verified(manifest, approved, {"matched": [match]})
    match["incoming"]["from"] = "P-001"
    approved[0][1].off_page_connectors[0].tag = "sheet-3"
    with pytest.raises(ValueError, match="drawing reference mismatch"):
        build.build_verified(manifest, approved, {"matched": [match]})


def test_rejects_unapproved_or_ambiguous_evidence(tmp_path):
    manifest = fixture_manifest(tmp_path)
    manifest["queue"][0]["last_validation_result"]["graph_approved"] = False
    with pytest.raises(ValueError, match="approval"):
        build.load_approved(tmp_path, manifest)
    manifest["queue"][0]["last_validation_result"]["graph_approved"] = True
    manifest["approved_graph_dispositions"].append("REVIEW_REQUIRED")
    with pytest.raises(ValueError, match="unsafe"):
        build.load_approved(tmp_path, manifest)
    manifest["approved_graph_dispositions"].remove("REVIEW_REQUIRED")
    approved = build.load_approved(tmp_path, manifest)
    match = {
        "status": "requires_review", "match_evidence": ["not verified"],
        "line_number": '8"-PG-1', "outgoing": {"page": 1}, "incoming": {"page": 2},
    }
    with pytest.raises(ValueError, match="unverified"):
        build.build_verified(manifest, approved, {"matched": [match]})


def test_rejects_duplicate_tags_and_mixed_exchanger_circuits(tmp_path):
    manifest = fixture_manifest(tmp_path)
    second = tmp_path / "page_2.json"
    data = json.loads(second.read_text())
    data["equipment"][0]["tag"] = "P-001"
    second.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Duplicate tag"):
        build.load_approved(tmp_path, manifest)

    data["equipment"][0].update(tag="P-002", kind="heat_exchanger")
    data["equipment"].append({"id": "C", "tag": "P-003", "kind": "pump", "notes": "visible"})
    data["lines"][0]["service"] = "PG"
    data["lines"].append({"id": "second", "from": "P-002", "to": "C", "service": "PZ",
                          "notes": "visible"})
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    with pytest.raises(ValueError, match="circuit separation"):
        build.build_verified(manifest, approved, {"matched": []})
    data["lines"][1]["service"] = "PG"
    data["equipment"][0]["attributes"] = {"verified_single_circuit_lines": ["line"]}
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    with pytest.raises(ValueError, match="circuit separation"):
        build.build_verified(manifest, approved, {"matched": []})

    data["lines"][1]["service"] = "PZ"
    data["equipment"][0]["attributes"] = {
        "verified_single_circuit_lines": ["line", "second"],
        "verified_service_transition": {
            "line_services": {"line": "PG", "second": "PL"},
            "evidence": "Visually traced the same process circuit.",
        },
    }
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    with pytest.raises(ValueError, match="circuit separation"):
        build.build_verified(manifest, approved, {"matched": []})
    data["equipment"][0]["attributes"]["verified_service_transition"]["line_services"]["second"] = "PZ"
    data["equipment"][0]["attributes"]["verified_service_transition"]["evidence"] = ""
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    with pytest.raises(ValueError, match="circuit separation"):
        build.build_verified(manifest, approved, {"matched": []})
    data["equipment"][0]["attributes"]["verified_service_transition"]["evidence"] = "Same circuit traced."
    data["lines"][1]["from"], data["lines"][1]["to"] = "C", "P-002"
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    with pytest.raises(ValueError, match="circuit separation"):
        build.build_verified(manifest, approved, {"matched": []})
    data["lines"][1]["from"], data["lines"][1]["to"] = "P-002", "C"
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    build.build_verified(manifest, approved, {"matched": []})


def test_accepts_duplicate_tag_only_with_verified_identity_evidence(tmp_path):
    manifest = fixture_manifest(tmp_path)
    second = tmp_path / "page_2.json"
    data = json.loads(second.read_text())
    data["equipment"][0]["tag"] = "P-001"
    second.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Duplicate tag"):
        build.load_approved(tmp_path, manifest)

    data["equipment"][0]["attributes"] = {
        "identity_verified_duplicate_of_page": 1,
        "identity_verification_evidence": "The source explicitly identifies the same tagged pump.",
    }
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    assert len(approved) == 2
    graph, _ = build.build_verified(manifest, approved, {"matched": []})
    merged = next(node for node in graph.nodes if node.id == "P-001")
    assert {p.page for p in merged.provenance} == {1, 2}


def test_validates_independent_exchanger_process_sides(tmp_path):
    manifest = fixture_manifest(tmp_path)
    second = tmp_path / "page_2.json"
    data = json.loads(second.read_text())
    data["equipment"] = [
        {"id": "P-002", "tag": "P-002", "kind": "heat_exchanger", "notes": "visible"},
        *[
            {"id": tag, "tag": tag, "kind": "pump", "notes": "visible"}
            for tag in ("P-002A", "P-002B", "P-002C", "P-002D")
        ],
    ]
    data["off_page_connectors"] = []
    data["lines"] = [
        {"id": "side_a_in", "from": "P-002A", "to": "P-002", "service": "PL", "notes": "traced"},
        {"id": "side_a_out", "from": "P-002", "to": "P-002B", "service": "PL", "notes": "traced"},
        {"id": "side_b_in", "from": "P-002C", "to": "P-002", "service": "PL", "notes": "traced"},
        {"id": "side_b_out", "from": "P-002", "to": "P-002D", "service": "PL", "notes": "traced"},
    ]
    data["equipment"][0]["attributes"] = {
        "verified_single_circuit_lines": [
            "side_a_in", "side_a_out", "side_b_in", "side_b_out",
        ],
        "verified_process_sides": {
            "process_a": {"inlet": "side_a_in", "outlet": "side_a_out"},
            "process_b": {"inlet": "side_b_in", "outlet": "side_b_out"},
        },
    }
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    graph, _ = build.build_verified(manifest, approved, {"matched": []})
    exchanger = next(node for node in graph.nodes if node.id == "P-002")
    assert set(exchanger.attributes["verified_process_sides"]) == {"process_a", "process_b"}

    data["equipment"][0]["attributes"]["verified_process_sides"]["process_b"] = {
        "inlet": "side_b_out", "outlet": "side_b_in",
    }
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    with pytest.raises(ValueError, match="invalid process_b process side"):
        build.build_verified(manifest, approved, {"matched": []})

    data["equipment"][0]["attributes"] = {
        "verified_single_circuit_lines": ["side_a_in", "side_a_out"],
        "verified_independent_process_lines": ["side_b_in", "side_b_out"],
    }
    second.write_text(json.dumps(data))
    approved = build.load_approved(tmp_path, manifest)
    graph, _ = build.build_verified(manifest, approved, {"matched": []})
    exchanger = next(node for node in graph.nodes if node.id == "P-002")
    assert exchanger.attributes["verified_independent_process_lines"] == [
        "side_b_in", "side_b_out",
    ]


def test_does_not_infer_item_link_for_connector_with_an_explicit_line(tmp_path):
    manifest = fixture_manifest(tmp_path)
    second = tmp_path / "page_2.json"
    data = json.loads(second.read_text())
    data["off_page_connectors"] = []
    data["lines"] = []
    second.write_text(json.dumps(data))

    approved = build.load_approved(tmp_path, manifest)
    builder = build.GraphBuilder(manifest["plant_id"], manifest["plant_name"])
    builder.add_items(approved[0][1])
    builder.add_items(approved[1][1])
    builder.add_connectivity(approved[0][1])
    builder.link_off_page()
    assert not any(
        edge.derived and edge.attributes.get("linked_by") == "other_item"
        for edge in builder.edges
    )
    assert any(edge.type == "FLOWS_TO" and edge.source == "P-001"
               for edge in builder.edges)


def test_enriches_existing_semantic_relationship_without_duplicate(tmp_path):
    manifest = fixture_manifest(tmp_path)
    for entry in manifest["queue"][:2]:
        extraction = json.loads((tmp_path / entry["extraction_json_path"]).read_text())
        extraction["lines"][0]["line_number"] = '8"-PG-1'
        extraction["lines"][0]["service"] = "PG"
        (tmp_path / entry["extraction_json_path"]).write_text(json.dumps(extraction))
    approved = build.load_approved(tmp_path, manifest)
    graph, _ = build.build_verified(manifest, approved, {"matched": [{
        "status": "source_verified_match",
        "match_evidence": ["reviewed both drawings"],
        "line_number": '8"-PG-1',
        "outgoing": {"page": 1, "to": "P-002"},
        "incoming": {"page": 2, "from": "P-001"},
    }]})
    existing = build.Edge(
        id="DBPD-1",
        source="P-001",
        target="P-002",
        type="FEEDS",
        derived=False,
        attributes={
            "relationship_text": "P-001 feeds P-002",
            "existing_document_evidence": [{
                "source_type": "DBPD",
                "document": "persisted_dbpd.json",
            }],
        },
    )
    graph.edges.append(existing)
    stats = build.reconcile_equipment_relationships(graph, {
        "equipment_relationships": [
            {
                "upstream_equipment": "P-001",
                "downstream_equipment": "P-002",
                "line_number": '8"-PG-1',
                "service": "PG",
                "pid_sheet": "sheet-1 -> sheet-2",
                "source_evidence": ["both P&ID endpoints were reviewed"],
                "existing_evidence": [{
                    "source_type": "DBPD",
                    "document": "persisted_dbpd.json",
                }],
            },
            {
                "upstream_equipment": "P-001",
                "downstream_equipment": "P-002",
                "line_number": '8"-PG-1',
                "service": "PG",
                "pid_sheet": "sheet-1 -> sheet-2",
                "source_evidence": ["reciprocal connector verified"],
            },
        ],
    })
    feeds = [edge for edge in graph.edges if edge.type == "FEEDS"]
    assert len(feeds) == 1
    assert feeds[0].id == "DBPD-1"
    assert feeds[0].attributes["line_number"] == '8"-PG-1'
    assert feeds[0].attributes["relationship_text"] == "P-001 feeds P-002"
    assert len(feeds[0].attributes["source_evidence"]) == 4
    assert feeds[0].attributes["existing_document_evidence"] == [{
        "source_type": "DBPD",
        "document": "persisted_dbpd.json",
    }]
    assert stats["relationships_enriched_with_pid"] == 1
    assert stats["relationships_enriched_with_line_number"] == 1
    assert stats["duplicate_semantic_relationships_merged"] == 1


def test_leaves_existing_text_only_relationship_when_pid_endpoints_do_not_match(tmp_path):
    manifest = fixture_manifest(tmp_path)
    approved = build.load_approved(tmp_path, manifest)
    graph, _ = build.build_verified(manifest, approved, {"matched": []})
    existing = build.Edge(
        id="WALP-1",
        source="P-001",
        target="P-002",
        type="FEEDS",
        derived=False,
        attributes={"relationship_text": "P-001 feeds P-002"},
    )
    graph.edges.append(existing)
    stats = build.reconcile_equipment_relationships(graph, {
        "equipment_relationships": [{
            "upstream_equipment": "P-001",
            "downstream_equipment": "P-002",
            "line_number": '99"-PG-9',
            "service": "PG",
        }],
    })
    assert graph.edges[-1] == existing
    assert "line_number" not in existing.attributes
    assert stats["relationships_remaining_text_only"] == 1
    assert stats["relationships_enriched_with_pid"] == 0


def test_rejects_cross_page_endpoint_fallback(tmp_path):
    manifest = fixture_manifest(tmp_path)
    first = tmp_path / "page_1.json"
    data = json.loads(first.read_text())
    data["lines"][0]["from"] = "P-002"
    first.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="undefined local endpoint"):
        build.load_approved(tmp_path, manifest)
