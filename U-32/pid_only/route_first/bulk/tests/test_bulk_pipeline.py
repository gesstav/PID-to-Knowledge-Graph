import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


MODULE = Path(__file__).resolve().parents[1] / "bulk_pipeline.py"
SPEC = importlib.util.spec_from_file_location("bulk_pipeline", MODULE)
bulk = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bulk)


class BulkPipelineTests(unittest.TestCase):
    def test_classification_preserves_ocr_confidence(self):
        runs = [{"text": "32-K-002", "confidence": 0.82, "source": "ocr", "bbox": [0.2, 0.3, 0.25, 0.32]}]
        found = bulk.extract_entities(runs)
        self.assertEqual(found[0]["text"], "32-K-002")
        self.assertEqual(found[0]["confidence"], 0.82)
        self.assertEqual(found[0]["geometry_status"], "APPROXIMATE")

    def test_topology_candidates_do_not_assert_connectivity_or_admission(self):
        entities = [{
            "kind": "line_number",
            "text": "3IN-PL-3204302-AA52",
            "confidence": 0.91,
            "evidence_method": "ocr",
            "bbox_norm": [0.2, 0.3, 0.4, 0.31],
            "tiles": ["r1c1"],
        }]
        routes = bulk.topology_candidates(entities, 52, "222-32-50-044-02")
        self.assertEqual(len(routes), 1)
        self.assertIsNone(routes[0]["from"])
        self.assertIsNone(routes[0]["to"])
        self.assertIsNone(routes[0]["semantic_edge_candidate"])
        self.assertFalse(routes[0]["gate_admitted"])

    def test_checkpoint_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "checkpoint.json"
            bulk.atomic_json(path, {"completed": [52]})
            self.assertEqual(json.loads(path.read_text()), {"completed": [52]})

    def test_page_state_not_manual_review(self):
        self.assertEqual(bulk.AUTO_STATE, "AUTO_PROCESSED_REVIEW_REQUIRED")
        self.assertNotEqual(bulk.AUTO_STATE, "FULLY_REVIEWED")

    def test_text_candidates_retain_provenance_without_inventing_arrows(self):
        run = {
            "text": "BATTERY LIMIT STEAM INTERLOCK",
            "source": "ocr",
            "conf": 0.88,
            "bbox": [0.1, 0.2, 0.3, 0.25],
            "tile": "r1c1",
        }
        found = bulk.source_text_candidates([run])
        self.assertEqual(found["boundary_service_candidates"][0]["bbox_norm"], run["bbox"])
        self.assertEqual(found["notes_interlock_candidates"][0]["evidence_method"], "ocr")
        self.assertEqual(found["flow_arrow_candidates"], [])

    def test_source_text_candidates_keep_coordinates_and_confidence(self):
        run = {
            "text": "222-32-50-044-02 SECTION 3 COOLING WATER INTERLOCK BATTERY LIMIT",
            "source": "ocr",
            "conf": 0.875,
            "bbox": [0.1, 0.2, 0.3, 0.4],
            "tile": "r1c1",
        }
        found = bulk.source_text_candidates([run])
        self.assertEqual(found["title_block_candidates"][0]["text"], "222-32-50-044-02")
        self.assertEqual(found["service_legend_candidates"][0]["bbox_norm"], run["bbox"])
        self.assertEqual(found["service_legend_candidates"][0]["confidence"], 0.875)
        self.assertEqual(found["boundary_service_candidates"][0]["tile"], "r1c1")
        self.assertEqual(found["notes_interlock_candidates"][0]["tile"], "r1c1")


if __name__ == "__main__":
    unittest.main()
