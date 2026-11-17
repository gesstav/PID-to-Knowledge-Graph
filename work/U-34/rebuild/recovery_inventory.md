# U-34 recovery inventory

- Authority: 181 PDFs mapped to 205 merged pages by `work/U-34/source_map.csv`.
- All 181 mapped PDFs are present under `docs/P&IDs/`; source PDFs are excluded from Git by `*.pdf`.
- `work/U-34/manifest.json` records per-page rendering and routing metadata.
- Existing local assets: 205 hint files, 164 extraction JSON files, and 205 page-render directories.
- Existing extraction JSON files are all `REVIEW_REQUIRED` and are treated as placeholders, not approved topology.
- Existing extraction records: equipment=53, components=2, instruments=0, lines=0, signals=0, off_page_connectors=0.
- Missing extraction JSON pages: 83-123.
- The eight priority sheets 003, 004, 008, 019, 020, 021, 023, and 029 require fresh source review.
- New validated extractions are directed to `work/U-34/rebuild/extract/` so placeholder files remain unchanged.
- No graph edge or node count is inferred from historical summary counts.
