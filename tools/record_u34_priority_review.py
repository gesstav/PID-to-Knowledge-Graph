#!/usr/bin/env python3
"""Persist verified, non-final observations for the first U-34 priority sheets."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REBUILD = ROOT / "work" / "U-34" / "rebuild"
MANIFEST_PATH = REBUILD / "input_pid_manifest.json"
sys.path.insert(0, str(ROOT / "skills" / "pid-to-kg" / "scripts"))
from pidkg.models import PageExtraction  # noqa: E402


REVIEWED = {
    3: {
        "tiles": [
            "overview.png",
            "tiles/r6c9.png",
            "source_pdf_crop:lower_right_connector_panel",
            "source_pdf_crop:lower_left_hydrocracking_continuation",
            "source_pdf_crop:upper_left_feed_continuation",
            "source_pdf_crop:feed_connector_to_34-V-021",
            "tiles/r4c5.png",
            "tiles/r5c5.png",
            "tiles/r5c7.png",
            "source_pdf_crop:sulfiding_connector_condition (scale=3, crop=(1600,430,380,1100))",
            "source_render_crop:feed_junctions (page.png, normalized x=0.17..0.54, y=0.405..0.895)",
        ],
        "equipment": [
            {
                "id": "34-V-021",
                "tag": "34-V-021",
                "name": "HC feed surge drum",
                "kind": "vertical_vessel",
                "confidence": 0.9,
                "notes": "Tag and vessel symbol verified on the page overview; the feed and bottom outlet paths are traced.",
            }
        ],
        "components": [
            {
                "id": "XV-165",
                "tag": "XV-165",
                "kind": "on_off_valve",
                "confidence": 0.99,
                "notes": "Motor-operated valve shown on the surge drum bottom outlet; see tile r4c5.",
            }
        ],
        "instruments": [
            {
                "id": "IS-151",
                "tag": "IS-151",
                "location": "unknown",
                "confidence": 0.99,
                "notes": "IS-151 is shown connected to the XV-165 actuator in tile r4c5.",
            }
        ],
        "connectors": [
            {
                "id": "OPC_34-50-029_CH3402904",
                "tag": "34-50-029",
                "name": "Sulfiding agent from 34-P-015",
                "direction": "in",
                "other_drawing": "01990-34-50-029",
                "other_item": "34-P-015",
                "line_number": '2"-CH-3402904-AA22',
                "confidence": 0.99,
                "notes": "Connector, line number and 40°C-NI condition verified in the source PDF; the sheet 029 partner has the same condition.",
            },
            {
                "id": "OPC_34-50-004_PL3400402",
                "tag": "34-50-004",
                "name": "Spillback from 34-P-012A/B",
                "direction": "in",
                "other_drawing": "01990-34-50-004",
                "other_item": "34-P-012A/B",
                "line_number": '8"-PL-3400402-AA22',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source PDF crop.",
            },
            {
                "id": "OPC_34-50-004_PL3400304",
                "tag": "34-50-004",
                "name": "Feed to 34-P-012A/B",
                "direction": "out",
                "other_drawing": "01990-34-50-004",
                "other_item": "34-P-012A/B",
                "line_number": '16"-PL-3400304-GA21',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source PDF crop.",
            },
            {
                "id": "OPC_34-50-104_PL3410404",
                "tag": "34-50-104",
                "name": "Recycle oil from 34-E-044 at fractionation section",
                "direction": "in",
                "other_drawing": "34-50-104",
                "other_item": "34-E-044",
                "line_number": '8"-PL-3410404-BA22',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source PDF crop.",
            },
            {
                "id": "OPC_34-50-002_PL3400203",
                "tag": "34-50-002",
                "name": "Feed from 34-F-005A/B",
                "direction": "in",
                "other_item": "34-F-005A/B",
                "line_number": '10"-PL-3400203-AA22',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source PDF crop.",
            },
            {
                "id": "OPC_34-50-001_PL3400110",
                "tag": "34-50-001",
                "name": "Hydrocracking from 34-V-020",
                "direction": "in",
                "other_item": "34-V-020",
                "line_number": '2"-PL-3400110-AA22',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source overview crop.",
            },
        ],
        "lines": [
            {
                "id": "L_PL3400203",
                "line_number": '10"-PL-3400203-AA22',
                "size": '10"',
                "service": "PL",
                "from": "OPC_34-50-002_PL3400203",
                "to": "34-V-021",
                "path": [],
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": (
                    "The source overview and targeted feed-to-vessel crop show the "
                    "34-50-002 callout and line entering 34-V-021."
                ),
            },
            {
                "id": "L_PL3400303",
                "line_number": '16"-PL-3400303-AA22',
                "size": '16"',
                "service": "PL",
                "from": "34-V-021",
                "to": "XV-165",
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": "Bottom outlet runs to XV-165; other lines join upstream of the valve.",
            },
            {
                "id": "L_PL3400304",
                "line_number": '16"-PL-3400304-GA21',
                "size": '16"',
                "service": "PL",
                "from": "XV-165",
                "to": "OPC_34-50-004_PL3400304",
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": "Downstream of XV-165 the outlet runs down and right to the sheet 004 feed connector; a smaller branch also leaves this run.",
            },
            {"id": "L_PL3410404_TO_FEED", "line_number": '8"-PL-3410404-BA22', "size": '8"',
             "service": "PL", "from": "OPC_34-50-104_PL3410404", "to": {"line": "L_PL3400203"},
             "flow_direction": "shown", "notes": "The recycle-oil line runs left, rises through untagged valves, and joins the 34-V-021 feed line."},
            {"id": "L_PL3400402_TO_FEED", "line_number": '8"-PL-3400402-AA22', "size": '8"',
             "service": "PL", "from": "OPC_34-50-004_PL3400402", "to": {"line": "L_PL3400203"},
             "flow_direction": "shown", "notes": "The spillback line runs left, rises, and joins the 34-V-021 feed line; it crosses other lines without joining."},
            {"id": "L_PL3400110_TO_FEED", "line_number": '2"-PL-3400110-AA22', "size": '2"',
             "service": "PL", "from": "OPC_34-50-001_PL3400110", "to": {"line": "L_PL3400203"},
             "flow_direction": "shown", "notes": "The hydrocracking continuation runs right, rises, and joins the 34-V-021 feed line; it crosses other lines without joining."},
            {"id": "L_CH3402904_TO_OUTLET", "line_number": '2"-CH-3402904-AA22', "size": '2"',
             "service": "CH", "from": "OPC_34-50-029_CH3402904", "to": {"line": "L_PL3400303"},
             "flow_direction": "shown", "notes": "The sulfiding line runs left and rises through untagged valves to join the vessel bottom outlet upstream of XV-165."},
        ],
        "signals": [
            {
                "from": "IS-151",
                "to": "XV-165",
                "type": "unknown",
                "purpose": "unknown",
                "confidence": 0.99,
                "notes": "A dashed signal line with arrow runs from IS-151 to the valve motor actuator in tile r4c5.",
            }
        ],
        "unreadable": [
            "The feed to 34-V-021, its bottom outlet through XV-165, and the 001, 004, 029 and 104 connector junctions are traced. Other branches, instrument measurement points, and signal routes remain untraced.",
            "The 34-50-001 signal continuation to LY-152 is visible; its route and counterpart endpoint are not traced.",
        ],
    },
    4: {
        "sheet_overrides": {
            "title": "Unit 34-Hydrocracker Unit, Unicracking Reactor Section, HC Charge Pumps, Piping & Instrument Diagram",
        },
        "tiles": [
            "overview.png",
            "tiles/r6c9.png",
            "source_pdf_crop:left_spillback_feed_connector_panel",
            "source_pdf_crop:pump_suction_header_and_discharge",
            "tiles/r5c3.png",
            "tiles/r5c5.png",
            "source_render_crop:discharge (page.png, normalized x=0.25..0.82, y=0.16..0.91)",
            "source_render_crop:title (page.png, normalized x=0.81..0.995, y=0.80..0.995)",
        ],
        "equipment": [
            {
                "id": "34-P-012A",
                "tag": "34-P-012A",
                "kind": "pump",
                "confidence": 0.9,
                "notes": "Tag and pump symbol verified on the page overview; the feed suction path is traced.",
            },
            {
                "id": "34-P-012B",
                "tag": "34-P-012B",
                "kind": "pump",
                "confidence": 0.9,
                "notes": "Tag and pump symbol verified on the page overview; the feed suction path is traced.",
            },
        ],
        "components": [
            {"id": "MOV-151", "tag": "MOV-151", "kind": "valve", "notes": "Motor-operated valve on pump A discharge."},
            {"id": "MOV-152", "tag": "MOV-152", "kind": "valve", "notes": "Motor-operated valve on pump B discharge."},
            {"id": "XV-156", "tag": "XV-156", "kind": "valve", "fail_position": "FC", "notes": "Shutdown valve on the common charge-pump discharge to sheet 009."},
        ],
        "connectors": [
            {
                "id": "OPC_34-50-003_PL3400402",
                "tag": "34-50-003",
                "name": "Spillback to 34-V-021",
                "direction": "out",
                "other_drawing": "01990-34-50-003",
                "other_item": "34-V-021",
                "line_number": '8"-PL-3400402-AA22',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source PDF crop.",
            },
            {
                "id": "OPC_34-50-003_PL3400304",
                "tag": "34-50-003",
                "name": "Feed from 34-V-021",
                "direction": "in",
                "other_drawing": "01990-34-50-003",
                "other_item": "34-V-021",
                "line_number": '16"-PL-3400304-GA21',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in source PDF crop.",
            },
            {"id": "OPC_34-50-009_PL3400401", "tag": "34-50-009", "name": "Feed to 34-E-016", "direction": "out", "other_drawing": "34-50-009", "other_item": "34-E-016", "line_number": '10"-PL-3400401-GA21', "notes": "Connector, destination, line number and 173°C-ST condition verified in source-render crop."},
        ],
        "lines": [
            {
                "id": "L_PL3400304_TO_A",
                "line_number": '16"-PL-3400304-GA21',
                "size": '16"',
                "service": "PL",
                "from": "OPC_34-50-003_PL3400304",
                "to": "34-P-012A",
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": 'The incoming suction header branches toward pump B before continuing through pump A\'s suction valve and 16" x 10" reducer.',
            },
            {
                "id": "L_PL3400304_TO_B",
                "line_number": '16"-PL-3400304-GA21',
                "size": '16"',
                "service": "PL",
                "from": {"line": "L_PL3400304_TO_A"},
                "to": "34-P-012B",
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": 'The feed header branches before pump A\'s suction valve, runs right and down to pump B, and passes its suction valve and 16" x 10" reducer.',
            },
            {"id": "L_P012A_TO_MOV151", "line_number": '10"-PL-3400401-GA21', "size": '10"', "service": "PL", "from": "34-P-012A", "to": "MOV-151", "flow_direction": "shown", "notes": "Pump A discharge rises and runs right through a check valve to MOV-151."},
            {"id": "L_P012B_TO_MOV152", "line_number": '10"-PL-3400401-GA21', "size": '10"', "service": "PL", "from": "34-P-012B", "to": "MOV-152", "flow_direction": "shown", "notes": "Pump B discharge rises and runs left through a check valve to MOV-152."},
            {"id": "L_MOV151_TO_XV156", "line_number": '10"-PL-3400401-GA21', "size": '10"', "service": "PL", "from": "MOV-151", "to": "XV-156", "flow_direction": "shown", "notes": "MOV-151 outlet joins the common header, which rises, runs right and descends to XV-156."},
            {"id": "L_MOV152_TO_XV156", "line_number": '10"-PL-3400401-GA21', "size": '10"', "service": "PL", "from": "MOV-152", "to": "XV-156", "flow_direction": "shown", "notes": "MOV-152 outlet joins the common header, which rises, runs right and descends to XV-156."},
            {"id": "L_XV156_TO_009", "line_number": '10"-PL-3400401-GA21', "size": '10"', "service": "PL", "from": "XV-156", "to": "OPC_34-50-009_PL3400401", "flow_direction": "shown", "notes": "The XV-156 outlet continues down and right to sheet 009."},
            {"id": "L_P012A_TO_SPILLBACK", "line_number": '8"-PL-3400402-AA22', "size": '8"', "service": "PL", "from": "34-P-012A", "to": "OPC_34-50-003_PL3400402", "flow_direction": "shown", "notes": "The pump A discharge branches before its check valve down to the common spillback header and sheet 003."},
            {"id": "L_P012B_TO_SPILLBACK", "line_number": '8"-PL-3400402-AA22', "size": '8"', "service": "PL", "from": "34-P-012B", "to": "OPC_34-50-003_PL3400402", "flow_direction": "shown", "notes": "The pump B discharge branches before its check valve down to the common spillback header and sheet 003."},
        ],
        "unreadable": [
            "The sheet 003 feed through pumps 34-P-012A/B, MOV-151/152 and XV-156 to sheet 009 and pump discharge spillback branches to sheet 003 are traced. The controlled common-header spillback, other branches, instrument measurement points, and signal routes remain untraced.",
        ],
    },
    8: {
        "tiles": [
            "overview.png",
            "tiles/r4c11.png",
            "tiles/r11c16.png",
            "source_pdf_crop:right_connector_panel_fullheight",
            "source_pdf_crop:left_connector_panel_fullheight",
            "source_pdf_crop:recycle_gas_E018_train (scale=2, crop=(1600,500,500,420))",
            "source_render_crop:connector_panels (page.png, normalized x=0.015..0.18 y=0.62..0.76 and x=0.70..0.84 y=0.07..0.88)",
            "source_render_crop:recycle_continuation (page.png, normalized x=0.02..0.83, y=0.36..0.77)",
        ],
        "equipment": [
            {
                "id": tag,
                "tag": tag,
                "name": "effluent exchanger",
                "kind": "heat_exchanger",
                "confidence": 0.9,
                "notes": "Equipment tag and exchanger symbol verified on the overview.",
                "attributes": {"verified_single_circuit_lines": lines} if lines else {},
            }
            for tag, lines in (
                ("34-E-011", ["L_PG3400817_TO_E011", "L_PG3400804_TO_005"]),
                ("34-E-013", ["L_PG3400816_TO_E013", "L_PG3400817_TO_E011"]),
                ("34-E-015", ["L_PG3400801_TO_E015", "L_PG3400816_TO_E013"]),
                ("34-E-018A", ["L_E018B_TO_E018A", "L_PG3400801_TO_E015"]),
                ("34-E-018B", ["L_E018C_TO_E018B", "L_E018B_TO_E018A"]),
                ("34-E-018C", ["L_PG3402001_TO_E018C", "L_E018C_TO_E018B"]),
            )
        ],
        "lines": [
            {
                "id": "L_PG3402001_TO_E018C",
                "line_number": '10"-PG-3402001-FA21',
                "size": '10"', "service": "PG", "from": "OPC_34-50-020",
                "to": "34-E-018C", "flow_direction": "shown", "confidence": 0.99,
                "notes": "Recycle gas runs left from the connector, then up into the right-hand process connection of E-018C; a 4-inch branch leaves this run.",
            },
            {
                "id": "L_PG3400806_TO_009",
                "line_number": '4"-PG-3400806-FA21',
                "size": '4"', "service": "PG", "from": {"line": "L_PG3402001_TO_E018C"},
                "to": "OPC_34-50-009_PG3400806", "flow_direction": "shown", "confidence": 0.99,
                "notes": "A branch from the incoming recycle-gas run goes down and right to the E-016 connector.",
            },
            {
                "id": "L_E018C_TO_E018B", "service": "PG",
                "from": "34-E-018C", "to": "34-E-018B",
                "flow_direction": "inferred", "confidence": 0.99,
                "notes": "The horizontal recycle-gas circuit connects E-018C to E-018B; direction follows the shown inlet and outlet arrows.",
            },
            {
                "id": "L_E018B_TO_E018A", "service": "PG",
                "from": "34-E-018B", "to": "34-E-018A",
                "flow_direction": "inferred", "confidence": 0.99,
                "notes": "The horizontal recycle-gas circuit connects E-018B to E-018A; direction follows the shown inlet and outlet arrows.",
            },
            {
                "id": "L_PG3400801_TO_E015",
                "line_number": '10"-PG-3400801-FD21',
                "size": '10"', "service": "PG", "from": "34-E-018A",
                "to": "34-E-015", "flow_direction": "shown", "confidence": 0.99,
                "notes": "The E-018A left outlet runs down and enters the right-hand process connection of E-015.",
            },
            {"id": "L_PG3400816_TO_E013", "line_number": '14"-PG-3400816-GE21', "size": '14"', "service": "PG", "from": "34-E-015", "to": "34-E-013", "flow_direction": "inferred", "notes": "The horizontal gas circuit connects E-015 to E-013; direction follows the shown inlet and outlet arrows."},
            {"id": "L_PG3400817_TO_E011", "line_number": '14"-PG-3400817-GE21', "size": '14"', "service": "PG", "from": "34-E-013", "to": "34-E-011", "flow_direction": "inferred", "notes": "The horizontal gas circuit connects E-013 to E-011; direction follows the shown inlet and outlet arrows. A controlled bypass crosses the exchanger."},
            {"id": "L_PG3400804_TO_005", "line_number": '12"-PG-3400804-GE21', "size": '12"', "service": "PG", "from": "34-E-011", "to": "OPC_34-50-005_PG3400804", "flow_direction": "shown", "notes": "The exchanger gas outlet runs left and down to sheet 005; a controlled bypass rejoins the route."},
        ],
        "connectors": [
            {
                "id": "OPC_34-50-020",
                "tag": "34-50-020",
                "name": "Recycle gas from 34-K-005",
                "direction": "in",
                "other_drawing": "222-34-50-020",
                "other_item": "34-K-005",
                "line_number": '10"-PG-3402001-FA21',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified on the overview.",
            },
            {
                "id": "OPC_34-50-009_PZ3400807",
                "tag": "34-50-009",
                "name": "Effluent to 34-E-012A/B",
                "direction": "out",
                "other_item": "34-E-012A/B",
                "line_number": '24"-PZ-3400807-GL21',
                "confidence": 0.99,
                "notes": "Connector, destination, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-010_PZ3401001",
                "tag": "34-50-010",
                "name": "Hot separator overhead from 34-E-017 A/B",
                "direction": "in",
                "other_item": "34-E-017 A/B",
                "line_number": '18"-PZ-3401001-FD21',
                "confidence": 0.99,
                "notes": "Connector, source, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-009_PZ3400808",
                "tag": "34-50-009",
                "name": "Effluent to 34-E-014A/B",
                "direction": "out",
                "other_item": "34-E-014A/B",
                "line_number": '24"-PZ-3400808-GL21',
                "confidence": 0.99,
                "notes": "Connector, destination, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-011_PZ3400809",
                "tag": "34-50-011",
                "name": "Effluent to 34-V-023",
                "direction": "out",
                "other_item": "34-V-023",
                "line_number": '24"-PZ-3400809-FE71',
                "confidence": 0.99,
                "notes": "Connector, destination, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-009_PZ3400906",
                "tag": "34-50-009",
                "name": "Effluent from 34-E-014 A/B",
                "direction": "in",
                "other_item": "34-E-014 A/B",
                "line_number": '24"-PZ-3400906-FE91',
                "confidence": 0.99,
                "notes": "Connector, source, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-009_PZ3400905",
                "tag": "34-50-009",
                "name": "Effluent from 34-E-012 A/B",
                "direction": "in",
                "other_item": "34-E-012 A/B",
                "line_number": '24"-PZ-3400905-GL21',
                "confidence": 0.99,
                "notes": "Connector, source, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-009_PG3400806",
                "tag": "34-50-009",
                "name": "Recycle gas to 34-E-016",
                "direction": "out",
                "other_item": "34-E-016",
                "line_number": '4"-PG-3400806-FA21',
                "confidence": 0.99,
                "notes": "Connector, destination, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-010_PZ3400810",
                "tag": "34-50-010",
                "name": "Hot separator overhead to 34-E-019",
                "direction": "out",
                "other_item": "34-E-019",
                "line_number": '18"-PZ-3400810-FD21',
                "confidence": 0.99,
                "notes": "Connector, destination, and line number verified in source PDF right-panel crop.",
            },
            {
                "id": "OPC_34-50-007_PZ3400707",
                "tag": "34-50-007",
                "name": "Effluent from 34-R-006",
                "direction": "in",
                "other_item": "34-R-006",
                "line_number": '24"-PZ-3400707-GL21',
                "confidence": 0.99,
                "notes": "Connector, source, and line number verified in source PDF left-panel crop.",
            },
            {
                "id": "OPC_34-50-005_PG3400804",
                "tag": "34-50-005",
                "name": "Recycle gas to 34-H-005",
                "direction": "out",
                "other_item": "34-H-005",
                "line_number": '12"-PG-3400804-GE21',
                "confidence": 0.99,
                "notes": "Connector, destination, and line number verified in source PDF left-panel crop.",
            }
        ],
        "unreadable": [
            "The incoming recycle-gas path through E-018C/B/A and E-015/013/011 to sheet 005 and the branch to the E-016 connector are traced. The controlled bypass, other paths, instrument measurement points, signal routes, and connector partners remain untraced.",
            "The exchanger gas and hot-separator circuits use separate connections; graph modeling must preserve circuit separation rather than merge flows through a single undifferentiated exchanger node.",
        ],
    },
    19: {
        "tiles": [
            "overview.png",
            "tiles/r1c4.png",
            "tiles/r3c4.png",
            "source_pdf_crop:top_34-50-020_line",
            "tiles/r1c3.png",
            "tiles/r2c3.png",
            "source_render_crop:recycle_inlet (page.png, normalized x=0.02..0.61, y=0.15..0.49)",
        ],
        "equipment": [
            {
                "id": "34-V-033",
                "tag": "34-V-033",
                "name": "HC recycle gas compressor knockout drum",
                "kind": "vertical_vessel",
                "confidence": 0.9,
                "notes": "Tag and vessel symbol verified; the top outlet to the sheet 020 connector is traced.",
            }
        ],
        "lines": [
            {"id": "L_PG3401801_TO_V033", "line_number": '16"-PG-3401801-FA51', "size": '16"', "service": "PG", "from": "OPC_34-50-018_PG3401801", "to": "34-V-033", "flow_direction": "shown", "notes": "The incoming recycle gas runs right, down and right into 34-V-033."},
            {
                "id": "L_PG3401901_TO_020",
                "line_number": '16"-PG-3401901-FA21',
                "size": '16"', "service": "PG", "from": "34-V-033",
                "to": "OPC_34-50-020_PG3401901", "flow_direction": "shown",
                "confidence": 0.99,
                "notes": "The top outlet rises and turns right to the recycle compressor connector; smaller branches leave the run.",
            },
            {
                "id": "L_PG3402004_TO_020", "service": "PG",
                "from": {"line": "L_PG3401901_TO_020"},
                "to": "OPC_34-50-020_PG3402004", "flow_direction": "shown",
                "confidence": 0.99,
                "notes": 'A 4"-PG-3401901-FA21 branch rises from the top outlet and becomes 4"-PG-3402004-AA22 before the undescribed sheet 020 connector.',
            },
        ],
        "connectors": [
            {"id": "OPC_34-50-018_PG3401801", "tag": "34-50-018", "name": "Recycle gas from 34-C-028", "direction": "in", "other_drawing": "34-50-018", "other_item": "34-C-028", "line_number": '16"-PG-3401801-FA51', "notes": "Connector, source and line number verified in source-render crop."},
            {
                "id": "OPC_34-50-020_PG3401901",
                "tag": "34-50-020",
                "name": "Recycle gas to 34-K-005",
                "direction": "out",
                "other_drawing": "222-34-50-020",
                "other_item": "34-K-005",
                "line_number": '16"-PG-3401901-FA21',
                "confidence": 0.99,
                "notes": "Connector, service, and line number verified in tile r1c4.",
            },
            {
                "id": "OPC_34-50-020_PG3402004",
                "tag": "34-50-020",
                "name": "Undescribed PG continuation",
                "direction": "out",
                "line_number": '4"-PG-3402004-AA22',
                "confidence": 0.99,
                "notes": "Connector, line number, and rightward flow arrow are visible; no destination description or equipment endpoint is printed.",
            }
        ],
        "unreadable": [
            "The sheet 018 gas inlet, vessel top outlet and its 4-inch branch are traced. Other equipment connections, ordered line paths, instrument measurement points, and signal routes remain untraced.",
            'A second 34-50-020 callout is verified on 4"-PG-3402004-AA22 and flows out of this sheet, but the destination description and partner endpoint are not printed.',
        ],
    },
    20: {
        "tiles": [
            "overview.png",
            "tiles/r1c1.png",
            "tiles/r3c1.png",
            "source_pdf_crop:center_XV163_and_recycle_runs",
            "tiles/r2c1.png",
            "tiles/r2c2.png",
            "tiles/r2c3.png",
            "tiles/r3c2.png",
            "tiles/r3c3.png",
            "source_render_crop:quench_connector (page.png, normalized x=0.015..0.34 y=0.84..0.93)",
            "source_render_crop:unlabelled_connector (page.png, normalized x=0.02..0.53, y=0.07..0.19)",
            "source_render_crop:ejector (page.png, normalized x=0.44..0.63, y=0.09..0.26)",
            "source_render_crop:spillback (page.png, normalized x=0.015..0.65, y=0.07..0.60)",
            "source_render_crop:quench (page.png, normalized x=0.03..0.64, y=0.44..0.92)",
            "source_render_crop:quench_detail (page.png, normalized x=0.48..0.74, y=0.43..0.92)",
        ],
        "equipment": [
            {
                "id": "34-K-005",
                "tag": "34-K-005",
                "name": "HC recycle gas compressor",
                "kind": "compressor",
                "confidence": 0.95,
                "notes": "Tag and service are legible in tile r1c1.",
            },
            {
                "id": "34-KT-005",
                "tag": "34-KT-005",
                "name": "HC recycle gas compressor steam turbine",
                "kind": "steam_turbine_driver",
                "confidence": 0.95,
                "notes": "Tag and service are legible in tile r1c1.",
            },
            {"id": "34-J-010", "tag": "34-J-010", "name": "HC ejector", "kind": "ejector", "notes": "Ejector tag, symbol and service verified on overview and source crop."},
        ],
        "components": [
            {"id": "FV-1600", "tag": "FV-1600", "kind": "control_valve", "notes": "Antisurge flow-control valve verified on the recycle gas spillback branch."},
            {
                "id": "XV-163",
                "tag": "XV-163",
                "kind": "on_off_valve",
                "confidence": 0.9,
                "bbox": [0.385, 0.47, 0.417, 0.5],
                "notes": 'XV-163 is inline on the 12"-PG-3402001-FA21 compressor discharge; the run reduces to 10" downstream and continues to 34-50-008.',
            },
            {
                "id": "XV-164", "tag": "XV-164", "kind": "on_off_valve",
                "confidence": 0.99,
                "notes": "Motor-operated valve on the compressor suction, controlled by IS-157.",
            }
        ],
        "instruments": [
            {
                "id": "IS-157",
                "tag": "IS-157",
                "location": "unknown",
                "confidence": 0.99,
                "notes": "IS-157 is shown connected to the XV-163 actuator in tile r2c2.",
            }
        ],
        "lines": [
            {
                "id": "L_PG3401901_TO_XV164", "line_number": '16"-PG-3401901-FA21',
                "size": '16"', "service": "PG", "from": "OPC_34-50-019",
                "to": "XV-164", "flow_direction": "shown", "confidence": 0.99,
                "notes": "The incoming suction line runs right and down through the flow element to XV-164.",
            },
            {
                "id": "L_XV164_TO_K005", "line_number": '16"-PG-3401901-FA21',
                "size": '16"', "service": "PG", "from": "XV-164",
                "to": "34-K-005", "flow_direction": "shown", "confidence": 0.99,
                "notes": 'Downstream of XV-164 the suction line continues down through a 16" x 14" reducer into 34-K-005.',
            },
            {
                "id": "L_PG3402001_DISCHARGE",
                "line_number": '12"-PG-3402001-FA21',
                "size": '12"',
                "service": "PG",
                "from": "34-K-005",
                "to": "XV-163",
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": "The compressor discharge rises and runs right to XV-163; instruments and smaller connections tap the run.",
            },
            {
                "id": "L_PG3402001_TO_008",
                "service": "PG",
                "from": "XV-163",
                "to": "OPC_34-50-008",
                "flow_direction": "shown",
                "confidence": 0.99,
                "notes": 'The 12"-PG-3402001-FA21 run continues right from XV-163, reduces to 10"-PG-3402001-FA21, turns down, and runs left to the sheet 008 connector.',
            },
            {"id": "L_019_TO_J010", "from": "OPC_34-50-019_UNDESCRIBED", "to": "34-J-010", "flow_direction": "shown", "notes": "The undescribed incoming connector runs right through an untagged valve and then down into the ejector. No line number or upstream endpoint is printed on this sheet."},
            {"id": "L_DISCHARGE_TO_FV1600", "line_number": '12"-PG-3402003-FA21', "size": '12"', "service": "PG", "from": {"line": "L_PG3402001_TO_008"}, "to": "FV-1600", "flow_direction": "shown", "notes": "The downstream compressor discharge branches up to the antisurge valve."},
            {"id": "L_FV1600_TO_012", "line_number": '12"-PG-3402003-FA21', "size": '12"', "service": "PG", "from": "FV-1600", "to": "OPC_34-50-012_PG3402003", "flow_direction": "shown", "notes": "The spillback line continues up and left to sheet 012."},
            {"id": "L_DISCHARGE_TO_007", "line_number": '12"-PG-3402002-FA21', "size": '12"', "service": "PG", "from": {"line": "L_PG3402001_TO_008"}, "to": "OPC_34-50-007_PG3402002", "flow_direction": "shown", "notes": "The discharge branches before the 10-inch reducer, runs down and left to the sheet 007 quench connector."},
        ],
        "signals": [
            {
                "from": "IS-157",
                "to": "XV-163",
                "type": "unknown",
                "purpose": "unknown",
                "confidence": 0.99,
                "notes": "A dashed signal line with arrow runs from IS-157 to the XV-163 motor actuator in tile r2c2.",
            },
            {
                "from": "IS-157", "to": "XV-164", "type": "unknown",
                "purpose": "unknown", "confidence": 0.99,
                "notes": "A signal arrow leads from IS-157 to the XV-164 motor actuator in tile r1c1.",
            }
        ],
        "unreadable": [
            "The 34-K-005 suction and discharge to sheets 008, 012 and 007, and the undescribed sheet 019 connector to 34-J-010, are traced. The ejector connector's partner is unconfirmed; other equipment connections, branches, instrument measurement points, and signal routes remain untraced."
        ],
        "connectors": [
            {"id": "OPC_34-50-012_PG3402003", "tag": "34-50-012", "name": "Recycle gas spillback to 34-EA-007", "direction": "out", "other_drawing": "34-50-012", "other_item": "34-EA-007", "line_number": '12"-PG-3402003-FA21', "notes": "Connector, destination and line number verified in source-render crop."},
            {"id": "OPC_34-50-019_UNDESCRIBED", "tag": "34-50-019", "name": "Undescribed continuation to 34-J-010", "direction": "in", "other_drawing": "34-50-019", "notes": "The incoming sheet 019 connector and its route to the ejector are visible, but no line number or source description is printed."},
            {
                "id": "OPC_34-50-007_PG3402002",
                "tag": "34-50-007",
                "name": "Recycle gas to 34-R-005/006 (quenching gas)",
                "direction": "out",
                "other_drawing": "34-50-007",
                "other_item": "34-R-005/006",
                "line_number": '12"-PG-3402002-FA21',
                "notes": "Connector, destination and line number verified in lower-left source-render crop.",
            },
            {
                "id": "OPC_34-50-019",
                "tag": "34-50-019",
                "name": "Recycle gas from 34-V-033",
                "direction": "in",
                "other_drawing": "222-34-50-019",
                "other_item": "34-V-033",
                "line_number": '16"-PG-3401901-FA21',
                "confidence": 0.98,
                "notes": "Callout and line number verified in tile r1c1.",
            },
            {
                "id": "OPC_34-50-008",
                "tag": "34-50-008",
                "name": "Recycle gas to 34-E-018A/B/C",
                "direction": "out",
                "other_drawing": "222-34-50-008",
                "other_item": "34-E-018A/B/C",
                "line_number": '10"-PG-3402001-FA21',
                "confidence": 0.99,
                "notes": "Callout and line number verified in tile r3c1.",
            }
        ],
    },
    21: {
        "tiles": [
            "overview.png", "tiles/r1c4.png", "tiles/r3c4.png",
            "tiles/r1c2.png", "tiles/r2c2.png",
            "source_render_crop:suction_branches (page.png, normalized x=0.29..0.82, y=0.07..0.36)",
            "source_render_crop:psa_join (page.png, normalized x=0.11..0.84, y=0.57..0.96)",
        ],
        "equipment": [
            {
                "id": "34-V-029",
                "tag": "34-V-029",
                "name": "HC first stage suction drum",
                "kind": "vertical_vessel",
                "confidence": 0.9,
                "notes": "Tag and service verified on the page overview/title-block design data.",
            }
        ],
        "components": [
            {
                "id": "XV-157", "tag": "XV-157", "kind": "on_off_valve",
                "confidence": 0.99,
                "notes": "Motor-operated valve on the first-stage suction branch to 34-K-006A.",
            },
            {"id": "XV-158", "tag": "XV-158", "kind": "on_off_valve", "notes": "Motor-operated valve on the first-stage suction branch to 34-K-006B."},
            {"id": "XV-159", "tag": "XV-159", "kind": "on_off_valve", "notes": "Motor-operated valve on the first-stage suction branch to 34-K-006C."},
        ],
        "instruments": [
            {
                "id": "IS-160", "tag": "IS-160", "location": "unknown",
                "confidence": 0.99,
                "notes": "IS-160 is shown connected to the XV-157 motor actuator.",
            },
            {"id": "IS-161", "tag": "IS-161", "location": "unknown", "notes": "IS-161 is shown connected to the XV-158 motor actuator."},
            {"id": "IS-162", "tag": "IS-162", "location": "unknown", "notes": "IS-162 is shown connected to the XV-159 motor actuator."},
        ],
        "lines": [
            {"id": "L_H3403009_TO_V029", "line_number": '3"-H-3403009-BA22', "service": "H", "from": "OPC_34-50-030_H3403009", "to": "34-V-029", "flow_direction": "shown", "notes": "Incoming hydrogen product runs left and up, joining the makeup gas inlet header to 34-V-029."},
            {
                "id": "L_H3402113_TO_XV157", "service": "H",
                "from": "34-V-029", "to": "XV-157", "flow_direction": "shown",
                "confidence": 0.99,
                "notes": 'The vessel top outlet rises on 10"-H-3402113-BA26; the 34-K-006A branch reduces to 8 inches before XV-157. Other branches leave the header.',
            },
            {
                "id": "L_H3402129_TO_022", "line_number": '8"-H-3402129-DA22',
                "size": '8"', "service": "H", "from": "XV-157",
                "to": "OPC_34-50-022", "flow_direction": "shown", "confidence": 0.99,
                "notes": "The 8-inch run continues right from XV-157, up, and right to the 34-K-006A first-stage suction connector.",
            },
            {"id": "L_HEADER_TO_XV158", "service": "H", "from": {"line": "L_H3402113_TO_XV157"}, "to": "XV-158", "flow_direction": "shown", "notes": "The 34-V-029 outlet header branches down and right through an untagged valve to XV-158."},
            {"id": "L_H3402114_TO_024", "line_number": '8"-H-3402114-DA22', "size": '8"', "service": "H", "from": "XV-158", "to": "OPC_34-50-024_H3402114", "flow_direction": "shown", "notes": "The run continues right from XV-158, up, and right to the 34-K-006B first-stage suction connector."},
            {"id": "L_HEADER_TO_XV159", "service": "H", "from": {"line": "L_H3402113_TO_XV157"}, "to": "XV-159", "flow_direction": "shown", "notes": "The 34-V-029 outlet header branches down through a reducer and right through an untagged valve to XV-159."},
            {"id": "L_H3402115_TO_026", "line_number": '8"-H-3402115-DA22', "size": '8"', "service": "H", "from": "XV-159", "to": "OPC_34-50-026_H3402115", "flow_direction": "shown", "notes": "The run continues right from XV-159, up, and right to the 34-K-006C first-stage suction connector."},
        ],
        "signals": [
            {
                "from": "IS-160", "to": "XV-157", "type": "unknown",
                "purpose": "unknown", "confidence": 0.99,
                "notes": "A signal arrow leads from IS-160 to the XV-157 motor actuator in tile r1c2.",
            },
            {"from": "IS-161", "to": "XV-158", "type": "unknown", "purpose": "unknown", "notes": "A signal arrow leads from IS-161 to the XV-158 motor actuator."},
            {"from": "IS-162", "to": "XV-159", "type": "unknown", "purpose": "unknown", "notes": "A signal arrow leads from IS-162 to the XV-159 motor actuator."},
        ],
        "unreadable": [
            "The PSA hydrogen inlet and 34-V-029 top outlet through XV-157, XV-158 and XV-159 to the A, B and C first-stage suction connectors are traced. Other branches, equipment connections, instrument measurement points, and signal routes remain untraced.",
            "Signal continuation callouts 34-50-026 to PY-183C, 34-50-022 to PY-177C, and 34-50-024 to PY-180C are visible in tile r1c4; their signal endpoints/routes are not traced.",
        ],
        "connectors": [
            {"id": "OPC_34-50-030_H3403009", "tag": "34-50-030", "name": "Hydrogen product from 34-PK-010", "direction": "in", "other_drawing": "34-50-030", "other_item": "34-PK-010", "line_number": '3"-H-3403009-BA22', "notes": "Connector, source and line number verified in source-render crop."},
            {
                "id": "OPC_34-50-022",
                "tag": "34-50-022",
                "name": "Makeup gas to 34-K-006A first stage suction",
                "direction": "out",
                "other_drawing": "34-50-022",
                "other_item": "34-K-006A",
                "line_number": '8"-H-3402129-DA22',
                "confidence": 0.99,
                "notes": (
                    "Callout verified in tile r1c4; the immediate continuation is on page 022."
                ),
            },
            {
                "id": "OPC_34-50-024_H3402114",
                "tag": "34-50-024",
                "name": "Makeup gas to 34-K-006B first stage suction",
                "direction": "out",
                "other_drawing": "34-50-024",
                "other_item": "34-K-006B",
                "line_number": '8"-H-3402114-DA22',
                "confidence": 0.99,
                "notes": "Connector, line number, and destination verified in tile r1c4.",
            },
            {
                "id": "OPC_34-50-026_H3402115",
                "tag": "34-50-026",
                "name": "Makeup gas to 34-K-006C first stage suction",
                "direction": "out",
                "other_drawing": "34-50-026",
                "other_item": "34-K-006C",
                "line_number": '8"-H-3402115-DA22',
                "confidence": 0.99,
                "notes": "Connector, line number, and destination verified in tile r1c4.",
            }
        ],
    },
    23: {
        "tiles": [
            "overview.png", "tiles/r1c1.png", "tiles/r3c4.png",
            "tiles/r1c3.png", "tiles/r2c3.png",
            "source_render_crop:compressor_suction (page.png, normalized x=0.02..0.72, y=0.07..0.64)",
        ],
        "equipment": [
            {
                "id": "34-K-006A",
                "tag": "34-K-006A",
                "name": "HC makeup gas compressor A",
                "kind": "compressor",
                "confidence": 0.9,
                "notes": "Tag and service verified on the page overview/title block.",
            },
            {
                "id": "34-V-119A", "tag": "34-V-119A",
                "kind": "pulsation_dampener", "confidence": 0.99,
                "notes": "First-stage suction pulsation suppression device, identified by tag and note 8.",
            },
            {"id": "34-V-121A", "tag": "34-V-121A", "kind": "pulsation_dampener",
             "notes": "Second-stage suction pulsation suppression device, identified by tag and note 8."},
            {"id": "34-V-123A", "tag": "34-V-123A", "kind": "pulsation_dampener",
             "notes": "Third-stage suction pulsation suppression device, identified by tag and note 8."},
        ],
        "lines": [
            {
                "id": "L_H3402129_TO_V119A", "line_number": '8"-H-3402129-DA22',
                "size": '8"', "service": "H", "from": "OPC_34-50-022",
                "to": "34-V-119A", "flow_direction": "shown", "confidence": 0.99,
                "notes": "The sheet 022 makeup-gas connector runs right, turns down, and enters the top of 34-V-119A.",
            },
            {
                "id": "L_V119A_TO_K006A", "from": "34-V-119A", "to": "34-K-006A",
                "flow_direction": "inferred", "confidence": 0.99,
                "notes": "The bottom of 34-V-119A connects to the first stage of 34-K-006A.",
            },
            {"id": "L_H3402220_TO_V121A", "line_number": '6"-H-3402220-DA22',
             "size": '6"', "service": "H", "from": "OPC_34-50-022_H3402220",
             "to": "34-V-121A", "flow_direction": "shown",
             "notes": "The second-stage suction line turns down and enters 34-V-121A."},
            {"id": "L_V121A_TO_K006A", "from": "34-V-121A", "to": "34-K-006A",
             "flow_direction": "inferred",
             "notes": "The bottom of 34-V-121A connects to the second stage of 34-K-006A; direction follows the shown suction inlet."},
            {"id": "L_H3402222_TO_V123A", "line_number": '6"-H-3402222-EA21',
             "size": '6"', "service": "H", "from": "OPC_34-50-022_H3402222",
             "to": "34-V-123A", "flow_direction": "shown",
             "notes": "The third-stage suction line turns down and enters 34-V-123A."},
            {"id": "L_V123A_TO_K006A", "from": "34-V-123A", "to": "34-K-006A",
             "flow_direction": "inferred",
             "notes": "The bottom of 34-V-123A connects to the third stage of 34-K-006A; direction follows the shown suction inlet."},
        ],
        "unreadable": [
            "The sheet 022 makeup-gas connectors are traced through 34-V-119A, 34-V-121A, and 34-V-123A to the respective compressor stages. Other equipment connections, ordered line paths, instrument measurement points, and signal routes remain untraced."
        ],
        "connectors": [
            {
                "id": "OPC_34-50-022",
                "tag": "34-50-022",
                "name": "Makeup gas from 34-V-029",
                "direction": "in",
                "other_drawing": "34-50-022",
                "other_item": "34-V-029",
                "line_number": '8"-H-3402129-DA22',
                "confidence": 0.99,
                "notes": (
                    "Callout and line number verified in tile r1c1; reciprocal "
                    "outgoing connector is on page 022."
                ),
            },
            {
                "id": "OPC_34-50-022_H3402220",
                "tag": "34-50-022",
                "name": "Makeup gas from 34-V-031A",
                "direction": "in",
                "other_item": "34-V-031A",
                "line_number": '6"-H-3402220-DA22',
                "confidence": 0.99,
                "notes": "Connector, line number, and source equipment verified in tile r1c1.",
            },
            {
                "id": "OPC_34-50-022_H3402222",
                "tag": "34-50-022",
                "name": "Makeup gas from 34-V-032A",
                "direction": "in",
                "other_item": "34-V-032A",
                "line_number": '6"-H-3402222-EA21',
                "confidence": 0.99,
                "notes": "Connector, line number, and source equipment verified in tile r1c1.",
            }
        ],
    },
    29: {
        "tiles": [
            "overview.png",
            "tiles/r6c9.png",
            "source_pdf_crop:left_sulfiding_agent_continuation",
            "source_pdf_crop:right_lower_unifining_continuation",
            "source_pdf_crop:sulfiding_connector_condition (scale=3, crop=(95,438,1668,1111))",
            "tiles/r4c5.png",
            "tiles/r5c2.png",
            "tiles/r5c3.png",
            "tiles/r5c4.png",
            "tiles/r5c5.png",
            "tiles/r6c4.png",
            "source_render_crop:discharge_branches (page.png, normalized x=0.155..0.81, y=0.66..0.85)",
        ],
        "equipment": [
            {
                "id": "34-P-015",
                "tag": "34-P-015",
                "kind": "pump",
                "confidence": 0.9,
                "notes": "Tag and pump symbol verified on the overview; the vessel suction and discharge to the sheet 003 connector are traced.",
            },
            {
                "id": "34-V-036",
                "tag": "34-V-036",
                "kind": "vertical_vessel",
                "confidence": 0.9,
                "notes": "Tag and vessel symbol verified on the overview; the bottom outlet to 34-P-015 is traced.",
            },
        ],
        "components": [
            {
                "id": "FV-199", "tag": "FV-199", "kind": "control_valve",
                "fail_position": "FC", "confidence": 0.99,
                "notes": "FV-199 is on the sheet 003 discharge route; a parallel bypass is shown.",
            }
        ],
        "lines": [
            {
                "id": "L_CH3402903_TO_P015", "line_number": '2"-CH-3402903-AA22',
                "size": '2"', "service": "CH", "from": "34-V-036", "to": "34-P-015",
                "flow_direction": "shown", "confidence": 0.99,
                "notes": 'The vessel bottom outlet runs left and down, then left into the pump suction; the inlet has a 3" x 2" reducer and other connections.',
            },
            {
                "id": "L_P015_TO_FV199", "service": "CH", "from": "34-P-015",
                "to": "FV-199", "flow_direction": "shown", "confidence": 0.99,
                "notes": "Pump discharge rises, runs left through the flow elements, and reaches FV-199; other branches and a valve bypass are present.",
            },
            {
                "id": "L_CH3402904_TO_003", "line_number": '2"-CH-3402904-AA22',
                "size": '2"', "service": "CH", "from": "FV-199",
                "to": "OPC_34-50-003_CH3402904", "flow_direction": "shown",
                "confidence": 0.99,
                "notes": "The control-valve outlet runs left to the sheet 003 sulfiding connector; a bypass and other branches are also present.",
            },
            {
                "id": "L_CH3402908_TO_203", "line_number": '1½"-CH-3402908-AA22',
                "size": '1½"', "service": "CH", "from": {"line": "L_CH3402904_TO_003"},
                "to": "OPC_34-50-203_CH3402908", "flow_direction": "shown",
                "notes": "A branch downstream of FV-199 runs down and right to the sheet 203 sulfiding connector; it crosses the pump discharge and vessel suction lines without joining them.",
            },
        ],
        "unreadable": [
            "The vessel-to-pump suction, discharge through FV-199 to sheet 003, and downstream branch to sheet 203 are traced. The bypass, other branches, instrument measurement points, and signal routes remain untraced.",
        ],
        "connectors": [
            {
                "id": "OPC_34-50-003_CH3402904",
                "tag": "34-50-003",
                "name": "Sulfiding agent to 34-P-012A/B",
                "direction": "out",
                "other_drawing": "01990-34-50-003",
                "other_item": "34-P-012A/B",
                "line_number": '2"-CH-3402904-AA22',
                "confidence": 0.99,
                "notes": "Connector, line number and 40°C-NI condition verified in the source PDF; the sheet 003 partner has the same condition.",
            },
            {
                "id": "OPC_34-50-203_CH3402908",
                "tag": "34-50-203",
                "name": "Sulfiding agent to 34-P-001A/B at distillate unifining section",
                "direction": "out",
                "other_drawing": "34-50-203",
                "other_item": "34-P-001A/B",
                "line_number": '1½"-CH-3402908-AA22',
                "confidence": 0.99,
                "notes": "Connector, line number, and destination verified in source PDF crop.",
            }
        ],
    },
}


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    queue = {item["page_number"]: item for item in manifest["queue"]}
    out_dir = REBUILD / "extract"
    out_dir.mkdir(parents=True, exist_ok=True)

    pending: list[tuple[int, Path, dict]] = []
    for page, evidence in REVIEWED.items():
        target = out_dir / f"page_{page:03}.json"
        if target.exists():
            raise FileExistsError(f"Refusing to overwrite extraction: {target}")
        legacy_path = ROOT / queue[page]["legacy_placeholder_path"]
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
        record = {
            "schema_version": legacy["schema_version"],
            "page": page,
            "sheet": {**legacy["sheet"], **evidence.get("sheet_overrides", {})},
            "equipment": evidence.get("equipment", []),
            "components": evidence.get("components", []),
            "instruments": evidence.get("instruments", []),
            "lines": evidence.get("lines", []),
            "signals": evidence.get("signals", []),
            "off_page_connectors": evidence.get("connectors", []),
            "boundaries": [],
            "tiles_reviewed": evidence["tiles"],
            "unreadable": evidence.get("unreadable", [
                "Partial source review only. Equipment connections, ordered line paths, "
                "instrument measurement points, and signal routes remain untraced; "
                "this page must stay REVIEW_REQUIRED and must not contribute topology."
            ]),
        }
        validated = PageExtraction.model_validate(record)
        pending.append((page, target, validated.model_dump(mode="json", by_alias=True)))

    for page, target, record in pending:
        target.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        entry = queue[page]
        entry["processed_status"] = "partial_review"
        entry["extraction_json_path"] = target.relative_to(ROOT).as_posix()
        entry["last_validation_result"] = {
            "schema_valid": True,
            "status": "partial_review",
            "graph_approved": False,
            "notes": "PageExtraction schema validation passed; topology review is incomplete.",
        }
        entry["unreadable_unresolved_items"] = [
            "Partial source review recorded in the rebuild extraction JSON; topology is incomplete."
        ]
        entry["source_revision_evidence"]["evidence_source"] = (
            f"{entry['source_pdf_path']} (visually reviewed local overview/regions)"
        )

    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Recorded {len(pending)} partial priority-page reviews; all remain REVIEW_REQUIRED.")


if __name__ == "__main__":
    main()
