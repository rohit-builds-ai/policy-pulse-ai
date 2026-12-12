"""Run the fixed evaluation dataset across retrieval configurations.

Usage:
    python scripts/run_eval.py                 # full run, writes eval/results/latest.json
    python scripts/run_eval.py --no-hybrid      # skip slow configurations

Never fabricates numbers: every metric in the output comes from a real query
against the seeded corpus. If a metric cannot be computed it is reported as
"not_evaluated" rather than guessed.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from policy_ai.app import build_app  # noqa: E402
from policy_ai.core.config import Settings  # noqa: E402
from policy_ai.eval.metrics import (  # noqa: E402
    CONFIGURATIONS,
    load_dataset,
    run_configuration,
    summarise_by_category,
)

DATASET = ROOT / "eval" / "datasets" / "policy_pulse_v1.jsonl"


def resolve_expected_chunks(app, cases) -> list:
    """Map expected_evidence filenames (or chunk IDs) to concrete chunk IDs.

    The dataset records documents by filename, but retrieval evaluates at chunk
    granularity. This returns, per case, the set of chunk IDs that belong to any
    expected document -- so recall/MRR/nDCG measure whether the right document
    was surfaced, at the granularity the retriever actually operates on.
    """
    from policy_ai.db.models import Chunk, Document

    with app.session_factory() as session:
        docs = {d.filename: d.id for d in session.query(Document).all()}
        chunks_by_doc: dict[str, list[str]] = {}
        for chunk in session.query(Chunk).all():
            chunks_by_doc.setdefault(chunk.document_id, []).append(chunk.id)

    resolved = []
    for case in cases:
        ids: list[str] = []
        for ref in case.expected_evidence:
            if ref in docs:  # filename
                ids.extend(chunks_by_doc.get(docs[ref], []))
            elif ref in chunks_by_doc or any(ref in v for v in chunks_by_doc.values()):
                # Already a chunk id
                ids.append(ref)
        resolved.append((case, list(dict.fromkeys(ids))))
    return resolved


def seed(app) -> None:
    # The single shared corpus definition keeps seeded filenames aligned with
    # the eval dataset's expected_evidence refs.
    from policy_ai.demo.seed import seed_docs

    seed_docs(app)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--configs", nargs="*", default=list(CONFIGURATIONS))
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "results" / "latest.json")
    args = parser.parse_args()

    if not args.dataset.exists():
        print(f"dataset not found: {args.dataset}", file=sys.stderr)
        return 2

    cases = load_dataset(args.dataset)
    print(f"dataset: {args.dataset} ({len(cases)} cases)")

    # A fresh store per run: results never depend on a stale index.
    eval_dir = Path(tempfile.mkdtemp(prefix="policy-pulse-eval-"))
    # Pin an isolated SQLite file and Qdrant collection: an operator's .env may
    # point DATABASE_URL at a shared database, which the eval must never touch.
    settings = Settings(
        demo_mode=True,
        data_dir=eval_dir,
        database_url=f"sqlite:///{(eval_dir / 'policy_pulse.db').as_posix()}",
        qdrant_collection="policy_pulse_eval",
    )
    app = build_app(settings)
    # Rebuild the retrieval index from what is persisted.
    app.reload_index()
    if app.index_stats()["documents"] == 0:
        print("seeding demo corpus...")
        seed(app)
        app.reload_index()

    retrieval = app.retrieval
    # Resolve filename-based expectations to chunk IDs so retrieval metrics are
    # computed at the granularity the retriever operates on.
    resolved = resolve_expected_chunks(app, cases)
    resolved_cases = []
    for case, chunk_ids in resolved:
        case.expected_evidence = chunk_ids
        resolved_cases.append(case)
    cases = resolved_cases

    def fmt(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.3f}"

    all_metrics: dict[str, dict] = {}
    all_rows: dict[str, list[dict]] = {}

    started = time.perf_counter()
    for name in args.configs:
        config = CONFIGURATIONS[name]
        print(f"running {name} ...", flush=True)
        metrics, rows = run_configuration(retrieval, cases, config, settings)
        all_metrics[name] = metrics
        all_rows[name] = rows
        print(
            f"  recall@5={metrics['recall@5']:.3f} mrr={metrics['mrr']:.3f} "
            f"ndcg@10={metrics['ndcg@10']:.3f} "
            f"abstain_p={fmt(metrics['abstention_precision'])} "
            f"abstain_r={fmt(metrics['abstention_recall'])} "
            f"acc={fmt(metrics['answer_accuracy'])} "
            f"p50={metrics['p50_latency_ms']:.0f}ms"
        )

    payload = {
        "dataset": args.dataset.relative_to(ROOT).as_posix() if args.dataset.is_relative_to(ROOT) else str(args.dataset),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "offline",
        "configurations": list(all_metrics),
        "metrics": all_metrics,
        "by_category": summarise_by_category([row for rows in all_rows.values() for row in rows]),
        "rows": all_rows,
        "wall_seconds": round(time.perf_counter() - started, 2),
        "note": (
            "Offline mode: the dense 'embedding' is a deterministic TF-IDF projection, "
            "and answers are extractive. These metrics characterise the retrieval "
            "and abstention logic, not the quality of a paid semantic provider."
        ),
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwrote {args.out}")

    # Print the baseline comparison table.
    print("\n=== baseline comparison ===")
    print(f"{'config':<16}{'R@5':>7}{'MRR':>7}{'nDCG@10':>10}{'abstP':>8}{'abstR':>8}{'acc':>7}{'p50ms':>8}")
    for name, m in all_metrics.items():
        print(
            f"{name:<16}{m['recall@5']:>7.3f}{m['mrr']:>7.3f}{m['ndcg@10']:>10.3f}"
            f"{fmt(m['abstention_precision']):>8}{fmt(m['abstention_recall']):>8}"
            f"{fmt(m['answer_accuracy']):>7}{m['p50_latency_ms']:>8.0f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())