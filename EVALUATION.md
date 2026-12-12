# Evaluation

Last run: 2026-12-10, offline, from a clean temporary store. Raw output, including every question and answer: [latest.json](eval/results/latest.json), [near_miss.json](eval/results/near_miss.json).

```bash
python scripts/run_eval.py
python scripts/run_eval.py --dataset eval/datasets/near_miss_v1.jsonl --out eval/results/near_miss.json
```

`make eval` runs both. Quality numbers repeat exactly; latency varies. Admins can run the main set from **Settings**. It uses its own copy of the fictional documents, so it never touches company data and says nothing about your own policies.

## What is measured

Each question goes through the same search and answer code that users reach, once per search method.

| Metric | Meaning |
|---|---|
| Correct answers | Of answerable questions: answered, with every expected fact, citing an expected document |
| Citation precision | Share of citations that point to an expected document |
| Abstention recall | Share of unanswerable questions that were declined |
| Abstention precision | Share of declined questions that really were unanswerable |
| Recall@5, MRR, nDCG@10 | How high the expected **documents** rank |
| p50, p95 | Time to search and answer, in process, without HTTP |

## Results

### Main set: `policy_pulse_v1` (16 answerable, 8 not)

| Method | Correct | Citation P | Abst. P | Abst. R | Recall@5 | MRR | nDCG@10 | p50 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25` (baseline) | 0.938 | 0.938 | 1.000 | 1.000 | 1.000 | 0.896 | 0.923 | 0.6 ms | 0.8 ms |
| `dense` | 0.938 | 0.938 | 1.000 | 1.000 | 0.875 | 0.844 | 0.852 | 1.1 ms | 1.3 ms |
| `hybrid` | 0.938 | 0.938 | 1.000 | 1.000 | 0.938 | 0.844 | 0.868 | 1.2 ms | 1.4 ms |
| `hybrid_rerank` (default) | 0.938 | 0.938 | 1.000 | 1.000 | 1.000 | 0.969 | 0.977 | 1.6 ms | 1.7 ms |

No model is called, so there is no cost per question.

### Near-miss set: `near_miss_v1` (12 answerable, 12 not)

The unanswerable questions closely resemble real policy text. All four methods answered 12 of 12 correctly and declined 12 of 12. Citation precision is 1.000 for `bm25` and 0.958 for the others.

### How much to read into this

- **These are not independent results.** The synonym list and the splitting into sections were developed with both sets in view. The sets guard against regressions; they don't predict performance on real questions.
- **The sets are small.** With 15 of 16 correct, the 95% interval is about 0.72 to 0.99 (Wilson).
- **The methods tie on correct answers.** `hybrid_rerank` leads only on ranking.
- **Don't compare ranking scores with version 0.1.** They counted passages then and count documents now, because splitting by section changed the number of passages.

## A less friendly check

To see past the tuned sets, 15 questions were put to the sample policies in casual wording. This was informal: one person wrote and judged them, and the app was not changed afterwards.

| Outcome | Count |
|---|---:|
| Answered correctly | 5 |
| Answered off topic ("when do we get paid" returned reimbursement and stipend rules) | 1 |
| Declined | 9 |

At least 4 of the 9 declined questions are covered by the policies: bereavement leave asked as "my dad died", password rules, using your own laptop, and claiming expenses.

The default answerer matches words, not meaning. An AI model and semantic embeddings are the likely fix, and they need to be measured. Until then, declined questions go to HR, whose published answers fill the gaps.

## Failures

| Question | Methods | What happens | Cause |
|---|---|---|---|
| `carers-leave-days` | all | Marked wrong | Label error: the set expects `handbook.txt`, but the rule is in `leave_policy.pdf`. The set is frozen, so it still counts as a failure. |

`handbook-attendance` lists no required facts, so it would pass with a weak answer.

## Dataset card

| | `policy_pulse_v1` | `near_miss_v1` |
|---|---|---|
| Size | 24 (16 answerable, 8 not) | 24 (12 answerable, 12 not) |
| Purpose | Compare search methods | Test declining when wording is close |
| Source | Written by hand for the fictional documents | Same |
| Splits | None | None |
| Personal data | None | None |
| License | MIT, with the repo | MIT, with the repo |

Known bias: the questions were written by people who had read the documents, so they share vocabulary with them. That favours keyword search.

## Speed at a larger size

`python scripts/benchmark.py` on Windows, Python 3.11, SQLite and in-memory vectors, with 100 questions over 10 generated documents (2,000 passages): p50 13 ms, p95 16 ms. Adding a document took 0.2 s at first and 2.2 s by the tenth, because the indexes are rebuilt each time. Output: [benchmark.json](eval/results/benchmark.json).

## Not evaluated yet

- A semantic embedding model, or answers written by an AI model, including their cost.
- Real policy documents or real employee questions.
- Whether model-written text is faithful to the passages it cites.

## Regression gate

`tests/integration/test_eval_regression.py` runs with the normal tests and fails if quality drops on either set.
