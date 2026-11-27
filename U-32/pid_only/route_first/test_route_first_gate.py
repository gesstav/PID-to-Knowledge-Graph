import pytest
import route_first_gate as gate


def make_context(
    *,
    endpoints=("A", "B"),
    measured=("A", "B"),
    connectors=None,
    measured_connectors=(),
    paired=(),
    drawing_matches=True,
):
    review = {
        "drawing_number": "222-32-50-099",
        "discovered_endpoints": [
            {
                "id": eid,
                "category": "equipment",
                "kind": "shared_manifold_junction" if eid == "MANIFOLD" else "pump",
                "tag": eid,
                "source_regions": ["R1"],
                "bbox": [0.1, 0.1, 0.2, 0.2],
                "review_status": "SOURCE_REVIEWED",
                "evidence_note": "drawn",
            }
            for eid in endpoints
        ],
        "off_page_connectors": [
            {
                "id": cid,
                "direction": "out",
                "other_drawing": "222-32-50-100",
                "line_identifier": "4-PL-1",
                "source_regions": ["R1"],
                "bbox": [0.5, 0.5, 0.6, 0.6],
                "review_status": "SOURCE_REVIEWED",
                "evidence_note": "flag",
            }
            for cid in (connectors or ())
        ],
        "bbox_provenance": {
            "measured_endpoint_ids": list(measured),
            "remeasured_connector_ids": list(measured_connectors),
            "needs_coordinate_review_connector_ids": [],
        },
    }
    sidecar = {
        "page": 99,
        "native_raster": RASTER,
        "source_identity": IDENTITY,
        "endpoints": [
            {"id": eid, "measurement_status": "NATIVE_MEASURED",
             "object_bbox": [10, 20, 110, 90], "tag_bbox": None}
            for eid in measured
        ],
        "connector_measurements": [
            {"id": cid, "measurement_status": "NATIVE_MEASURED",
             "object_bbox": [10, 20, 110, 90]}
            for cid in measured_connectors
        ],
    }
    ctx = gate.build_context(99, review, "222-32-50-099", sidecar)
    ctx.drawing_matches = drawing_matches
    ctx.paired.update(paired)
    return ctx


def make_route(source, target, relation, direction="shown"):
    return {
        "id": f"R-{source}-{target}",
        "kind": "process",
        "source_endpoint": source,
        "target_endpoint": target,
        "direction": direction,
        "line_identifier": "4-PL-1",
        "service": "PROCESS",
        "direction_evidence": "arrow",
        "evidence_note": "traced",
        "review_status": "SOURCE_REVIEWED",
        "semantic_edge_candidate": {
            "type": relation,
            "from": source,
            "to": target,
            "confidence": 0.9,
        },
    }


def test_measured_shown_connection_is_admitted_while_other_route_stays_unresolved():
    ctx = make_context()
    admitted = gate.classify_edge(make_route("A", "B", "CONNECTED_TO", "unknown"), ctx)
    assert admitted["status"] == "ADMITTED"
    assert admitted["provenance"]["endpoints"][0]["native_measured"] is True

    ctx_partial = make_context(measured=("A",))
    blocked = gate.classify_edge(make_route("A", "B", "CONNECTED_TO", "unknown"), ctx_partial)
    assert blocked["status"] == "UNRESOLVED"
    assert any("spatial" in reason for reason in blocked["unresolved_reasons"])


def test_short_connector_provenance_ids_resolve_to_page_connector_ids():
    resolved = gate._resolve_connector_ids(
        ["C001", "C004"], 11,
        {"P11-C001-32-50-007-COLD-COKE": {}, "P11-C004-32-50-006-PDI-CONN-1": {}, "P11-C009-X": {}},
    )
    assert resolved == {"P11-C001-32-50-007-COLD-COKE", "P11-C004-32-50-006-PDI-CONN-1"}


def test_endpoint_without_route_first_record_is_missing_not_rejected():
    ctx = make_context(endpoints=("A",), measured=("A",))
    edge = gate.classify_edge(make_route("A", "GHOST", "CONNECTED_TO", "unknown"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert edge["rejected_reasons"] == []
    assert any("missing endpoint" in reason for reason in edge["unresolved_reasons"])


def test_unknown_direction_is_never_flows_to():
    ctx = make_context()
    edge = gate.classify_edge(make_route("A", "B", "FLOWS_TO", "unknown"), ctx)
    assert edge["type"] == "CONNECTED_TO"
    assert edge["declared_type"] == "FLOWS_TO"
    assert edge["status"] == "ADMITTED"
    assert edge["rejected_reasons"] == []


def test_stored_candidate_order_is_not_evidence_of_direction():
    ctx = make_context()
    route = make_route("A", "B", "CONTROLS", "unknown")
    route["semantic_edge_candidate"].update({"from": "B", "to": "A"})
    edge = gate.classify_edge(route, ctx)
    assert edge["rejected_reasons"] == []
    assert edge["status"] == "UNRESOLVED"
    assert any("direction unknown" in reason for reason in edge["unresolved_reasons"])


def test_legacy_shown_direction_without_orientation_is_connected_not_flows_to():
    ctx = make_context()
    edge = gate.classify_edge(make_route("A", "B", "FLOWS_TO", "shown"), ctx)
    assert edge["type"] == "CONNECTED_TO"
    assert edge["status"] == "ADMITTED"
    assert edge["rejected_reasons"] == []


def test_shown_orientation_admits_flows_to_only_when_it_matches_candidate():
    ctx = make_context()
    route = make_route("A", "B", "FLOWS_TO", "shown")
    route["orientation"] = {
        "state": "SHOWN",
        "source_endpoint": "A",
        "target_endpoint": "B",
        "drawing_evidence": "arrowhead at B on the drawn run",
    }
    assert gate.classify_edge(route, ctx)["type"] == "FLOWS_TO"
    assert gate.classify_edge(route, ctx)["status"] == "ADMITTED"

    reversed_candidate = make_route("B", "A", "FLOWS_TO", "shown")
    reversed_candidate["orientation"] = route["orientation"]
    edge = gate.classify_edge(reversed_candidate, ctx)
    assert edge["status"] == "REJECTED"
    assert any("contradicts" in reason for reason in edge["rejected_reasons"])


def test_controls_without_shown_orientation_is_unresolved():
    ctx = make_context()
    edge = gate.classify_edge(make_route("A", "B", "CONTROLS", "unknown"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert any("direction unknown" in reason for reason in edge["unresolved_reasons"])


def test_shared_manifold_branch_becomes_connected_not_serial_flow():
    ctx = make_context(endpoints=("A", "MANIFOLD"), measured=("A", "MANIFOLD"))
    edge = gate.classify_edge(make_route("MANIFOLD", "A", "FLOWS_TO"), ctx)
    assert edge["type"] == "CONNECTED_TO"
    assert edge["status"] == "ADMITTED"
    assert edge["rejected_reasons"] == []
    assert any("manifold" in note for note in edge["notes"])


def test_shares_manifold_with_is_derived_from_admitted_connections_only():
    ctx = make_context(endpoints=("A", "B", "MANIFOLD"), measured=("A", "B", "MANIFOLD"))
    admitted = [
        gate.classify_edge(make_route("MANIFOLD", "A", "CONNECTED_TO", "unknown"), ctx),
        gate.classify_edge(make_route("MANIFOLD", "B", "FLOWS_TO", "shown"), ctx),
    ]
    derived = gate.derive_shared_manifold(admitted, ctx)
    assert [(d["from"], d["to"], d["manifold"]) for d in derived] == [("A", "B", "MANIFOLD")]
    assert all(d["derived"] is True for d in derived)
    assert gate.derive_shared_manifold([], ctx) == []


def test_unpaired_connector_endpoint_remains_unresolved():
    ctx = make_context(
        endpoints=("A",), measured=("A",), connectors=("OPC_1",), measured_connectors=("OPC_1",)
    )
    edge = gate.classify_edge(make_route("A", "OPC_1", "CONTINUES_ON"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert any("not reciprocally paired" in reason for reason in edge["unresolved_reasons"])


def test_reciprocal_connector_on_exact_stem_pairs():
    source = make_context(connectors=("OPC_X",), measured_connectors=("OPC_X",))
    partner = make_context(connectors=("OPC_Y",), measured_connectors=("OPC_Y",))
    partner.canonical = "222-32-50-100"
    source.connectors["OPC_X"]["other_drawing"] = "222-32-50-100"
    partner.connectors["OPC_Y"]["other_drawing"] = "222-32-50-099"
    partner.connectors["OPC_Y"]["direction"] = "in"
    gate.pair_connectors({99: source, 100: partner})
    assert source.paired == {"OPC_X"}
    assert partner.paired == {"OPC_Y"}


def test_non_hop_crossing_leaves_route_unresolved():
    ctx = make_context()
    ctx.route_geometry["R-A-B"] = {
        "route_id": "R-A-B",
        "continuity": "CONFIRMED",
        "crossings": [{"kind": "junction", "location_px": [10, 20]}],
    }
    edge = gate.classify_edge(make_route("A", "B", "CONNECTED_TO", "unknown"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert any("junction" in reason for reason in edge["unresolved_reasons"])


def test_duplicate_tag_endpoint_is_unresolved_identifier_blocker():
    ctx = make_context()
    ctx.ambiguous_endpoints.add("B")
    edge = gate.classify_edge(make_route("A", "B", "MEASURES", "unknown"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert edge["rejected_reasons"] == []
    assert any("occurs more than once" in reason for reason in edge["unresolved_reasons"])


def test_off_sheet_partner_is_unresolved_not_missing_or_rejected():
    ctx = make_context(endpoints=("A",), measured=("A",))
    ctx.off_sheet_endpoints.add("LT-341")
    edge = gate.classify_edge(make_route("LT-341", "A", "MEASURES", "unknown"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert edge["rejected_reasons"] == []
    assert any("boundary" in reason for reason in edge["unresolved_reasons"])
    assert not any("missing endpoint" in reason for reason in edge["unresolved_reasons"])


def test_non_canonical_callout_does_not_pair_with_canonical_stem():
    source = make_context(connectors=("OPC_X",), measured_connectors=("OPC_X",))
    partner = make_context(connectors=("OPC_Y",), measured_connectors=("OPC_Y",))
    partner.canonical = "222-32-50-100"
    partner.connectors["OPC_Y"]["other_drawing"] = "32-50-099"
    partner.connectors["OPC_Y"]["direction"] = "in"
    source.connectors["OPC_X"]["other_drawing"] = "222-32-50-100"
    contexts = {99: source, 100: partner}
    gate.pair_connectors(contexts)
    assert source.paired == set()
    assert partner.paired == set()


RASTER = {"path": "work/U-32/rebuild/pages/page_99/page.png", "width_px": 1000, "height_px": 800,
          "coordinate_space": "native_px"}
IDENTITY = {"canonical_source": "work/U-32/incoming/pids-process/222-32-50-099.pdf"}


def _bbox_problem(bbox, **overrides):
    kwargs = {"page": 99, "canonical": "222-32-50-099", "raster": RASTER,
              "identity": IDENTITY, "sidecar_page": 99}
    kwargs.update(overrides)
    return gate.native_object_bbox_problem(bbox, **kwargs)


def test_valid_native_bbox_with_provenance_is_accepted():
    assert _bbox_problem([10, 20, 110, 90]) is None
    assert _bbox_problem([0, 0, 1000, 800]) is None


@pytest.mark.parametrize(
    "bbox, reason",
    [
        (None, "exactly four values"),
        ([10, 20, 110], "exactly four values"),
        ([10, 20, 110, 90, 1], "exactly four values"),
        ([10, 20, float("nan"), 90], "finite"),
        ([10, 20, float("inf"), 90], "finite"),
        ([10, 20, True, 90], "finite"),
        ([10, 20, "110", 90], "finite"),
        ([110, 20, 10, 90], "inverted or empty"),
        ([10, 90, 110, 20], "inverted or empty"),
        ([10, 20, 10, 90], "inverted or empty"),
        ([-1, 20, 110, 90], "outside the native raster"),
        ([10, 20, 1001, 90], "outside the native raster"),
        ([10, 20, 110, 801], "outside the native raster"),
    ],
)
def test_malformed_inverted_or_out_of_raster_bbox_is_rejected(bbox, reason):
    problem = _bbox_problem(bbox)
    assert problem is not None and reason in problem


def test_native_bbox_needs_declared_raster_and_matching_provenance():
    assert "dimensions not declared" in _bbox_problem([10, 20, 110, 90], raster={"path": "p", "width_px": None, "height_px": 800})
    assert "no declared native raster" in _bbox_problem([10, 20, 110, 90], raster=None)
    assert "provenance missing" in _bbox_problem([10, 20, 110, 90], identity=None)
    assert "provenance missing" in _bbox_problem(
        [10, 20, 110, 90], identity={"canonical_source": "222-32-50-100.pdf"}
    )
    assert "records page 98" in _bbox_problem([10, 20, 110, 90], sidecar_page=98)


def _review_with_endpoint(bbox, **provenance):
    return {
        "drawing_number": "222-32-50-099",
        "source_identity": {"canonical_source": IDENTITY["canonical_source"]},
        "discovered_endpoints": [{
            "id": "E1", "category": "equipment", "kind": "pump", "tag": "E1",
            "source_regions": ["R1"], "bbox": bbox, "bbox_space": "native_px",
            "review_status": "SOURCE_REVIEWED", "evidence_note": "drawn",
        }],
        "off_page_connectors": [],
        "bbox_provenance": {"measured_endpoint_ids": ["E1"], "remeasured_connector_ids": [],
                            "needs_coordinate_review_connector_ids": [], **provenance},
    }


def test_sidecar_inverted_bbox_is_not_promoted_and_reason_is_recorded():
    review = _review_with_endpoint([10, 20, 110, 90])
    review["bbox_provenance"]["measured_endpoint_ids"] = []
    sidecar = {"page": 99, "native_raster": RASTER, "source_identity": IDENTITY,
               "endpoints": [{"id": "E1", "measurement_status": "NATIVE_MEASURED",
                              "object_bbox": [110, 20, 10, 90], "tag_bbox": [1, 2, 3, 4]}]}
    ctx = gate.build_context(99, review, "222-32-50-099", sidecar)
    assert "E1" not in ctx.measured_endpoints
    assert "E1" in ctx.measurement_rejections
    assert ctx.endpoints["E1"]["bbox"] == [10, 20, 110, 90]


def test_review_measured_flag_without_native_raster_does_not_admit_endpoint():
    ctx = gate.build_context(99, _review_with_endpoint([10, 20, 110, 90]), "222-32-50-099", None)
    assert "E1" not in ctx.measured_endpoints
    assert "no declared native raster" in ctx.measurement_rejections["E1"]


def test_valid_sidecar_measurement_is_admitted_as_native_object():
    review = _review_with_endpoint([0.1, 0.1, 0.2, 0.2])
    review["bbox_provenance"]["measured_endpoint_ids"] = []
    sidecar = {"page": 99, "native_raster": RASTER, "source_identity": IDENTITY,
               "endpoints": [{"id": "E1", "measurement_status": "NATIVE_MEASURED",
                              "object_bbox": [10, 20, 110, 90], "tag_bbox": None}]}
    ctx = gate.build_context(99, review, "222-32-50-099", sidecar)
    assert "E1" in ctx.measured_endpoints
    assert ctx.endpoints["E1"]["bbox"] == [10, 20, 110, 90]


NATIVE_CONNECTOR = {"id": "OPC_1", "measurement_status": "NATIVE_MEASURED",
                    "object_bbox": [10, 20, 110, 90]}


def _connector_ctx(connector_sidecar, *, remeasured=()):
    review = {
        "drawing_number": "222-32-50-099",
        "discovered_endpoints": [
            {"id": "A", "category": "equipment", "kind": "pump", "tag": "A",
             "source_regions": ["R1"], "bbox": [0.1, 0.1, 0.2, 0.2],
             "review_status": "SOURCE_REVIEWED", "evidence_note": "drawn"}
        ],
        "off_page_connectors": [
            {"id": "OPC_1", "direction": "out", "other_drawing": "222-32-50-100",
             "line_identifier": "4-PL-1", "source_regions": ["R1"],
             "bbox": [0.5, 0.5, 0.6, 0.6], "review_status": "SOURCE_REVIEWED",
             "evidence_note": "flag"}
        ],
        "bbox_provenance": {"measured_endpoint_ids": ["A"],
                            "remeasured_connector_ids": list(remeasured),
                            "needs_coordinate_review_connector_ids": []},
    }
    sidecar = {"page": 99, "native_raster": RASTER, "source_identity": IDENTITY,
               "endpoints": [{"id": "A", "measurement_status": "NATIVE_MEASURED",
                              "object_bbox": [10, 20, 110, 90], "tag_bbox": None}],
               "connector_measurements": connector_sidecar}
    return gate.build_context(99, review, "222-32-50-099", sidecar)


def test_native_connector_object_bbox_is_measured_and_label_extent_is_kept():
    ctx = _connector_ctx([dict(NATIVE_CONNECTOR)])
    assert "OPC_1" in ctx.measured_connectors
    assert ctx.connectors["OPC_1"]["bbox"] == [10, 20, 110, 90]
    assert ctx.connectors["OPC_1"]["label_bbox"] == [0.5, 0.5, 0.6, 0.6]


@pytest.mark.parametrize(
    "bbox",
    [[10, 20, 110], [10, 20, 110, "90"], [10, 20, 110, True], [110, 20, 10, 90],
     [10, 20, 10, 90], [-1, 20, 110, 90], [10, 20, 110, 10**6],
     [10, 20, float("nan"), 90]],
)
def test_malformed_inverted_or_out_of_raster_connector_bbox_is_not_measured(bbox):
    ctx = _connector_ctx([{**NATIVE_CONNECTOR, "object_bbox": bbox}])
    assert "OPC_1" not in ctx.measured_connectors
    assert "OPC_1" in ctx.connector_measurement_rejections
    assert ctx.connectors["OPC_1"]["bbox"] == [0.5, 0.5, 0.6, 0.6]


def test_remeasured_flag_on_label_extent_does_not_satisfy_connector_provenance():
    ctx = _connector_ctx([], remeasured=["OPC_1"])
    assert "OPC_1" not in ctx.measured_connectors
    assert "label extent" in ctx.connector_measurement_rejections["OPC_1"]


def test_approximate_connector_bbox_without_native_object_is_not_measured():
    ctx = _connector_ctx([])
    assert "OPC_1" not in ctx.measured_connectors
    assert ctx.connector_measurement_rejections["OPC_1"] == "no native-measured connector object bbox"


def test_local_connected_to_through_unpaired_native_connector_is_admitted():
    ctx = _connector_ctx([dict(NATIVE_CONNECTOR)])
    edge = gate.classify_edge(make_route("A", "OPC_1", "CONNECTED_TO", "unknown"), ctx)
    assert edge["status"] == "ADMITTED"
    assert any("local attachment only" in note for note in edge["notes"])


def test_serial_flow_through_unpaired_native_connector_stays_unresolved():
    ctx = _connector_ctx([dict(NATIVE_CONNECTOR)])
    route = make_route("A", "OPC_1", "FLOWS_TO", "shown")
    route["orientation"] = {"state": "SHOWN", "source_endpoint": "A", "target_endpoint": "OPC_1"}
    edge = gate.classify_edge(route, ctx)
    assert edge["status"] == "UNRESOLVED"
    assert any("reciprocally paired" in reason for reason in edge["unresolved_reasons"])


def test_native_connector_without_measurement_blocks_local_connection():
    ctx = _connector_ctx([])
    edge = gate.classify_edge(make_route("A", "OPC_1", "CONNECTED_TO", "unknown"), ctx)
    assert edge["status"] == "UNRESOLVED"
    assert any("not native-measured" in reason for reason in edge["unresolved_reasons"])
