# U-34 recovery inventory

The bullets below describe the initial recovery inventory, not the current
approval status. Consult `input_pid_manifest.json` for the live queue.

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

## Approved-subset build

The priority pages now contain approved, visually verified subsets, not complete
sheet extractions. Remaining paths, signals, and connectors are recorded as
unresolved. Other pages remain excluded until individually reviewed and approved.

From the repository root, build and run QA with the explicitly selected,
source-verified connector reconciliation report:

```sh
python tools/build_u34_approved.py --reconciliation work/U-34/rebuild/connector_reconciliation/corpus_batch_105.json
```

Run the final corpus QA after the approved-only build:

```sh
python tools/qa_u34_corpus.py \
  --reconciliation work/U-34/rebuild/connector_reconciliation/corpus_batch_105.json \
  --output work/U-34/rebuild/qa/final_corpus.json
```

The output is `kg/graph.json`, with QA in `qa/approved_graph.json`. Select or
create a current reconciliation report whenever approved pages or matches change;
the priority report generator only covers the original eight sheets. For a heat
exchanger with process edges, `attributes.verified_single_circuit_lines` lists
all line IDs visually verified to belong to the same circuit. Different or
unverified circuits must remain unresolved until modeled separately. For a
visually verified two-line inlet/outlet circuit with a service change,
`attributes.verified_service_transition` also records `line_services` (line ID
to service) and a nonempty source-evidence description. The build
rejects unapproved records, nonlocal endpoints, ambiguous connector matches,
connector tags that do not reference the matched drawing, and missing evidence
rather than filling gaps by inference.
