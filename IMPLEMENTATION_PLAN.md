# Implementation Plan & Task Checklist

**Project:** Policy Pulse AI 
**Companion docs:** `docs/PRODUCT_BRIEF.md` (problem/personas/journeys), `docs/DESIGN_RESEARCH.md` (reference findings), `ARCHITECTURE.md`, `DECISIONS.md`, `STATUS.md`.

**Status:** this is the original plan, with boxes ticked for what was delivered. Where the build differs from the plan, `STATUS.md` says how.

---

## 1. Discovery outcomes (Phase 0) — complete

- [x] Read the full instruction kit: `AGENTS.md`, `PRD.md`, `ARCHITECTURE.md`, `DESIGN_SYSTEM.md`, `DESIGN_INSPIRATION.md`, `SECURITY.md`, `TESTING.md`, `EVALUATION.md`, `ROADMAP.md`, `DECISIONS.md`, `STATUS.md`, `RUNBOOK.md`, `README.md`, `docs/PRODUCT_BRIEF.md`, `reference/AI_PROJECT_CHECKLIST.md`.
- [x] Confirmed repository state: documentation scaffold only, no application code, no git repository, no lockfiles.
- [x] Confirmed environment: Node 24.11, npm 11.6.1, Python 3.11.15, uv, Docker Desktop 28.3.2 + Compose v2.38.2 (running).
- [x] Confirmed real dependency availability and installed the ones needed for local dev/tests: `pypdf`, `python-docx`, `rank-bm25`, `pytest`, `pytest-asyncio`, `httpx`.
- [x] Problem statement, personas (Maya/Daniel/Priya), six user journeys, MVP in/out scope, normative FR table, non-functional requirements, success metrics, risks — in `docs/PRODUCT_BRIEF.md`.
- [x] Design research on all three references, with what was adopted/adapted/rejected — in `docs/DESIGN_RESEARCH.md` (and summarised in `DESIGN_INSPIRATION.md`).
- [x] Screen inventory and acceptance gates below.

**Open decisions taken with documented defaults (no blocking question to the user):**
1. **Storage:** SQLite (WAL) for relational data by default with a SQLAlchemy-compatible path to PostgreSQL (`DATABASE_URL`); Docker Compose provides Postgres 16 when `DATABASE_URL` points there. Rationale: the PRD names Neon PostgreSQL, but Neon requires an account/credential that the offline demo cannot assume. Postgres is a first-class Compose target, not a hack; the SQL used stays portable (no SQLite-only SQL in domain logic).
2. **Vector index:** Qdrant in Docker by default; an embedded local mode (`QdrantLocal`/file-based or in-process fallback) for zero-service runs. If Qdrant is unreachable at startup, the app must report it and fall back to a documented local index — not silently search without vectors.
3. **Generation:** deterministic offline generator for demo; pluggable provider interface for real models. Demo answers are extractive, labelled, and never presented as LLM output.
4. **Auth:** a shared `ACCESS_TOKEN`, required in demo mode too (changed from the original plan, see ADR-009; replaced by accounts in 0.2, see ADR-018). No full SSO in MVP (explicit non-goal).
5. **Embedding:** deterministic hashed TF-IDF vectors for offline mode; a pluggable embedding interface for real models (documented, tested with a stub). No paid keys required.

---

## 2. Milestone plan and checklist

### Milestone 1 — Foundation, design, and contract (no product behaviour yet)
- [x] Inspect repo, kit, environment, design references
- [x] Product brief, personas, journeys, FR/NFR, MVP, risks
- [x] Architecture: component boundaries, data model, API contract, error model, provider abstraction, deployment
- [x] `DECISIONS.md` ADR-004…ADR-009 (storage, retrieval backend, demo generation, auth, chunking, evaluation dataset)
- [x] Design tokens + component inventory; screen inventory; responsive/accessibility rules
- [x] Repo scaffolding: `pyproject.toml`, `package.json`, `tsconfig`, Tailwind config, lint/format/type-check, `Makefile`
- [ ] `docs/API.md`: not written. The API serves its reference at `/docs`.
- [x] Skeleton app boots; health/version endpoints return 200
- **Done when:** `make run` (backend + web) boots, `/health` and `/version` respond, `make lint/typecheck/test` pass on the skeleton.

### Milestone 2 — Ingestion vertical slice (document → searchable chunks)
- [x] Document model + upload validation (extension, MIME sniffing, size, page/word limits, hash)
- [x] Extractors: PDF (page text), DOCX (paragraphs + tables), TXT (encoding detection)
- [x] Extraction quality gate: minimum text/word threshold; explicit `failed_extraction` reason
- [x] Chunker: token/character-aware, overlap, heading/section attribution, stable chunk IDs
- [x] Embeddings (offline deterministic) + vector store adapter; BM25 index
- [x] Ingestion job state machine: `received → validated → extracted → chunked → embedded → indexed → indexed` / `failed_*`; progress and counts
- [x] Document list/detail/status UI, upload with validation errors, delete with verification
- [x] Idempotency test: re-ingest same bytes → no duplicate chunks; replace → old chunks removed
- [x] Tests: extractor round-trips (fixture PDF/DOCX/TXT), chunk invariants (overlap, IDs, metadata), validation rejects (bad type, oversize, empty, corrupt), deletion removes chunks
- **Done when:** seed corpus ingests via API and CLI; answers can be retrieved; status transitions are testable and covered.

### Milestone 3 — Retrieval and grounded answers
- [x] BM25 retriever (rank_bm25 or equivalent, deterministic, tunable k1/b)
- [x] Dense retriever over the vector store with payload filters
- [x] Hybrid: score normalisation + Reciprocal Rank Fusion, configurable weights/k; ablations supported
- [x] Optional rerank: cross-encoder when enabled and available; otherwise lexical feature rerank (clearly labelled)
- [x] Retrieval diagnostics returned per query (candidate counts, fusion method, top scores, timings)
- [x] Answer generation: extractive evidence-first generator for demo; provider interface for real LLM; prompt version constant
- [x] Citation engine: map answer spans to chunk IDs and document/page metadata; validate every citation exists
- [x] Abstention: threshold + no-evidence + injection/tofu guards; explicit "insufficient evidence" payload with what was searched
- [x] Prompt-injection defence: delimit evidence, strip instruction-like control text from rendering, never follow retrieved instructions, output schema validation
- [x] Feedback endpoint (rating, comment, optional citation index)
- [x] Query/answer API + workspace UI: composer, answer, citations, source inspector (opens passage, document page link where available), follow-ups, feedback, loading/empty/error/partial states
- **Done when:** seeded Q&A works offline with valid citations; an unsupported question abstains; a prompt-injection document cannot change the answer; deletion removes evidence.

### Milestone 4 — Evaluation and evidence
- [x] Fixed evaluation dataset (JSONL) with provenance, split, answerable/unanswerable, expected evidence IDs, key facts
- [x] Evaluation runner: configurations = bm25, dense, hybrid, hybrid+rerank; metrics Recall@5, MRR, nDCG@10, citation precision/coverage, abstention precision/recall, p50/p95 latency, cost estimate
- [x] Results written to `eval/results/*.json` + a summary table; `--ci` smoke subset
- [x] Error analysis: at least 5 real failures from the actual run, with causes and fixes
- [x] Evaluation screen in the UI: config comparison, per-case detail, latency/cost, explicit "not evaluated" state before a run
- **Done when:** `make eval` reproduces the committed results without keys; UI matches the results file; no fabricated numbers.

### Milestone 5 — Production quality, security, delivery
- [x] API/contract tests (schemas, status codes, errors, auth boundaries), rate limits, request size limits
- [x] Security: upload hardening, path safety, secret handling, logging redaction, dependency/secret scanning config, threat model + residual risks
- [x] Structured logging, health checks per dependency, timeouts/retries, graceful provider failure
- [x] Docker + Compose (backend, web, Postgres, Qdrant, seed), Dockerfiles, healthchecks, `.env.example` complete
- [x] GitHub Actions: lint, typecheck, unit/integration/API tests, security scan, Docker build
- [x] Accessibility pass: keyboard-only primary journey, focus states, labels, contrast, reduced motion, 360 px layout; automated checks where possible
- [x] E2E browser test of upload → ask → cite → abstain → delete
- [x] Fresh-clone verification; real screenshots (app working) + short demo capture plan/script
- [x] README (recruiter-grade), runbook, release notes, `STATUS.md` final, `ROADMAP.md` updated
- **Done when:** every acceptance criterion in `docs/PRODUCT_BRIEF.md` §8 is demonstrably true and the commands are recorded.

---

## 3. Screen inventory

1. **Workspace / Ask** — conversation thread for the current question set; composer; answer card with citations; source inspector drawer; follow-up suggestions; feedback; retrieval diagnostics (advanced).
2. **Documents** — library with filters (status, type, updated), upload dropzone with validation feedback, row actions (open, reindex, delete), status badges, pagination/virtualised list.
3. **Document detail** — metadata (id, type, size, pages, checksum, uploaded at), ingestion timeline, chunk count, sample passages, actions (reprocess, delete, download original).
4. **Source inspector** — full passage with document/page/section, surrounding context, link to original (file route, same-origin), relevance score, which retriever/position.
5. **Evaluation** — dataset summary, configuration comparison table, metric cards, latency/cost, per-case table with expected vs retrieved evidence, filters, failure detail, "run evaluation" with progress, explicit not-evaluated state.
6. **Settings / provider status** — mode (demo/real), embedding and answer provider status, index statistics, retention/deletion policy summary, connectivity checks, environment information, data operations (clear index, reset demo data) with confirmation.
7. **Global states** — loading skeletons, empty library/empty corpus guidance, error with retry, partial failure banner, offline banner, permission/denied, rate-limited, not-found.
8. **Navigation** — left sidebar (Workspace, Documents, Evaluation, Settings), top bar (mode indicator, workspace identity, command palette entry, theme), mobile bottom/left drawer.

## 4. Primary UX flows (acceptance-relevant)

- **Ask:** Enter submits; answer appears with skeleton → answer + citations; citations are buttons; source inspector opens; keyboard: `?` shortcut help, Esc closes inspector.
- **Upload:** drag/drop or browse; client pre-checks type/size; server validates; progress states; success/failure with reason; library refreshes.
- **Delete:** confirmation dialog (focus trap, Esc cancels, default focus on cancel) → delete → verification that retrieval no longer returns the document → toast.
- **Evaluate:** run with config selection; progress; results render from the run; failures expand; export results.
- **Accessibility:** every icon control has a label; status never colour-only; focus visible; reduced motion honoured; no horizontal overflow ≥360 px.

## 5. Definition of done (per milestone)

Acceptance criteria met + relevant tests pass + `STATUS.md` updated + no silent partial results + user-facing errors explain what happened and what to do next.
