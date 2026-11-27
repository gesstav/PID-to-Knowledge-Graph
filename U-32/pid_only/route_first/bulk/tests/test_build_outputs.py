import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch


MODULE = Path(__file__).resolve().parents[1] / "build_outputs.py"
SPEC = importlib.util.spec_from_file_location("build_outputs", MODULE)
outputs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(outputs)


class BuildOutputTests(unittest.TestCase):
    def test_source_rows_exclude_pfd_categories(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_map = root / "work/U-32/source_map.csv"
            source_map.parent.mkdir(parents=True)
            source_map.write_text(
                "page,category,drawing_stem,source_pdf,pdf_page\n"
                "52,pids-process,PID-52,work/U-32/incoming/pids-process/PID-52.pdf,1\n"
                "53,pids-utilities,PID-53,work/U-32/incoming/pids-utilities/PID-53.pdf,1\n"
                "54,pfds-process,PFD-54,work/U-32/incoming/pfds-process/PFD-54.pdf,1\n",
                encoding="utf-8",
            )
            with patch.object(outputs, "ROOT", root):
                rows = outputs.load_source_rows()
        self.assertEqual([row["category"] for row in rows], ["pids-process", "pids-utilities"])

    def test_source_rows_reject_u34_source_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_map = root / "work/U-32/source_map.csv"
            source_map.parent.mkdir(parents=True)
            source_map.write_text(
                "page,category,drawing_stem,source_pdf,pdf_page\n"
                "52,pids-process,PID-52,work/U-34/incoming/pids-process/PID-52.pdf,1\n",
                encoding="utf-8",
            )
            with patch.object(outputs, "ROOT", root), self.assertRaises(RuntimeError):
                outputs.load_source_rows()

    def test_connector_auto_match_requires_independent_reciprocal_evidence(self):
        left = {
            "candidate_id": "left",
            "drawing_number": "222-32-50-044-02",
            "other_drawing": "222-32-50-045-01",
            "line_number": "3IN-PL-3204302-AA52",
            "service": "PROCESS WATER",
            "direction": "OUT",
            "source_kind": "PID",
            "source_pdf": "work/U-32/incoming/pids-process/left.pdf",
            "page": 52,
            "equipment": "32-P-101",
        }
        right = {
            **left,
            "candidate_id": "right",
            "drawing_number": "222-32-50-045-01",
            "other_drawing": "222-32-50-044-02",
            "direction": "IN",
            "source_pdf": "work/U-32/incoming/pids-process/right.pdf",
            "page": 53,
        }
        result = outputs.connector_match_score(left, right)
        self.assertEqual(result["classification"], "AUTO_MATCH_HIGH_CONFIDENCE")
        self.assertTrue(all(result["factors"].values()))
        self.assertFalse(result["gate_admitted"])

        right["line_number"] = "3IN-PL-3204303-AA52"
        result = outputs.connector_match_score(left, right)
        self.assertNotEqual(result["classification"], "AUTO_MATCH_HIGH_CONFIDENCE")
        self.assertIn("INDEPENDENT_CONNECTOR_EVIDENCE_INCOMPLETE", result["blockers"])

    def test_coarse_geometry_hints_remain_unadmitted_and_source_located(self):
        page = {
            "page": 52,
            "page_state": "AUTO_PROCESSED_REVIEW_REQUIRED",
            "source": {"source_pdf": "source.pdf", "pdf_page": 1},
            "extraction": {
                "entities": [],
                "unreadable_text_run_count": 2,
                "unreadable_text_evidence": [{
                    "text_sample": "low confidence",
                    "confidence": 0.1,
                    "evidence_method": "text_layer",
                    "bbox_norm": [0.2, 0.3, 0.4, 0.5],
                    "tile": "r1c1",
                }],
            },
            "render": {"tiles": [{"name": "r1c1", "norm": [0.0, 0.0, 0.6, 1.0]}]},
            "topology": {
                "route_candidates": [],
                "geometric_line_hints": [{
                    "orientation": "horizontal",
                    "bbox_norm": [0.1, 0.2, 0.3, 0.25],
                    "approx_length_px": 100,
                    "evidence_method": "raster morphology",
                    "confidence": 0.3,
                }],
            },
            "blockers": [],
            "review_issues": [],
        }
        with patch.object(outputs, "load_page_records", return_value=[page]):
            nodes, _, queue = outputs.bulk_nodes_and_candidates({52})
        hint = next(node for node in nodes if node["kind"] == "coarse_line_geometry")
        self.assertFalse(hint["gate_admitted"])
        self.assertEqual(hint["source"]["source_tile"], ["r1c1"])
        queue_item = next(item for item in queue if item["blocker_type"] == "uncertain_route_geometry")
        self.assertEqual(queue_item["source"]["bbox_norm"], [0.1, 0.2, 0.3, 0.25])
        self.assertIn("unreadable_text", {item["blocker_type"] for item in queue})
        unreadable = next(item for item in queue if item["id"] == "p52:unreadable-text:0001")
        self.assertEqual(unreadable["source"]["tile"], "r1c1")

    def test_html_includes_source_links_for_section_and_service_evidence(self):
        twin = {
            "coverage": [],
            "detailed_graph": {"nodes": [], "edges": []},
            "process_projection": {"nodes": [], "edges": []},
            "auto_route_candidates": [],
            "review_queue": [],
            "summary": {
                "sections_subsections_candidates": ["SECTION 3"],
                "service_candidates": ["COOLING WATER"],
            },
            "source_backed_sections_subsections": [{
                "text": "SECTION 3", "page": 52, "drawing_number": "222-32-50-044-02",
                "source_pdf": "work/U-32/incoming/pids-process/example.pdf", "pdf_page": 1,
                "confidence": 0.9, "evidence_method": "text_layer",
            }],
            "source_backed_service_legend": [{
                "text": "COOLING WATER", "page": 52, "drawing_number": "222-32-50-044-02",
                "source_pdf": "work/U-32/incoming/pids-process/example.pdf", "pdf_page": 1,
                "confidence": 0.8, "evidence_method": "ocr",
            }],
            "apc_binding": "empty",
        }
        html = outputs.standalone_html(twin)
        self.assertIn("source_backed_sections_subsections", html)
        self.assertIn("SECTION 3", html)
        self.assertIn("COOLING WATER", html)
        self.assertIn("#page=${x.pdf_page}", html)
        node = shutil.which("node")
        if node:
            script = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)[-1]
            checked = subprocess.run([node, "--check", "-"], input=script, text=True, capture_output=True)
            self.assertEqual(checked.returncode, 0, checked.stderr)


if __name__ == "__main__":
    unittest.main()
