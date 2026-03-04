#!/usr/bin/env python3
"""Ingest sample documents from documents/verticals/ with vertical metadata."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.pipeline import run_ingestion

VERTICALS_DIR = Path(__file__).resolve().parent.parent / "documents" / "verticals"

# Map filename prefix to vertical ID
VERTICAL_MAP = {
    "autotrader": "autotrader",
    "kaiser": "kaiser",
    "deanza": "deanza",
    "zillow": "zillow",
    "bat": "bat",
    "collections": "collections",
    "insurance": "insurance",
    "legal": "legal",
    "hospitality": "hospitality",
    "b2bsales": "b2bsales",
    "fieldservices": "fieldservices",
    "ecommerce": "ecommerce",
    "government": "government",
}


def main():
    if not VERTICALS_DIR.exists():
        print(f"Verticals directory not found: {VERTICALS_DIR}")
        sys.exit(1)

    files = sorted(VERTICALS_DIR.glob("*.txt"))
    if not files:
        print("No .txt files found in verticals directory")
        sys.exit(1)

    print(f"Found {len(files)} vertical sample files")

    for filepath in files:
        # Derive vertical from filename (e.g. "kaiser-sample.txt" -> "kaiser")
        prefix = filepath.stem.split("-")[0].lower()
        vertical = VERTICAL_MAP.get(prefix)
        if not vertical:
            print(f"  Skipping {filepath.name} — no matching vertical for prefix '{prefix}'")
            continue

        print(f"  Ingesting {filepath.name} as vertical={vertical}...")
        # Create a temp dir with just this file for run_ingestion
        import tempfile
        import shutil

        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / filepath.name
            shutil.copy2(filepath, dest)
            result = run_ingestion(Path(tmpdir), vertical=vertical)

        print(
            f"    -> {result.chunks_created} chunks, "
            f"{result.files_processed} processed, "
            f"{result.files_failed} failed, "
            f"{result.elapsed_seconds:.1f}s"
        )

    print("Done!")


if __name__ == "__main__":
    main()
