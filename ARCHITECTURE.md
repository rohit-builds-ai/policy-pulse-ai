# Architecture — Enterprise Knowledge Intelligence (Policy Pulse AI)

**Status:** describes the system as built on 2026-12-10. Reasons for each choice are in `DECISIONS.md`.

## 1. Goal and constraints

Provide a local, reproducible, evidence-first HR policy assistant: upload → extract → chunk → index → ask → cited answer or abstention. It must run **without paid credentials** (demo mode) and must be able to swap in real embedding/generation providers. Reliability of evidence matters more than conversational flair.

Constraints from the kit:
- Next.js + TypeScript + Tailwind frontend; Python + FastAPI + Pydantic backend.
- Neon PostgreSQL for relational data, Qdrant for vectors, BM25 for lexical — **complementary**, not interchangeable.
- No framework-level agent orchestration; an explicit, testable pipeline.
- No secrets in the repo; no raw document content in logs; treat all content as untrusted.

## 2. System context

```mermaid
flowchart TB
  B[Browser] -- "one origin, session cookie" --> W[Next.js web server]
  W -- "/api/*" --> G[FastAPI: session, role, rate limit]
  G --> ACC[Accounts]
  G --> K[Knowledge: inbox, published answers, overview]
  G --> I[Ingestion]
  G --> R[Questions]
  K -- publish --> I
  I --> BM[BM25 index, in memory]
  I --> Q[(Qdrant)]
  R --> BM
  R --> Q
  R --> A[Answer and citation check]
  A -. optional .-> M[AI model provider]
  ACC --> P[(PostgreSQL or SQLite)]
  K --> P
  I --> P
  R --> P
  I --> F[(Uploaded files)]
```

## 3. Component responsibilities

**Web (Next.js App Router, TypeScript, Tailwind)**
- A client-rendered app served by Next.js. `next.config.ts` passes `/api` to the API, so the browser talks to one origin and holds no token (ADR-019).
- All API access goes through one typed client, `web/src/lib/api.ts`.
- Hand-built components on native elements, following `DESIGN_SYSTEM.md`. No component library.

**API (FastAPI)**
- `api/main.py` authenticates every request before routing. Routers are split into public, signed-in and admin.
- `workspace/accounts.py` holds people, sessions and one-time links. `workspace/knowledge.py` holds questions to HR, published answers and the overview.
- `workspace/google.py` verifies who someone is with Google. `accounts.py` decides whether they may come in (ADR-025).
- `workspace/assistant.py` is the setup assistant (ADR-024). The page calls `step` until the assistant needs someone, and progress is stored, so setup survives a reload.
- `workspace/suggestions.py` picks the Ask page's suggested questions again after any document change, in the background (ADR-026).
- An upload is processed before the response returns, in a worker thread, with one write at a time. There is no background queue.

**Ingestion pipeline (explicit steps, each observable)**
1. **Validate:** extension allowlist (pdf, docx, txt), magic-byte/sniff check, size limit (`MAX_UPLOAD_MB`), parseability, and a content-type→extractor mapping. Reject with a machine-readable code and human message.
2. **Extract:** PDF → page text via `pypdf` (per page); DOCX → paragraphs and simple tables via `python-docx`; TXT → decoded text (UTF-8/UTF-8-SIG with fallback, detected heuristically). Produce blocks with page/section attribution.
3. **Quality gate:** minimum extractable characters/words; if below threshold, fail with `extraction_too_little_text` (typical of scans) and do not index.
4. **Chunk:** one passage per section, split further with overlap when a section is long (ADR-020); preserve `doc_id`, `page`, `section`, `chunk_index`, `content_hash`, `token_estimate`. Stable chunk IDs derived from content hash + ordinal so re-ingest is deterministic.
5. **Embed:** pluggable embedding adapter; offline mode uses deterministic hashed TF-IDF vectors (documented, not claimed to be semantic quality). Real mode uses a configurable provider with batching and retries.
6. **Index:** upsert vectors into Qdrant with payload (doc_id, page, section, chunk index, token estimate, source filename); upsert rows into the document chunk table (authoritative for citations and deletion); rebuild the in-memory BM25 index from the chunk table, also at every start.
7. **Complete:** set document status `indexed`, store counts, timings, extractor version, and a summary that excludes full text.

**Retrieval**
- **BM25:** standard BM25 (k1≈1.5, b≈0.75) over tokenized chunks; ranking by score; candidates = top-k (e.g. 20).
- **Dense:** cosine similarity over normalized embeddings; top-k (20). Superseded documents are left out of both searches.
- **Everyday words:** a short list adds policy words for what people say, such as "annual" for "PTO" (ADR-021).
- **Fusion:** Reciprocal Rank Fusion (RRF, k=60) on the two ranked lists, with optional weights. Scores are returned for diagnostics; the fused order is what matters.
- **Rerank:** on by default. Reorders the fused candidates by word overlap with the question. No cross-encoder is included.
- **Outage:** if vector search fails, the query continues with BM25 and reports `degraded: true`.
- **Evidence selection:** take the top passages that pass a minimum score and a per-document cap; enforce a total context budget (chars/tokens).

**Answering**
- **Language model (optional):** receives only the selected passages and the question, and must cite `[n]` markers. Text after the last citation is dropped.
- **Offline deterministic generator:** extracts the most relevant sentence(s) per citation and composes a short answer; clearly labelled as demo mode; never claims to be an LLM. This makes the demo fully reproducible.
- **Abstention policy:** if no passage passes the score floor, or the best passage's similarity/BM25 combination is below the configured threshold, or the answer would need unsupported content, return `abstained: true` with `reason` (`no_results`, `insufficient_evidence`, `generation_rejected`, or an `llm_*` provider error) and the query's retrieval diagnostics. No answer text is fabricated.
- **Prompt injection:** passages matching known instruction patterns are removed before answering (ADR-011). Every citation is checked against the passages supplied. Documents that match are flagged in the library.

**Data (PostgreSQL — SQLite-compatible schema for local, Postgres in Docker)**
- `documents`: id, filename, content_type, size_bytes, sha256, page_count, chunk_count, status, error_code, error_message, extractor_version, timestamps, title, review date, source (upload, sample or HR answer), deleted_at.
- `chunks`: id, document_id, chunk_index, page, section, content, token_estimate, char_start/char_end, embedding_model, created_at. Unique(document_id, chunk_index).
- `queries`: id, question, answer, abstained, reason, retrieved JSONB/JSON, latency_ms, created_at, mode.
- `citations`: query_id, chunk_id, position, score, excerpt.
- `feedback`: id, query_id, rating, comment, created_at.
- `workspace`, `users`, `user_sessions`: the company, its people and hashed session tokens.
- `hr_requests`: questions sent to HR, with the sender and the reply.
- `eval_runs`, `eval_case_results`: dataset version, configuration, metrics JSON, per-case rows.
- Retention: `RETENTION_DAYS` deletes questions and feedback after 30 days by default. Questions sent to HR are kept. Documents are deleted on request, including their vectors.

**File storage:** uploads live outside the web root in a data directory (`DATA_DIR/uploads`), named by UUID; originals are served only through an authorised route. No execution, no public static serving.

**Cache:** vectors from a remote embedding model are kept in memory by passage text, so an upload embeds only new passages. The cache is lost on restart. Answers are not cached.

## 4. API contract (summary; OpenAPI at `/openapi.json` on the API port)

All paths start with `/api`.

| Access | Routes |
|---|---|
| Public | `GET /workspace`, `POST /setup`, `POST /sign-in`, `POST /links/check`, `POST /links/accept`, `POST /google/start`, `GET /google/callback` |
| Signed in: self | `GET /me`, `POST /sign-out` |
| Signed in: questions | `POST` and `GET /queries`, `GET` and `DELETE /queries/{id}`, `POST /feedback`, `POST` and `GET /requests`, `POST /requests/seen` |
| Signed in: policies | `GET /documents`, `GET /documents/{id}`, `GET /documents/{id}/file`, `GET /chunks/{id}` |
| Admin: people and settings | `PUT /workspace`, `GET` and `POST /people`, `PATCH /people/{id}`, `POST /people/{id}/link`, `GET /stats` |
| Admin: documents | `POST /documents`, `PATCH` and `DELETE /documents/{id}`, `DELETE /samples` |
| Admin: knowledge | `GET /inbox`, `POST /inbox/{id}/reply`, `POST /answers`, `POST /gaps/dismiss`, `GET /insights` |
| Admin who started setup | `GET /assistant`, `PUT /assistant/status`, and `POST /assistant/` with `step`, `samples`, `plan`, `answer`, `invite`, `message` or `skip` |
| Admin: evaluation | `POST` and `GET /eval/runs`, `GET /eval/runs/{id}`, `GET /eval/runs/{id}/cases` |

`/health` and `/version` are public on the API port, which Docker doesn't publish. Someone else's question returns 404. A model provider failure returns 200 with `abstained: true`.

**Error model:** `{ "error": { "code": "string", "message": "human readable" } }` with standard status codes. Never expose stack traces or provider keys.

**Auth:** a session cookie for people, or `Authorization: Bearer <token>` for scripts, which have admin rights. 401 without either and 403 for the wrong role. See ADR-018.

## 5. Configuration (all via environment, no secrets in code)

- `APP_ENV`, `DEMO_MODE`, `SETUP_CODE`, `COOKIE_SECURE`, `PUBLIC_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_SIGNUP_DOMAIN`, `ACCESS_TOKEN`, `API_KEYS`
- `API_URL`, `MAX_UPLOAD_MB` (also read when the web app is built)
- `DATABASE_URL` (SQLite default; Postgres in Compose)
- `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION`, `LOCAL_VECTOR_FALLBACK`
- `LLM_PROVIDER` (`mock` | `groq` | `openai-compatible`), `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TIMEOUT_S`, `LLM_MAX_RETRIES`
- `EMBEDDING_PROVIDER` (`offline` | `openai`), `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `EMBEDDING_API_KEY`
- `MAX_UPLOAD_MB`, `MAX_QUERY_CHARS`, `TOP_K`, `CANDIDATE_K`, `RRF_K`, `RERANK_ENABLED`, `MIN_ANSWER_OVERLAP`, `MIN_ANSWER_TERMS`, `CHUNK_SIZE`, `CHUNK_OVERLAP`
- `RETENTION_DAYS`, `LOG_LEVEL`, `RATE_LIMIT_PER_MINUTE`
- `EVAL_DATASET_PATH`

`.env.example` lists the variables most people need, with safe values; `app/policy_ai/core/config.py` has them all. `.env` is gitignored.

## 6. Observability and reliability

- JSON log lines with ids, counts and error types. No document text, answers or keys.
- `/health` reports the database, vector store and configured providers. `/health/live` is a plain liveness check.
- Calls to model providers have a timeout and a bounded number of retries, with backoff and jitter.
- `/api/stats` gives p50 and p95 answer time over the last 500 questions. There is no metrics endpoint, tracing or circuit breaker.

## 7. Deployment

- **Docker Compose:** `api`, `web`, `db` (PostgreSQL 16) and `qdrant`. Only the web port is published. Neither app container runs as root.
- **Local:** SQLite and in-memory vectors, with no other services.
- **Hosted:** not done. See "Before real use" in `SECURITY.md`.

## 8. Tests

See `TESTING.md`.

## 9. Deliberate non-optimisations (documented)

- No streaming tokens (MVP returns a complete answer; simpler and testable). 
- No distributed task queue (ingestion is synchronous and short; bounded by size limits).
- One company per installation, so there is no tenant isolation to get wrong.
- No cross-encoder reranker by default (optional, clearly labelled; the offline rerank is lexical to keep the demo deterministic).

## 10. Fresh-setup contract

`docker compose up --build` → wait for healthy → open the web URL → sign up and let the assistant load the sample policies → ask a question → the citation opens → ask something that isn't covered → send it to HR. Without Docker, follow the README.
