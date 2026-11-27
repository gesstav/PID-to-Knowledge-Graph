#!/usr/bin/env python3
"""Create a source-PDF-free reproducible tarball and external SHA-256 sidecar."""
from __future__ import annotations

import argparse
import hashlib
import os
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
BULK = Path(__file__).resolve().parent

PACKAGE_README = """# U-32 Codespace bulk handoff

This package contains persisted U-32 P&ID evidence/candidate outputs and the
deterministic runner. It intentionally excludes source PDFs and disposable
render/crop caches. Automatic pages remain `AUTO_PROCESSED_REVIEW_REQUIRED`;
their OCR and geometric hypotheses are not engineering-approved topology.
PFD-derived topology and imported U-34 engineering content are excluded.

Resume extraction from the repository root:

```bash
python U-32/pid_only/route_first/bulk/bulk_pipeline.py --workers 2
```

Before resuming, place the source PDFs at the paths in the included
`work/U-32/source_map.csv`; the PDFs themselves are not in this archive.

Rebuild consolidated JSON, reports and standalone HTML:

```bash
python U-32/pid_only/route_first/bulk/build_outputs.py
```

Run focused tests:

```bash
python -m unittest discover -s U-32/pid_only/route_first/bulk/tests -v
```

`SHA256SUMS` hashes every other file in this archive; the archive's own SHA-256
is in the adjacent `.sha256` sidecar.
"""


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def collect() -> list[tuple[Path, str]]:
    entries: dict[str, Path] = {}

    def add(path: Path, arcname: str) -> None:
        if path.is_file():
            entries[arcname] = path

    for path in BULK.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".tmp", ".pyc"}:
            continue
        if path.name.endswith((".tar.gz", ".tgz")):
            continue
        add(path, f"U-32/pid_only/route_first/bulk/{path.relative_to(BULK).as_posix()}")
    for path in (ROOT / "U-32/pid_only/route_first/batch_a/reviews").glob("page_*.json"):
        add(path, path.relative_to(ROOT).as_posix())
    for path in (ROOT / "U-32/pid_only/route_first/batch_a/checkpoints").glob("*.json"):
        add(path, path.relative_to(ROOT).as_posix())
    batch_b = ROOT / "U-32/pid_only/route_first/batch_b"
    for path in batch_b.glob("checkpoint_*.json"):
        add(path, path.relative_to(ROOT).as_posix())
    for folder in ("reviews", "regions"):
        for path in (batch_b / folder).glob("page_*.json"):
            add(path, path.relative_to(ROOT).as_posix())
    for path in batch_b.glob("gate_batch_b_*_route_first.json"):
        add(path, path.relative_to(ROOT).as_posix())
    for path in (ROOT / "U-32/pid_only/route_first/gate").glob("*.json"):
        add(path, path.relative_to(ROOT).as_posix())
    for path in (ROOT / "U-32/pid_only").glob("review_manifest_*.json"):
        add(path, path.relative_to(ROOT).as_posix())
    for folder in (
        ROOT / "U-32/pid_only/route_first/batch_a",
        batch_b,
    ):
        for path in folder.rglob("*"):
            if path.is_file() and path.suffix.lower() in {".json", ".py", ".md", ".csv"}:
                add(path, path.relative_to(ROOT).as_posix())
    for rel in (
        "U-32/pid_only/approved_manifest.corrected.json",
        "U-32/pid_only/extract/page_001.json",
        "U-32/pid_only/extract/page_006.json",
        "U-32/pid_only/extract/page_134.json",
        "work/U-32/source_map.csv",
        "U-32_DigitalTwin_CODESPACE_CURRENT.html",
    ):
        add(ROOT / rel, rel)
    return sorted(((path, name) for name, path in entries.items()), key=lambda x: x[1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "U-32_CODESPACE_BULK_HANDOFF.tar.gz")
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    files = collect()
    if not files:
        raise SystemExit("No handoff files found")
    tmp = output.with_name(output.name + ".tmp")
    try:
        with tarfile.open(tmp, "w:gz", compresslevel=6) as archive:
            for path, name in files:
                archive.add(path, arcname=name, recursive=False)
            readme = PACKAGE_README.encode("utf-8")
            import io
            info = tarfile.TarInfo("README_HANDOFF.md")
            info.size = len(readme)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(readme))
            manifest = "".join(f"{digest(path)}  {name}\n" for path, name in files).encode("utf-8")
            info = tarfile.TarInfo("SHA256SUMS")
            info.size = len(manifest)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(manifest))
        with tarfile.open(tmp, "r:gz") as archive:
            if not archive.getmember("README_HANDOFF.md") or not archive.getmember("SHA256SUMS"):
                raise RuntimeError("archive content verification failed")
        if output.exists():
            timestamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            backup = output.with_name(f"{output.name[:-7]}.{timestamp}.tar.gz")
            if backup.exists():
                raise FileExistsError(f"refusing to overwrite handoff backup: {backup}")
            import shutil
            shutil.copy2(output, backup)
            existing_sidecar = output.with_suffix(output.suffix + ".sha256")
            if existing_sidecar.exists():
                shutil.copy2(existing_sidecar, backup.with_suffix(backup.suffix + ".sha256"))
        os.replace(tmp, output)
    finally:
        if tmp.exists():
            tmp.unlink()
    sidecar = output.with_suffix(output.suffix + ".sha256")
    sidecar_tmp = sidecar.with_name(sidecar.name + ".tmp")
    sidecar_tmp.write_text(f"{digest(output)}  {output.name}\n", encoding="utf-8")
    if sidecar_tmp.read_text(encoding="utf-8") != f"{digest(output)}  {output.name}\n":
        raise RuntimeError("handoff checksum sidecar verification failed")
    os.replace(sidecar_tmp, sidecar)
    print(f"files={len(files) + 2} archive={output} bytes={output.stat().st_size} sha256={digest(output)}")
    print(f"sidecar={sidecar}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
