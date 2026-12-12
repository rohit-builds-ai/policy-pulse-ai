# Policy Pulse AI — Product Brief

**One line:** Policy Pulse AI lets employees ask natural-language questions about approved HR documents and get a grounded answer with citations, or an explicit "we don't have that" when the corpus doesn't support one.

**Status:** Discovery complete (this document is the Phase 0 output). Implementation follows `IMPLEMENTATION_PLAN.md`.

---

## 1. Problem

Employees answer policy questions by asking an HR team, opening three or four documents, and guessing which version is current. Keyword search in a shared drive fails on paraphrases ("how long do I get when my parent is ill?" vs. "carer's leave"). The result is delayed answers, inconsistent practice across managers, and HR repeating the same explanations.

The cost is not a dramatic number anyone has measured — it is latency, inconsistency, and risk that an outdated or misread document gets treated as policy. That is exactly the kind of claim this product must not invent, so the brief treats "hours saved per month" as a measurement to run later, not a premise.

**Why this is not another PDF chatbot:** the product's differentiator is decision-grade behaviour — explicit abstention, page-level citations that open at the exact source, a corpus that a knowledge administrator controls, and an evaluation harness that proves retrieval and abstention work instead of assuming them.

## 2. Target users and personas

### 2.1 Employee / knowledge seeker — "Maya", joined 6 weeks ago
- **Job to be done:** find the authoritative answer to a day-to-day HR question in under a minute, without reading a 40-page handbook.
- **Pain:** doesn't know which document is authoritative; paraphrases differently from the document's wording; needs to see the source to trust the answer.
- **Success:** gets a direct answer plus a link to the exact page/sentence, or a clear statement that the corpus doesn't cover it with a pointer to who to ask.
- **Constraints:** no training on RAG internals; uses it between meetings; reads on a laptop.

### 2.2 HR knowledge administrator — "Daniel", runs the policy library
- **Job to be done:** upload the approved handbook, SOPs, and benefit summaries; keep them current; know what is indexed and what failed.
- **Pain:** re-uploads overwrite without explanation; broken PDFs silently produce nothing searchable; has no idea whether answers actually come from the documents.
- **Success:** sees per-document status (indexed / failed / needs attention), deletes a document and knows its chunks disappear, re-runs ingestion with confidence.
- **Constraints:** not an engineer; cares about auditability and not being blamed for a bad answer.

### 2.3 Evaluator / HR operations lead — "Priya", owns quality
- **Job to be done:** answer the question "is this assistant reliable enough for employees?" with evidence.
- **Pain:** vendor dashboards show satisfaction, not whether the system found the right passage or wrongly answered.
- **Success:** a fixed evaluation set with baseline comparison, per-case failures, latency, and abstention behaviour.
- **Constraints:** needs reproducible numbers and an honest list of failure modes.

## 3. User journeys

**J1 — First answer (employee).** Open the workspace → ask "How many weeks of parental leave do I get?" → see a short answer, a confidence/abstention indicator, and 2–3 citations → click a citation → the source panel scrolls to the exact passage and shows document, page, and section → optionally ask a follow-up.

**J2 — Unsupported question (employee).** Ask something the corpus doesn't cover (e.g. "What's the travel reimbursement cap for a client dinner in Lisbon?" when no travel policy is loaded) → the system states it cannot find supporting evidence, says what it did search, and suggests the correct owner/next step. No answer text is invented.

**J3 — Onboard the corpus (administrator).** Drag in the handbook, leave policy, and benefits guide → upload validation runs → extraction and chunking complete with per-document status → the assistant answers a smoke-test question correctly → a stale document is replaced and the old chunks are gone.

**J4 — Break a document (administrator).** Upload a scanned image-only PDF → extraction returns zero usable text → the document shows `failed_extraction` with the reason, is not indexed, and the UI tells the administrator what to fix.

**J5 — Prove quality (evaluator).** Open Evaluation → run the fixed 40-case suite across BM25, dense, hybrid, and hybrid+rerank → compare Recall@5, MRR, nDCG@10, abstention, and latency → open the worst failures → use the pattern to improve chunking or the corpus.

**J6 — Close the loop (employee).** Thumbs down an answer with a comment → feedback is attached to the query and citations and appears in the evaluation view for review.

## 4. MVP scope

### In
- Upload, validate, ingest, list, inspect, and delete PDF, DOCX, and TXT.
- Extraction with page and section metadata; chunk with overlap; idempotent re-ingest by content hash.
- BM25 lexical retrieval, dense retrieval, hybrid fusion (RRF), optional lexical rerank.
- Grounded answer with numbered citations to exact passages, page/section metadata, and explicit abstention.
- Offline demo mode: synthetic corpus, deterministic answers, no API keys.
- Evaluation CLI + UI with a fixed dataset and the four required configurations.
- Feedback capture; API + UI views for queries, documents, and evaluation results.
- Health/version endpoints, structured logs, Docker Compose, CI, tests, security checks.

### Explicitly out of scope (MVP)
- SSO/OAuth, multi-tenancy, permissions per document. One workspace with employee and admin accounts (ADR-018).
- OCR of scanned documents, video/audio, email, Slack, or other source integrations.
- Automatic policy interpretation, legal/medical/financial advice, or any action (form submission, ticket creation).
- Fine-tuning, custom model hosting, streaming token-by-token responses.
- Mobile native apps; enterprise audit log exports to external SIEM.

## 5. Functional requirements (normative)

| ID | Requirement |
|---|---|
| FR-01 | Validate uploads by extension, declared type, size, and parseability; reject and explain. |
| FR-02 | Preserve document ID, page, and section metadata through chunks to citations. |
| FR-03 | Ingestion is idempotent by content hash; re-ingesting identical bytes does not duplicate chunks. |
| FR-04 | Support BM25, dense, hybrid fusion, and optional reranking behind configuration. |
| FR-05 | Return answer, citations with evidence excerpts, and abstention status in one response. |
| FR-06 | Do not produce a grounded answer when evidence is below the calibrated threshold; abstain instead. |
| FR-07 | Let a user inspect the exact source passage and open the source document. |
| FR-08 | Deleting a document removes its chunks from every retrieval path and from citations. |
| FR-09 | Work without paid API credentials (demo mode). |
| FR-10 | Expose health/version endpoints and structured logs without document content. |
| FR-11 | Capture feedback (rating, optional comment, citation-level) for later evaluation. |
| FR-12 | Run a fixed evaluation set and report retrieval and abstention metrics per configuration. |

## 6. Non-functional requirements

- **Reproducible:** one command to run offline; pinned dependencies; fresh-clone verification recorded.
- **Bounded:** upload size (default 20 MB), query length (2,000 chars), retrieval counts, token budget, rate limits.
- **Resilient:** timeouts, bounded retries with backoff/jitter, clear failures when a provider or index is unavailable; never silently index partial content.
- **Observable:** structured JSON logs (no document text or secrets), health checks per dependency, latency and token/cost accounting where a provider is used.
- **Security:** treat uploads and retrieved text as untrusted; prompt-injection defence; no secrets in git; accounts with roles; deletion is real and verified.
- **Accessible:** WCAG AA contrast, keyboard operable primary workflows, visible focus, labels, `prefers-reduced-motion`, no colour-only status, responsive from 360 px.
- **Performance:** answer a query on the seeded corpus in well under a second locally; report measured p50/p95 rather than asserting targets.

## 7. Success metrics (measurement plan)

Primary: **Recall@5** on the fixed evaluation set, because a wrong answer almost always traces to a missed passage.
Secondary: MRR, nDCG@10, citation precision/coverage, answer key-fact coverage (heuristic, labelled), abstention precision/recall, p50/p95 latency, cost per query where a paid provider is used.
Targets are set **after** the first baseline run and recorded in `EVALUATION.md` with rationale — no target is invented now.

## 8. Acceptance criteria (release gate)

1. The seeded corpus indexes and answers without credentials.
2. Every answered query returns at least one citation whose chunk exists and belongs to the cited document.
3. A pre-written unsupported question abstains and contains no answer content.
4. Deleting a document removes its chunks from search (verified by a query that would otherwise match).
5. `make test` and `make eval` run without API keys and produce a results file.
6. Docker Compose starts backend + database + vector store + frontend, and the main workflow works through the UI.
7. Unit, integration, API/contract, security, and RAG regression tests pass; skips are listed with reasons.
8. README reflects only implemented behaviour, with real screenshots and real measured numbers.

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Demo answers look too clever / are mistaken for a production LLM | Clearly label demo mode and the extractive generator; show the retrieval path and scores. |
| Hybrid only appears to win because the corpus is easy | Fixed, sized dataset with unanswerable cases; report per-category results and failure analysis. |
| Scanned PDFs fail silently | Extraction quality gate before indexing; explicit `failed_extraction` state. |
| Evaluation results get over-read (40 cases, synthetic corpus) | Publish sample size, provenance, limitations, and confidence caveats everywhere metrics appear. |
| Scope creep into SSO/integrations | Non-goals are explicit and in the README; new work goes to the roadmap, not the MVP. |