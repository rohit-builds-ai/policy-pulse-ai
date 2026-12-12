# Project Checklist for AI Engineer / FDE Intern / Applied AI Engineer Roles

Use this for every portfolio project. A founder or hiring manager spends 2 to 5 minutes on a repo. They want proof that you can ship something that works, measure it, and explain your choices. Tick every box you can. Skip the ones that truly do not fit, and say why in the README.

Legend: **[Must]** expected on every project. **[Strong]** separates you from most candidates. **[Bonus]** only if time allows.

---

## 0. Pick the right project first

- [ ] [Must] Solves a real, named problem for a real kind of user (support team, ops analyst, recruiter, clinic, seller), not "a chatbot".
- [ ] [Must] You can state the problem in one sentence and the success metric in one number.
- [ ] [Must] Scope fits 1 to 3 weeks. Small and finished beats big and half-working.
- [ ] [Strong] Built on a workflow a startup actually has (docs Q&A, ticket triage, invoice extraction, catalog QA, call summaries, lead research, internal agent with tools).
- [ ] [Strong] Uses messy real or realistic data, not only a clean toy dataset.
- [ ] [Strong] Has a clear "before vs after" (manual process vs your tool).
- [ ] [Must] Mix of project types across your portfolio: one RAG/LLM app, one agent/tool-use project, one classic ML or eval project, one end-to-end deployed product.
- [ ] [Bonus] Built for a specific company or its public product (a "I built the fix for your product" project). Strongest cold-email asset.

---

## 1. Repository basics

- [ ] [Must] Clear repo name and a one-line GitHub description plus topics/tags.
- [ ] [Must] Clean structure: `src/`, `tests/`, `data/` (or `data/README`), `docs/`, `scripts/`, `notebooks/` (only if useful).
- [ ] [Must] `.gitignore` set. No secrets, no `.env`, no large binaries, no `__pycache__`, no model weights in git.
- [ ] [Must] `.env.example` listing every required variable with fake values.
- [ ] [Must] `LICENSE` file (MIT or Apache-2.0 is fine).
- [ ] [Must] Pinned dependencies (`requirements.txt` with versions, `pyproject.toml`, or `uv.lock`).
- [ ] [Must] Meaningful commit history: small commits with real messages ("add retry on rate limit"), not one "initial commit" dump.
- [ ] [Strong] Issues or a short `ROADMAP.md` showing what is next and known limits.
- [ ] [Strong] Releases or tags (v0.1.0) with a short changelog.
- [ ] [Bonus] `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, PR and issue templates.
- [ ] [Bonus] Pinned on your GitHub profile; profile README links to your best 3 projects.

---

## 2. README (the most important file)

Order matters. Put the answer to "what is this and does it work" in the first screen.

### 2.1 Top of README
- [ ] [Must] Project title and one-line value statement ("Checks marketplace listings against source product data and flags mismatches").
- [ ] [Must] Badges: build/CI status, license, Python version. Optional: coverage.
- [ ] [Must] Demo: a GIF or 30 to 90 second video, plus a live link if deployed.
- [ ] [Must] 3 to 5 screenshots or a short output sample.
- [ ] [Strong] "Results at a glance" block: 3 headline numbers (accuracy, latency, cost per 1k requests, hours saved in the demo).

### 2.2 Problem and users
- [ ] [Must] Problem: who has it, what it costs them, how it is solved today.
- [ ] [Must] Who the user is and the exact workflow your tool fits into.
- [ ] [Strong] What the tool does NOT do (non-goals). Shows judgment.

### 2.3 How it works
- [ ] [Must] Architecture diagram (Mermaid or an image): data in, processing, model/LLM, storage, API/UI, outputs.
- [ ] [Must] Short written walkthrough of one request end to end.
- [ ] [Must] Tech stack table with a one-line reason for each choice (why this vector DB, why this model, why FastAPI).
- [ ] [Strong] Key design decisions and trade-offs (chunk size, model choice, cost vs quality, sync vs async). Link to `docs/decisions.md` or ADRs.
- [ ] [Strong] Alternatives you tried and rejected, with what you saw.

### 2.4 Run it
- [ ] [Must] Prerequisites (Python version, API keys needed, hardware).
- [ ] [Must] Quickstart that works in 5 commands or fewer: clone, install, set env, run, open.
- [ ] [Must] Docker option: `docker compose up` runs the full app.
- [ ] [Must] A "no API key" path: sample data, cached responses, or a mock/local model so a reviewer can try it for free.
- [ ] [Must] Tested on a clean machine or fresh clone. Do this before publishing.
- [ ] [Strong] Make targets or scripts: `make run`, `make test`, `make eval`, `make lint`.
- [ ] [Strong] Configuration table: every setting, default, and meaning.

### 2.5 Evaluation and results
- [ ] [Must] The metric you chose and why it fits the problem.
- [ ] [Must] Results table with a baseline comparison (plain keyword search, rules, zero-shot prompt, or a smaller model).
- [ ] [Must] Dataset description: source, size, split, labeling method, known bias.
- [ ] [Strong] Error analysis: 5 to 10 real failure cases, why they failed, what you did about it.
- [ ] [Strong] Latency (p50, p95), cost per request, and throughput numbers.
- [ ] [Must] Honest limitations and known failure modes. Do not hide them.
- [ ] [Strong] "What I would do next" list.

### 2.6 Bottom of README
- [ ] [Must] Project structure tree with one line per folder.
- [ ] [Must] How to run tests and the eval.
- [ ] [Must] Data sources, model, and library credits; data licenses.
- [ ] [Must] Contact: your name, LinkedIn, email.
- [ ] [Bonus] Blog post or write-up link.

---

## 3. Code quality

- [ ] [Must] Readable, modular code: functions under about 50 lines, clear names, no giant notebook-only logic.
- [ ] [Must] Notebooks are for exploration only; the real logic lives in importable modules.
- [ ] [Must] Type hints on public functions and docstrings on modules/classes.
- [ ] [Must] Formatter and linter configured (ruff, black, or equivalent) and passing.
- [ ] [Strong] Type checker (mypy or pyright) on core modules.
- [ ] [Strong] Pre-commit hooks.
- [ ] [Must] Config separated from code (YAML/env/pydantic settings). No hardcoded keys, paths, or model names buried in code.
- [ ] [Must] Prompts stored as files or constants, versioned, not scattered inline strings.
- [ ] [Strong] Pydantic (or similar) schemas for inputs, outputs, and structured LLM responses.
- [ ] [Must] Structured logging; no `print` debugging left behind.
- [ ] [Must] Clear error handling: timeouts, retries with backoff, rate-limit handling, bad input, empty results.
- [ ] [Strong] Async or batching where it matters (many LLM calls, I/O).

---

## 4. Data handling

- [ ] [Must] Data source and license documented. Do not commit private or scraped data you cannot redistribute.
- [ ] [Must] Reproducible data prep script (download, clean, split) with a fixed random seed.
- [ ] [Must] Train/validation/test split that avoids leakage (split by user, doc, or time where needed).
- [ ] [Strong] Data validation checks (schema, nulls, ranges, duplicates) that fail loudly.
- [ ] [Strong] Small sample dataset in the repo so tests and demos run offline.
- [ ] [Strong] Synthetic data clearly labeled as synthetic. Never present it as real.
- [ ] [Must] PII handling: no personal data in the repo; mention redaction if the use case touches it.
- [ ] [Bonus] Data versioning (DVC, or a clear dataset version tag).

---

## 5. LLM / RAG specifics (if applicable)

- [ ] [Must] Document ingestion and chunking strategy explained, with the chunk size/overlap you tested.
- [ ] [Must] Retrieval method and why (dense, BM25, hybrid, reranker). Show a comparison.
- [ ] [Strong] Citations: every answer points to its source passage; the user can open it.
- [ ] [Must] Grounding behavior: the system says "I don't know" when context is missing. Show an example.
- [ ] [Must] Prompt versioning and a record of what changed and why.
- [ ] [Strong] Structured outputs with validation and retry on malformed JSON.
- [ ] [Strong] Context window and token budget handling.
- [ ] [Strong] Model abstraction: swap providers/models by config. Document at least two tested.
- [ ] [Strong] Caching of embeddings and repeated calls.
- [ ] [Strong] Guardrails: prompt-injection defense for retrieved or user content, output checks, refusal cases, topic limits.
- [ ] [Bonus] Fine-tuning or distillation only when it beats the prompt baseline, with numbers.
- [ ] [Bonus] Local open-weight model option (Ollama, vLLM).

## 6. Agent / tool-use specifics (if applicable)

- [ ] [Must] Clear tool list with typed schemas and descriptions.
- [ ] [Must] Step limits, timeouts, and loop protection.
- [ ] [Must] Human-in-the-loop or approval step for any action with side effects.
- [ ] [Strong] Read-only by default; write actions behind explicit flags.
- [ ] [Strong] Trace of each run (thoughts, tool calls, results) viewable in logs or a UI.
- [ ] [Strong] Failure handling: tool errors, partial results, fallback behavior.
- [ ] [Strong] Task success rate on a fixed task set, with cost and steps per task.
- [ ] [Bonus] Memory/state design explained; MCP or standard tool protocol support.

## 7. Classic ML specifics (if applicable)

- [ ] [Must] Simple baseline first (majority class, linear model, rules). Beat it and show by how much.
- [ ] [Must] Correct metrics for the problem: precision/recall/F1, PR-AUC for imbalance, RMSE/MAE for regression, calibration if probabilities are used.
- [ ] [Must] Cross-validation or a held-out test set touched once.
- [ ] [Strong] Feature importance or error slices by segment.
- [ ] [Strong] Experiment tracking (MLflow, Weights & Biases, or a clean results CSV).
- [ ] [Strong] Saved model artifact plus a loading and inference script.
- [ ] [Bonus] Drift check idea and retraining trigger described.

---

## 8. Evaluation (what founders care about most)

- [ ] [Must] A fixed evaluation set (even 50 to 200 hand-checked examples) committed or reproducible.
- [ ] [Must] An automated `make eval` that prints the metrics in one command.
- [ ] [Must] Baseline vs your system, side by side.
- [ ] [Strong] Ablations: change one thing (chunking, reranker, prompt, model) and show the effect.
- [ ] [Strong] LLM-as-judge only when validated against human labels on a sample; say how.
- [ ] [Strong] Regression test: eval runs in CI or as a gate before changes merge.
- [ ] [Strong] Metrics tied to the user's goal (resolution rate, false alerts, time saved), not just accuracy.
- [ ] [Must] Report variance or confidence where results are noisy; do not oversell small samples.
- [ ] [Strong] Cost and latency reported next to quality.
- [ ] [Bonus] Public leaderboard-style table across models you tested.

---

## 9. Testing

- [ ] [Must] Unit tests for core logic (parsing, chunking, scoring, validation).
- [ ] [Must] Tests run with a single command (`pytest`) and pass on a fresh clone.
- [ ] [Must] LLM calls mocked or recorded in tests so they are fast, free, and deterministic.
- [ ] [Strong] Integration test of the full pipeline on sample data.
- [ ] [Strong] Edge-case tests: empty input, very long input, wrong language, malformed file, unavailable upstream service, missing fields.
- [ ] [Strong] API tests (status codes, schema).
- [ ] [Strong] Coverage report; aim for meaningful coverage of core modules rather than a number.
- [ ] [Must] CI (GitHub Actions) runs lint, tests, and a small eval on every push.

---

## 10. Product, API, and UI

- [ ] [Must] A way to use it without reading code: web UI (Streamlit, Gradio, Next.js) or a documented API.
- [ ] [Must] API built with FastAPI (or similar) with typed request/response models and auto docs at `/docs`.
- [ ] [Strong] Health check endpoint and version endpoint.
- [ ] [Strong] Streaming responses for chat-style output.
- [ ] [Strong] Loading, error, and empty states in the UI; no raw stack traces shown to users.
- [ ] [Strong] Input limits and basic auth or API key if exposed publicly.
- [ ] [Bonus] Feedback buttons (thumbs up/down) that write to a log for later evaluation.
- [ ] [Bonus] Admin or review view showing flagged items with source evidence.

---

## 11. Deployment and production readiness

- [ ] [Must] Dockerfile and `docker-compose.yml`; image builds clean.
- [ ] [Must] Deployed live demo (Hugging Face Spaces, Render, Railway, Fly.io, Vercel, Cloud Run) with a link in the README. Check that it still works before every application.
- [ ] [Strong] Free-tier cold start noted; a fallback screen recording in case the demo is down.
- [ ] [Strong] Environment-based config for dev/prod; secrets via the host's secret manager.
- [ ] [Strong] Rate limiting and per-user or per-run cost cap to prevent bill shock.
- [ ] [Strong] Observability: request logs, latency, token usage, and cost per request; tracing with Langfuse, LangSmith, or OpenTelemetry.
- [ ] [Strong] Retries, timeouts, circuit-breaker or graceful fallback when the LLM provider fails.
- [ ] [Strong] Fallback model or cached answer path.
- [ ] [Bonus] Background jobs/queue for long tasks; database migrations; basic load test with numbers.
- [ ] [Bonus] Monitoring plan: what you would alert on in production.

---

## 12. Security, privacy, and responsible use

- [ ] [Must] No secrets in git history. Run a secret scanner (gitleaks or trufflehog) before publishing.
- [ ] [Must] Rotate any key that ever leaked.
- [ ] [Must] Input validation and file-upload limits.
- [ ] [Strong] Prompt-injection and data-exfiltration risks described, with the mitigations you built.
- [ ] [Strong] Data retention statement: what is stored, for how long, and how to delete it.
- [ ] [Strong] Clear disclaimers where the output could mislead (medical, legal, financial). Do not give advice in those areas.
- [ ] [Bonus] Bias or fairness check on the slices that matter; model card or data card.

---

## 13. Documentation beyond the README

- [ ] [Strong] `docs/architecture.md` with the diagram and component notes.
- [ ] [Strong] `docs/decisions.md`: dated list of key choices and why.
- [ ] [Strong] `docs/evaluation.md`: method, dataset, full results, error analysis.
- [ ] [Strong] `docs/runbook.md`: how to deploy, debug, and roll back.
- [ ] [Bonus] Model card / data card.
- [ ] [Bonus] One technical write-up (blog, LinkedIn, or X thread) explaining one hard problem and how you solved it, with numbers.

---

## 14. What founders and hiring managers look for

Signals they check, usually in this order:

1. Does it run? Live link or a quick start that works.
2. Is the problem real and the scope sensible?
3. Is there evidence it works (numbers, baseline, error analysis)?
4. Is the code clean enough to read in 5 minutes?
5. Do I see production thinking: tests, CI, logging, cost, failure handling?
6. Can this person explain trade-offs and limits honestly?
7. Did they ship fast and iterate (commit history, changelog)?
8. Is it original, or the same tutorial everyone builds?

Common red flags:

- [ ] Avoid: tutorial clones (generic PDF chat, Titanic, MNIST, "ChatGPT wrapper" with no eval).
- [ ] Avoid: no tests, no metrics, no way to run it.
- [ ] Avoid: exposed API keys or committed `.env`.
- [ ] Avoid: giant notebook with no structure.
- [ ] Avoid: inflated claims ("99% accurate") with no dataset or method.
- [ ] Avoid: invented clients, fake users, or made-up savings.
- [ ] Avoid: README written by AI with no real detail. Add your own failure cases, numbers, and decisions.
- [ ] Avoid: dead demo links and broken install steps.

---

## 15. Extra for FDE (forward deployed) and Applied AI roles

These roles are customer-facing. Show you can work with messy real workflows.

- [ ] [Strong] A short "customer-style" write-up: assumed customer, their workflow, requirements you gathered, what you shipped, what you cut.
- [ ] [Strong] Integration with real systems: REST APIs, webhooks, CSV/Excel imports, Google Sheets, Slack, email, databases, CRMs.
- [ ] [Strong] Handles messy inputs: bad PDFs, mixed formats, missing fields, duplicates.
- [ ] [Strong] Onboarding doc a non-engineer could follow, and a 1-page summary for a business reader (problem, result, risk).
- [ ] [Strong] Rollout thinking: pilot plan, success metric, fallback to manual process, human review queue.
- [ ] [Strong] Clear cost and ROI estimate with stated assumptions, labeled as an estimate.
- [ ] [Bonus] A demo you can walk through live in 5 minutes, and a recorded version.
- [ ] [Bonus] Notes on how you would debug a failing deployment at a customer site.

---

## 16. Before you publish: final pass

- [ ] Fresh clone on a clean folder; follow the README exactly; it works.
- [ ] All tests, lint, and eval pass in CI (green badge).
- [ ] Live demo opens and one example works end to end.
- [ ] No secrets, personal data, or large files in the repo or history.
- [ ] Numbers in the README match the latest eval run.
- [ ] Screenshots/GIF are current.
- [ ] Spelling and links checked.
- [ ] Repo pinned; project added to LinkedIn (Featured or Projects) and your resume with one metric each.
- [ ] A short post about it, with the demo and one real number.

## 17. One-page README skeleton (copy and fill)

```markdown
# Project Name
One line: what it does and for whom.

[badges] [live demo] [video]

![demo gif](docs/demo.gif)

## Why
Problem, user, how it is done today.

## Results
| Method | Metric | Latency | Cost/1k |
|---|---|---|---|
| Baseline | | | |
| This project | | | |

## How it works
Diagram + 5-line walkthrough.

## Stack and why
| Part | Choice | Reason |
|---|---|---|

## Quickstart
5 commands. Docker option. No-API-key demo mode.

## Evaluation
Dataset, metric, baseline, ablations, error analysis.

## Limitations
What fails and why.

## Roadmap
What is next.

## Structure
Folder tree.

## Credits and license
Data, models, libraries. Contact.
```

## 18. Suggested time plan for one project (about 2 weeks)

- Day 1: pick the problem, write the one-page brief, define the metric and the eval set.
- Days 2 to 4: baseline, then core pipeline on sample data.
- Days 5 to 7: evaluation, ablations, error analysis, fixes.
- Days 8 to 9: API/UI, tests, CI, logging, cost tracking.
- Day 10: Docker, deploy, live demo, fresh-clone check.
- Days 11 to 12: README, diagram, demo video, docs.
- Days 13 to 14: polish, publish, post, send to 3 founders with a specific observation and what you built.
