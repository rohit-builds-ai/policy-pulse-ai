# Status

**Version 0.2.0, 2026-12-10.** Works end to end for one company on one server. Not hosted, and not yet used with real policies or real employees.

## Verified

Run on Windows 11 with Python 3.11, Node 24 and Docker Desktop.

| Check | Result |
|---|---|
| `python -m pytest tests` | 349 passed, 0 failed, 2 skipped without PostgreSQL (351 tests, 2026-12-17). Those two passed against PostgreSQL 16 before suggested questions began following the policies |
| `python -m ruff check app tests scripts`, `python -m mypy app` | Clean |
| `npm ci`, `npm run lint`, `npm run typecheck` (in `web`) | Clean |
| `npx playwright test` with installed Chrome | 21 passed, including axe WCAG A/AA in both themes. Screenshots are captured in a separate run |
| Landing page (2026-12-16) | `next build` keeps `/` partly prerendered; server HTML has one H1 and four JSON-LD blocks; axe finds no WCAG A/AA violations in either theme; no sideways scroll at 390 and 1440 px |
| `docker compose up --build --wait`, in a separate project | All services started. Checked: setup code, cited answer, published answer, 15 MB upload, API restart, answering with Qdrant stopped, and starting a Google sign-in |
| `pip-audit`, `npm audit` | No known vulnerabilities |
| Gitleaks on the files | No leaks, with the allowlist in `.gitleaks.toml` |
| Evaluation and benchmark | Results in [EVALUATION.md](EVALUATION.md) |

## Not done

- **The setup assistant has only read fictional policies.** How often it finds the right company name and contact in real ones is not evaluated yet.
- **No AI model was tested live.** Groq, OpenAI-compatible models, Neon and Qdrant Cloud are covered by mocks or local equivalents only.
- **Google sign-in was tried once with Google itself, on 2026-12-11:** creating a workspace on this computer. Signing in again, joining through an invitation and access by domain were tested only against a stand-in that signs real tokens.
- **Not hosted.** HTTPS, a domain and backups have not been set up or tried.
- **CI on GitHub:** the first run, on 2026-12-12, failed one security test on Linux. An uploaded name such as `..\..\win.ini.txt` kept its backslashes, because Linux does not treat them as folders. Files were never written outside the data folder; only the shown name was affected. Fixed, with tests. The second run passed every job: backend, web, security and Docker build. See the [Actions page](https://github.com/rohit-builds-ai/policy-pulse-ai/actions).
- **No screen reader testing.** Accessibility was checked with axe and keyboard tests.
- **No load testing** with many people at once, and no outside security review.
- **`make` targets were not run.** The commands they call were run directly.
- **No demo video.** The plan is in [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Not implemented

Microsoft sign-in, SAML, email, permissions per document, audit trail, OCR, several companies in one installation, and HR system integrations. [ROADMAP.md](ROADMAP.md) has the order.

## Differences from the specification

[docs/SPEC.md](docs/SPEC.md) is the original target. These parts were changed or not implemented:

| Specified | Built |
|---|---|
| Demo mode without a token | Accounts with roles (ADR-018) |
| One 40-question set with dev and test splits | Two 24-question sets, no splits |
| `reprocess`, `/metrics`, `/eval/datasets` endpoints | Not implemented. Replace the document to reprocess it |
| Document page with an ingestion timeline | A reader with the full text |
| Source drawer shows score and search method | Not shown |
| Follow-up suggestions; feedback on a single citation | Not implemented. Feedback is per answer |
| Sidebar collapses to icons at 1024 px | Becomes a drawer on small screens |
| Reranking off by default | On (ADR-013) |
| `out_of_scope` as a separate reason | Reported as `insufficient_evidence` |
