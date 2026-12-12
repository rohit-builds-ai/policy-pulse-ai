# Product Requirements Document — Enterprise Knowledge Intelligence

## 1. Product summary
An evidence-first internal knowledge assistant that helps employees find reliable answers across approved company documents, with source citations and explicit abstention when evidence is missing.

## 2. Problem statement
Employees spend time searching fragmented policies, SOPs, manuals, and internal guides; keyword search often misses relevant passages and unsupported answers create operational risk.

## 3. Target users and personas
- **Employee / knowledge seeker:** needs a fast, trustworthy answer and a way to verify the source.
- **Knowledge administrator:** uploads, updates, organizes, and removes approved documents.
- **Evaluator / team lead:** reviews answer quality, retrieval misses, latency, and cost.

## 4. Primary user journey
1. Admin adds a PDF, DOCX, or TXT document.
2. System validates and extracts content, retaining document/page/section metadata.
3. System chunks content, generates embeddings, and indexes lexical and vector representations.
4. Employee asks a question.
5. System retrieves candidate passages using BM25 and dense retrieval, fuses rankings, optionally reranks.
6. LLM answers only from selected evidence and returns citations.
7. Employee opens cited source passage or sees a clear insufficient-evidence response.
8. Feedback is recorded for evaluation.

## 5. MVP scope
**Must have**
- PDF, DOCX, TXT ingestion with size/type limits.
- Extraction with source metadata and ingestion status.
- Configurable chunking with overlap.
- Dense retrieval in Qdrant and lexical BM25 retrieval.
- Hybrid fusion and optional reranking behind configuration.
- Grounded answer generation with citations and abstention.
- Document list, upload, delete, query, source inspection.
- Offline demo mode with synthetic sample docs and deterministic fixtures.
- Evaluation dataset and baseline comparison.
- Logs, health endpoint, Docker, tests, CI.

**Should have**
- Document versioning and re-indexing.
- Feedback capture and admin evaluation view.
- Provider abstraction with at least two documented provider configurations (only claim tested providers after testing).

**Out of scope for MVP**
- Enterprise SSO, complex multi-tenant permission inheritance, OCR for every scanned format, automatic policy interpretation, unrestricted web search, autonomous actions.

## 6. Functional requirements
- FR-01: Validate uploads by extension, MIME, size, and parseability.
- FR-02: Preserve source document ID and page/section metadata through chunks.
- FR-03: Make ingestion idempotent; re-upload/update must not silently duplicate chunks.
- FR-04: Support BM25 and vector retrieval, plus configurable hybrid fusion.
- FR-05: Return answer, citations, evidence snippets, and abstention status.
- FR-06: Do not answer when evidence is below a calibrated threshold.
- FR-07: Allow user to inspect source passage and document.
- FR-08: Support deletion of a document and its indexed chunks.
- FR-09: Provide a no-key demo mode.
- FR-10: Expose health/version endpoints and structured operational logs.

## 7. Non-functional requirements
- Reproducible local setup and Docker deployment.
- Typed API contracts and schema validation.
- Bounded upload size, query length, retrieval count, and model token budget.
- Graceful handling of unavailable vector DB, embedding provider, or LLM.
- No raw private document content in logs.
- Responsive and accessible UI.

## 8. Success metrics
Primary: retrieval Recall@5 on a hand-labeled fixed evaluation set.
Secondary: MRR, nDCG@10, citation precision, answer faithfulness, answer correctness, abstention precision/recall, p50/p95 latency, cost/query.
Do not set target values until a baseline is measured; state the target and rationale in `EVALUATION.md`.

## 9. Acceptance criteria
- A synthetic sample corpus can be indexed and queried without paid credentials.
- Each supported answer contains at least one valid source citation.
- Unsupported questions return an explicit insufficient-evidence response.
- Deleting a document removes its searchable chunks.
- `make test` and `make eval` run without paid credentials.
- Fresh-clone quickstart works and Docker build succeeds.
