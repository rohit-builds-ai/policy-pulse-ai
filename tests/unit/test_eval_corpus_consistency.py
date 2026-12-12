"""Regression: the seeded demo corpus filenames must match the eval dataset.

An earlier bug seeded "benefits.txt" while the dataset expects
"benefits_guide.txt", so the CLI and API evaluations disagreed (and some
expected-evidence references resolved to nothing). This test pins the shared
corpus definition to the dataset references.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "eval" / "datasets" / "policy_pulse_v1.jsonl"


def _dataset_referenced_docs() -> set[str]:
    refs: set[str] = set()
    for line in DATASET.read_text().splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        for ref in case.get("expected_evidence") or []:
            # Expectations are filenames or chunk ids; only collect ones with an extension.
            if "." in ref and "/" not in ref:
                refs.add(ref)
    return refs


def _seeded_filenames() -> set[str]:
    import importlib.util

    seed_path = ROOT / "scripts" / "seed_app_data.py"
    spec = importlib.util.spec_from_file_location("_seed_app_data", seed_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {name for name, _ in mod.demo_corpus()}


def test_eval_dataset_references_match_seeded_corpus() -> None:
    referenced = _dataset_referenced_docs()
    seeded = _seeded_filenames()
    # Every document the dataset expects to retrieve must exist in the corpus.
    missing = referenced - seeded
    assert not missing, f"dataset expects docs not in corpus: {sorted(missing)}"