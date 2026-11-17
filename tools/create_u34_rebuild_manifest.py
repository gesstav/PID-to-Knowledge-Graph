#!/usr/bin/env python3
"""Create the repository-local U-34 page queue from the staged corpus."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "U-34"
REBUILD = WORK / "rebuild"
MANIFEST_PATH = REBUILD / "input_pid_manifest.json"


def main() -> None:
    if MANIFEST_PATH.exists():
        raise SystemExit(f"Refusing to overwrite existing progress manifest: {MANIFEST_PATH}")

    source_manifest = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    with (WORK / "source_map.csv").open(newline="", encoding="utf-8") as source_map:
        pdfs = list(csv.DictReader(source_map))

    pdf_by_page: dict[int, str] = {}
    for row in pdfs:
        start = int(row["first_merged_page"])
        count = int(row["page_count"])
        for page in range(start, start + count):
            pdf_by_page[page] = row["source_pdf"]

    page_data = {int(page["page"]): page for page in source_manifest["pages"]}
    if set(pdf_by_page) != set(page_data):
        raise SystemExit("source_map.csv and manifest.json page coverage do not agree")
    if len(pdfs) != 181 or len(page_data) != 205:
        raise SystemExit(f"Unexpected corpus size: {len(pdfs)} PDFs, {len(page_data)} pages")

    queue = []
    for page_number in sorted(page_data):
        page = page_data[page_number]
        number = f"{page_number:02}"
        legacy_path = WORK / "extract" / f"page_{number}.json"
        extraction_path = REBUILD / "extract" / f"page_{page_number:03}.json"
        legacy = json.loads(legacy_path.read_text(encoding="utf-8")) if legacy_path.exists() else {}
        sheet = legacy.get("sheet", {})
        unreadable = legacy.get("unreadable", [])
        title_crop = WORK / "extract" / ".review" / f"page_{page_number}_title.png"
        if not title_crop.exists():
            title_crop = None

        queue.append(
            {
                "pid_identifier": Path(pdf_by_page[page_number]).stem,
                "pdf_filename": pdf_by_page[page_number],
                "page_number": page_number,
                "source_pdf_path": f"docs/P&IDs/{pdf_by_page[page_number]}",
                "source_map_pdf_page": page_number
                - int(next(r["first_merged_page"] for r in pdfs if r["source_pdf"] == pdf_by_page[page_number]))
                + 1,
                "render_path": f"work/U-34/pages/page_{number}/overview.png",
                "overview_grid_path": f"work/U-34/pages/page_{number}/overview_grid.png",
                "title_crop_path": str(title_crop.relative_to(ROOT)) if title_crop else None,
                "hints_path": f"work/U-34/hints/page_{number}.json",
                "extraction_route": page.get("route"),
                "disposition": "REVIEW_REQUIRED",
                "processed_status": "placeholder_present" if legacy_path.exists() else "not_started",
                "extraction_json_path": str(extraction_path.relative_to(ROOT)),
                "legacy_placeholder_path": str(legacy_path.relative_to(ROOT)) if legacy_path.exists() else None,
                "source_revision_evidence": {
                    "drawing_number": sheet.get("drawing_number"),
                    "revision": sheet.get("revision"),
                    "issue_status": sheet.get("issue_status"),
                    "evidence_source": str(legacy_path.relative_to(ROOT)) if sheet else None,
                },
                "unreadable_unresolved_items": unreadable,
                "last_validation_result": None,
            }
        )

    REBUILD.mkdir(parents=True, exist_ok=True)
    document = {
        "manifest_version": 1,
        "plant_id": "u-34",
        "plant_name": "U-34",
        "source_of_truth": "work/U-34/source_map.csv",
        "pdf_count": len(pdfs),
        "page_count": len(queue),
        "dispositions": [
            "NEW_EXTRACTED",
            "CARRIED_FORWARD_VERIFIED",
            "REVIEW_REQUIRED",
            "EXCLUDED_WITH_EVIDENCE",
            "FAILED",
        ],
        "approved_graph_dispositions": ["NEW_EXTRACTED", "CARRIED_FORWARD_VERIFIED"],
        "queue": queue,
    }
    MANIFEST_PATH.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    existing_pages = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((WORK / "extract").glob("page_*.json"))
    ]
    totals = {
        key: sum(len(page.get(key, [])) for page in existing_pages)
        for key in ("equipment", "components", "instruments", "lines", "signals", "off_page_connectors")
    }
    report = [
        "# U-34 recovery inventory",
        "",
        "- Authority: 181 PDFs mapped to 205 merged pages by `work/U-34/source_map.csv`.",
        "- All 181 mapped PDFs are present under `docs/P&IDs/`; source PDFs are excluded from Git by `*.pdf`.",
        "- `work/U-34/manifest.json` records per-page rendering and routing metadata.",
        "- Existing local assets: 205 hint files, 164 extraction JSON files, and 205 page-render directories.",
        "- Existing extraction JSON files are all `REVIEW_REQUIRED` and are treated as placeholders, not approved topology.",
        "- Existing extraction records: "
        + ", ".join(f"{key}={value}" for key, value in totals.items())
        + ".",
        "- Missing extraction JSON pages: 83-123.",
        "- The eight priority sheets 003, 004, 008, 019, 020, 021, 023, and 029 require fresh source review.",
        "- New validated extractions are directed to `work/U-34/rebuild/extract/` so placeholder files remain unchanged.",
        "- No graph edge or node count is inferred from historical summary counts.",
        "",
    ]
    (REBUILD / "recovery_inventory.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Wrote {MANIFEST_PATH} ({len(pdfs)} PDFs / {len(queue)} pages)")


if __name__ == "__main__":
    main()
