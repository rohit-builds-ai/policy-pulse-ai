#!/usr/bin/env python
"""Seed the synthetic demo corpus into the configured data store.

Uses the same settings as the API (DATA_DIR / DATABASE_URL from the environment
or .env), so the seeded data is exactly what the server reads. Idempotent:
re-ingesting identical content hashes is a no-op. Safe to run on every start.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from policy_ai.app import build_app  # noqa: E402
from policy_ai.core.config import Settings  # noqa: E402
from policy_ai.demo.seed import demo_corpus  # noqa: E402,F401 - re-exported for callers
from policy_ai.demo.seed import seed_docs as _seed_docs  # noqa: E402


def seed_docs(app, settings=None) -> dict:
    """Backward-compatible wrapper; ``settings`` is unused."""
    return _seed_docs(app)


def main() -> int:
    settings = Settings(demo_mode=True)
    app = build_app(settings)
    stats = _seed_docs(app)
    print("stats:", stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
