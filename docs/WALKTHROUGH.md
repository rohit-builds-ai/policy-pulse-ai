# Project walkthrough

Notes for explaining the project in an interview.

## In 30 seconds
Policy Pulse answers HR policy questions from a company's own documents. Every answer shows the passage it came from. Questions the documents don't cover go to HR, whose replies can be published for everyone. It runs offline, and its search and answers are measured on fixed question sets.

## The problem
A policy assistant has two ways to fail. Declining too often is annoying. Stating the wrong rule can cost someone their leave or pay. The design accepts more of the first to avoid the second.

## How a question is answered
1. Keyword search (BM25) and vector search each rank passages.
2. Reciprocal rank fusion combines the rankings, and a reranker reorders them.
3. Passages that contain instructions for an AI are removed.
4. The answerer picks a sentence, or declines if a key word of the question, or a known synonym, has no support.
5. Every citation is checked against the passage before the answer is returned.
6. A declined question can be sent to HR. A published reply becomes a document and is searched like any other.

## Four things worth discussing

**Good scores, weaker reality.** The fixed sets score 15 of 16 and 12 of 12, but the app was tuned with them in view. With 15 casually worded questions it answered only 6. That is the case for an AI model and for questions written by someone else.

**A perfect score that meant nothing.** Evaluation reported 100% accuracy for every method because it never looked at the delivered answer. Scoring the real path gave 75% to 94% and exposed actual failures.

**Near misses.** The app declined absurd questions but answered plausible ones wrongly, such as giving the rule for another kind of leave. A second question set measured it: half were wrongly answered. Requiring every key word in the evidence fixed all 12, at the cost of one question it used to answer, which synonyms later recovered. The set was written after the problem was found, so it shows the fix works there, not in general.

**A benchmark that changed the code.** At 2,000 passages the in-memory search took 1.6 s (p95). Profiling pointed to one Python loop. NumPy brought it to 28 ms with identical scores. It now measures 16 ms.

## Likely questions

**Why not just use a language model?** You can connect one. The default quotes text because it is repeatable, free and easy to check, which makes it a good baseline.

**Is hybrid search better here?** Not for answers, on this data: every method gets the same number right. With reranking it ties BM25 on Recall@5 and leads on MRR. The built-in vectors are word-based, so a semantic model is the real test, and that hasn't been run.

**What breaks first at scale?** Adding documents. Indexes are rebuilt on each change, so the tenth 200-passage document took 2.2 s. Incremental indexing and a job queue come next.

**What would production need?** A measured AI model, hosting with HTTPS and backups, email, single sign-on, an audit trail, per-document permissions, and questions written by HR staff. The order is in the [roadmap](../ROADMAP.md).
