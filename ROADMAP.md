# Roadmap

## Milestone 1 — Product and design foundation
- [x] Confirm personas, workflow, MVP, and acceptance criteria.
- [x] Inspect design references and record findings.
- [x] Finalize screen inventory and architecture.

## Milestone 2 — Ingestion and retrieval
- [x] Document validation and extraction.
- [x] Chunking with metadata.
- [x] BM25 baseline.
- [x] Qdrant dense retrieval.
- [x] Hybrid fusion and evaluation.

## Milestone 3 — Grounded answers
- [x] Citation-aware generation.
- [x] Abstention and prompt-injection defenses.
- [x] Source inspection UI.

## Milestone 4 — Production quality
- [x] API and UI tests, Docker. CI is written but has not run yet.
- [x] Observability and cost/latency measurements.
- [x] Security review and fresh-clone verification.

## Milestone 5 — Portfolio release
- [x] Real screenshots.
- [ ] Demo recording. The plan is in `docs/DEMO_SCRIPT.md`.
- [x] Actual evaluation results and failure analysis.
- [x] README, release notes, interview walkthrough.

## Milestone 6 — A product a company can use
- [x] Accounts, roles, invitations and Google sign-in.
- [x] Questions go to HR, and replies can be published.
- [x] Overview of what people ask and what the policies miss.
- [x] Policy library with review dates.
- [x] One-command install that publishes only the web app.

## Next (planned, not implemented)
**Before a pilot**
1. Connect an AI model and semantic embeddings, and measure them.
2. Have HR staff write an independent question set.
3. Host it with HTTPS and tested backups.
4. Email for invitations, password resets and replies.

**Before selling it**
1. Single sign-on with Microsoft, and SAML if customers ask.
2. Audit trail of admin actions.
3. Permissions per document, applied before search.
4. Retention for questions sent to HR, and deletion of a person's data on request.
5. Outside security review.

**Later**
- Slack and Microsoft Teams, OCR, versioned database migrations, a background queue for large uploads.
