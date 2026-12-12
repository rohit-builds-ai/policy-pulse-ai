# Testing

No test needs an API key, and none reads your `.env`.

| What | `make` target | Command |
|---|---|---|
| Lint | `lint` | `python -m ruff check app tests scripts` and `cd web && npm run lint` |
| Types | `typecheck` | `python -m mypy app` and `cd web && npm run typecheck` |
| All Python tests | `test` | `python -m pytest tests` |
| One layer | `test-unit`, `test-integration` | `python -m pytest tests/unit` (or `tests/integration`) |
| Security | `security` | `python -m pytest tests/security`, plus `pip-audit` and `npm audit` |
| Browser and accessibility | `e2e` | `cd web && npm run e2e` |
| Evaluation | `eval` | See [EVALUATION.md](EVALUATION.md) |
| Speed | none | `python scripts/benchmark.py` |
| Lint, types, tests and browser | `verify` | |

Set up once with `make install`, then `cd web && npx playwright install chromium`. To use an installed Chrome instead, set `PW_CHANNEL=chrome`.

## What each layer covers

- **Unit:** text handling, chunking, BM25, vector search, answer composition, citation checks, metrics, settings.
- **Integration:** upload to answer, the API contract, the Qdrant adapter, provider failures, and the evaluation regression gate.
- **API** (`tests/api`)**:** setup, sessions, roles on every route, private histories, the HR inbox, documents, and the setup assistant, including model replies that must be rejected. Google sign-in, including forged tokens.
- **Security:** authentication on each route, disguised and oversized files, zip bombs, path traversal, planted instructions, log redaction, committed secrets.
- **Browser:** the setup assistant from sign-up to invitation, sign-in and losing access, ask and open a source, a question that goes to HR and comes back published, upload (including 15 MB through the web server), replace, delete, evaluation, keyboard use, server unreachable, 360 px layout, reduced motion, and axe WCAG A/AA checks in both themes.

The browser tests start their own API and web server on ports 8021 and 3100, and a stand-in for Google on 8022, with a temporary data folder.

## Tests that skip

Two PostgreSQL tests skip unless a server is available. To run them:

```bash
docker run -d --rm --name pp-pg -e POSTGRES_PASSWORD=test -p 127.0.0.1:55432:5432 postgres:16-alpine
TEST_POSTGRES_URL=postgresql+psycopg://postgres:test@127.0.0.1:55432/postgres python -m pytest tests/integration/test_postgres_backend.py
docker stop pp-pg
```

The screenshot test also skips. Refresh the images with `SCREENSHOTS=1 npm run e2e -- screenshots`. Run it on its own, because it needs a fresh workspace.

Browser tests replace `web/.next` with a build that points at port 8021. Run `npm run build` before `npm start`.

## Rules

- Mock model calls. Use synthetic documents only.
- Assert on evidence, citations and outcomes rather than exact model wording.
- Don't report a command as passing unless it was run. Latest results are in [STATUS.md](STATUS.md).
