"""Seed the demo corpus into an app instance (used by CLI and tests)."""
from __future__ import annotations

import argparse
import sys

from policy_ai.app import build_app
from policy_ai.core.config import get_settings
from policy_ai.core.logging import configure_logging
from policy_ai.demo.content import make_scanned_pdf, sample_documents


def seed(demo_scanned: bool = False) -> int:
    configure_logging("INFO")
    app = build_app(get_settings())
    seeded = 0
    for filename, data, _content_type in sample_documents():
        result = app.ingestion.ingest(filename, data)
        state = "duplicate" if result.reused else result.document.status
        print(f"  {filename:<34} {state:<12} chunks={result.document.chunk_count}")
        seeded += 1
    if demo_scanned:
        scanned = app.ingestion.ingest("scanned_policy.pdf", make_scanned_pdf())
        print(f"  {'scanned_policy.pdf':<34} {scanned.document.status:<12} (expected failure demo)")
    print(f"\nIndexed {app.index_stats()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed the Policy Pulse AI demo corpus")
    parser.add_argument("--with-scanned", action="store_true", help="also ingest the image-only PDF (expected to fail)")
    args = parser.parse_args()
    return seed(demo_scanned=args.with_scanned)


if __name__ == "__main__":
    sys.exit(main())