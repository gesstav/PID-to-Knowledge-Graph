# U-32 deterministic bulk extraction

This runner supplements the existing reviewed Batch A/B artifacts. It does not
revisit or rewrite pages through 51. It reads only `pids-process` and
`pids-utilities` rows after 51 from the gitignored `work/U-32/source_map.csv`,
renders each source page independently (two workers by default), and persists
compact candidate evidence.
The source map contains 134 P&ID page records:
111 process and 23 utility. Several records point to multi-page/split source
drawings; these are page records, not a count of unique PDFs. The incoming
directories contain 105 process PDFs and 22 utility PDFs. Two process sources
are already represented by completed legacy Pages 1 and 6 and are not bulk
reprocessed.

Automatic output is explicitly candidate-only. PDF text is preferred; OCR
confidence and coordinate provenance are retained. Each generated overview is
kept as lightweight evidence while native page images and disposable tile crops
are removed with the temporary work directory. The overview hash, dimensions,
tile manifest, and source hash remain in page evidence. The geometry pass
records long horizontal/vertical raster runs as route hypotheses, not
connectivity. This version does not claim vector-path endpoint tracing,
arrowhead direction, tee-versus-crossing classification, or separate dashed
signal tracing; those remain explicit review blockers. No automatic semantic
edge is admitted: the existing frozen gate requires canonical endpoint review
and native measurements. Ambiguity is consolidated in the review queue. This
is not engineering completion or manual review. Every successful automatic
page remains `AUTO_PROCESSED_REVIEW_REQUIRED`; confidence alone never upgrades
a page to `AUTO_PROCESSED_HIGH_CONFIDENCE` or `FULLY_REVIEWED`.

## Run / resume

From the repository root:

```bash
python U-32/pid_only/route_first/bulk/bulk_pipeline.py
```

The runner resumes by default. `--resume` makes that intent explicit. It skips
already persisted output only when its input PDF hash and
page identity match. Recoverable errors are saved as `NOT_PROCESSED` page
records; later pages continue. Re-run the same command after repairing an
input or transient failure. To extract only a bounded set:

```bash
python U-32/pid_only/route_first/bulk/bulk_pipeline.py --resume --pages 52-61
```

The checkpoint stores `completed_pages`, `failed_pages`,
`total_in_scope_records`, `last_completed_page`, and an update timestamp.
It is refreshed after each configured 10 completed pages. Resume authority
comes from per-page JSON plus the source PDF SHA-256, so a stale checkpoint
does not cause valid outputs to be discarded.

Build consolidated graph data and the standalone viewer from persisted output:

```bash
python U-32/pid_only/route_first/bulk/build_outputs.py
```

The build command writes a standalone viewer to
`U-32_DigitalTwin_CODESPACE_CURRENT.html` and a package named
`U-32_CODESPACE_BULK_HANDOFF.tar.gz`. The archive contains only lightweight
page outputs, retained overviews, checkpoints, graph data, reports, scripts,
tests, HTML, and a `SHA256SUMS` manifest; it excludes PDFs, the uploaded source
archive, temporary crops, and disposable render caches.

Tests:

```bash
python -m unittest discover -s U-32/pid_only/route_first/bulk/tests -v
```

The rendering intermediates live in the configured work directory and are
deleted after each successful page extraction. Persisted page JSON records
include source PDF SHA-256, PDF page, render dimensions/transform, tile
manifest metadata, extraction methods, and OCR confidences.
