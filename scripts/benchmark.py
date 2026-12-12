"""Measure ingestion and question latency on a generated corpus.

    python scripts/benchmark.py [--documents 10] [--paragraphs 200] [--queries 100]

Uses a temporary SQLite store, in-memory vectors and offline models, in one
process with no HTTP. The text is random policy-like filler: this measures
speed, not answer quality. Writes eval/results/benchmark.json.
"""
from __future__ import annotations

import argparse
import json
import platform
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from policy_ai.app import build_app  # noqa: E402
from policy_ai.core.config import Settings  # noqa: E402

SUBJECTS = "leave travel equipment payroll training security parking relocation pension overtime".split()
WORDS = (
    "employees managers contractors requests approval notice period days weeks written form "
    "department quarter annual limit receipt expense policy review eligible service record"
).split()


def paragraph(rng: random.Random, subject: str) -> str:
    sentences = [
        f"{subject.capitalize()} rule {rng.randint(1, 9999)}: " + " ".join(rng.choices(WORDS, k=14)) + "."
        for _ in range(6)
    ]
    return " ".join(sentences)


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=int, default=10)
    parser.add_argument("--paragraphs", type=int, default=200)
    parser.add_argument("--queries", type=int, default=100)
    args = parser.parse_args()
    rng = random.Random(7)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        app = build_app(
            Settings(
                _env_file=None,
                data_dir=Path(tmp),
                database_url=None,
                qdrant_url="http://127.0.0.1:1",
                llm_provider="mock",
                embedding_provider="offline",
            )
        )
        ingest_ms = []
        for number in range(args.documents):
            subject = SUBJECTS[number % len(SUBJECTS)]
            text = "\n\n".join(paragraph(rng, subject) for _ in range(args.paragraphs))
            started = time.perf_counter()
            app.ingestion.ingest(f"{subject}_{number}.txt", text.encode())
            ingest_ms.append((time.perf_counter() - started) * 1000)

        query_ms = []
        for _ in range(args.queries):
            question = f"What {' '.join(rng.sample(WORDS, 2))} applies to {rng.choice(SUBJECTS)}?"
            started = time.perf_counter()
            app.queries.ask(question)
            query_ms.append((time.perf_counter() - started) * 1000)
        stats = app.index_stats()

    result = {
        "documents": stats["documents"],
        "chunks": stats["chunks"],
        "queries": args.queries,
        "ingest_ms": {"first": round(ingest_ms[0]), "last": round(ingest_ms[-1])},
        "query_ms": {"p50": percentile(query_ms, 0.5), "p95": percentile(query_ms, 0.95)},
        "environment": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
    }
    (ROOT / "eval" / "results" / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
