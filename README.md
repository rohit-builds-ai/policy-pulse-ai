# Policy Pulse

[![CI](https://github.com/rohit-builds-ai/policy-pulse-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/rohit-builds-ai/policy-pulse-ai/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**HR policy answers, with the line they came from.**

Employees ask about HR policy in their own words. Policy Pulse finds the clause in the company's own documents, answers in a sentence and quotes the line, with the page. When the policies don't cover a question, it says so and sends the question to HR. HR's reply can be published, so the next person gets an answer straight away.

It is open source, runs on free plans, and works without any AI key.

**[Try the live demo](https://policy-pulse-ai-theta.vercel.app)**. No sign-up: you join a sample company as a guest employee. Its policies are synthetic.

![The Policy Pulse landing page: the headline, a button to ask the demo a question, and an example answer quoting a leave policy](docs/assets/00-landing.png)

## Why it exists

People answer policy questions by asking HR, or by opening three documents and guessing which one is current. Keyword search misses everyday wording ("time off when my parent is ill" against "carer's leave"). A chatbot fixes the wording and adds a worse problem: it answers with confidence when the handbook says nothing. In [Capterra's survey of 300 US HR workers who use an HR chatbot](https://www.capterra.com/resources/hr-chatbot-research/), 67% were completely confident in its accuracy and 49% had received complaints about it.

Policy Pulse is built to decline rather than invent, and to show its source on every answer.

![An answer about unused vacation days, with its source beside it](docs/assets/03-answer.png)

## Try it

**Online:** [policy-pulse-ai-theta.vercel.app](https://policy-pulse-ai-theta.vercel.app). The API on Render's free plan, the web app on Vercel, the database on Neon.

**On your machine, no AI key needed** (Docker):

```bash
git clone https://github.com/rohit-builds-ai/policy-pulse-ai.git
cd policy-pulse-ai
docker compose up --build
```

Open http://localhost:3000, create a workspace and load the sample policies. Without a key, the app answers by quoting the matching policy sentences and checks every quote. Add a free Groq key later to have a model write the answers (see [Configuration](#configuration)).

<details>
<summary>Without Docker (Python 3.11+, Node 20+)</summary>

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -c requirements.lock -e .
cp .env.example .env
uvicorn policy_ai.api.main:create_app --factory --port 8011
cd web && npm ci && npm run dev                      # in a second terminal
```
</details>

**A two-minute tour:**

1. Ask "How many weeks of parental leave do I get?" and open the source.
2. Ask "Is there a company gym membership?" The policies don't cover it, so send it to HR.
3. Open **Inbox** as HR, reply, and tick the box to publish the answer. Ask again.

[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) has a longer script and a plan for a short screen recording.

## Setup without forms

![The setup assistant showing the company name and HR contact it found, with the policy lines they came from](docs/assets/14-setup-plan.png)

HR drops in the policy PDFs and Word files they already have. The setup assistant reads them, finds the company name, HR contact and review dates, and shows the line each came from. It asks itself 12 common employee questions and shows what it could and couldn't answer. HR approves one plan, fills the gaps they care about, and shares one link.

It publishes nothing and invites nobody without HR's approval, and it needs no AI model.

## What it does

**For employees**
- Answers with the quoted sentence highlighted in its policy, and the page and section.
- A private question history, and replies from HR in the same place.
- Every current policy, readable and searchable.
- On a public demo, a guest session with no sign-up.

**For HR**
- An overview of what people ask and what the policies miss, without names.
- An inbox for questions sent by employees, with replies that can become published answers.
- Documents with replacement, review dates and removal. Changes apply at once.
- Invitations, roles and access removal. People can sign in with Google.
- Suggested questions on the Ask page come from the current policies and change when they do.

| What the policies miss | Questions for HR |
|---|---|
| ![Overview with totals, unanswered questions and a chart](docs/assets/07-overview.png) | ![Inbox with one question waiting for a reply](docs/assets/08-inbox.png) |
| **The source in context** | **When there is no answer** |
| ![Source panel with the quoted sentence highlighted](docs/assets/04-source.png) | ![A question the policies do not cover, with a button to send it to HR](docs/assets/05-not-covered.png) |

## How an answer is made

```mermaid
flowchart LR
  P[PDF, DOCX, TXT] --> S[Split into sections] --> I[(Keyword index<br/>and vectors)]
  Q[Question] --> F[Search both, combine, rerank] --> A{Supported by<br/>a passage?}
  I --> F
  A -- yes --> M[Model chain writes<br/>a cited answer] --> C{Every citation<br/>checks out?}
  C -- yes --> Y[Answer with sources]
  C -- no --> D[Quote the policy instead]
  M -- every model busy --> D
  A -- no --> N[Say so, offer HR] --> R[HR replies] -- publish --> S
```

- **Search reads everyday wording.** BM25 keyword search and embeddings (Gemini's free `gemini-embedding-2` on the demo) are fused and reranked, with a synonym list for HR terms such as PTO and WFH.
- **The model sees five passages and nothing else.** Each sentence it writes must cite one of them. An answer with a missing or invalid citation is dropped, and the matching policy text is quoted instead.
- **It would rather decline than guess.** With no supporting passage, the employee is told the policies don't cover the question.
- **Free models back each other up.** Groq's free plan allowed 100 requests a day for its main model, so `LLM_FALLBACK_MODELS` lists backups tried in order: Gemini, Cloudflare Workers AI, NVIDIA NIM, a smaller Groq model and OpenRouter. A model out of requests is skipped until it resets. When every model is busy, the app still quotes the policy ([ADR-035](DECISIONS.md)).
- **Uploaded text is untrusted.** Passages that look like instructions to an AI are never used.
- **Outdated policies are left out.** A document that says it has been superseded is not searched.
- **Sensitive questions are handled with care.** Words such as "harassment" add a pointer to a person, and those questions stay out of HR's overview.

## Results

Measured offline, with the quoting answerer, on two small sets of questions about fictional policies. Full tables in [EVALUATION.md](EVALUATION.md).

| | Main set (24) | Near-miss set (24) |
|---|---:|---:|
| Correct answers | 15 of 16 | 12 of 12 |
| Correctly declined | 8 of 8 | 12 of 12 |

**Expect lower results from real employees.** The app was tuned with these questions in view. In an informal check with 15 casually worded questions, the quoting answerer answered 6, got 5 of those right, and declined at least 4 that the policies do cover. Connecting a model is meant to close that gap; on the formal sets that is **not evaluated yet**. A spot check of each free model on three questions about a real-format policy PDF is recorded in [ADR-035](DECISIONS.md).

## Tested

Every result below comes from a run on Windows 11. [STATUS.md](STATUS.md) has the exact commands and what was not run.

| Check | Result |
|---|---|
| Python tests (API, security, ingestion, search, answers, model chain, Google sign-in) | 349 passed. 2 PostgreSQL tests are skipped without a database |
| Browser tests with Playwright, including axe accessibility checks in light and dark themes | 21 passed |
| Landing page | One H1, four JSON-LD blocks in the server HTML, no axe WCAG A/AA violations in either theme |
| Ruff, mypy, ESLint, TypeScript | Clean |
| `pip-audit`, `npm audit`, Gitleaks | Nothing found |
| Docker Compose stack in a separate project | Started and answered questions, including with Qdrant stopped |
| GitHub Actions | Backend, web, security and Docker jobs on every push |

## Stack, and why

| Part | Choice | Why |
|---|---|---|
| API | Python, FastAPI, Pydantic, SQLAlchemy | Typed requests and responses, checked at the edge |
| Data | SQLite for a trial, PostgreSQL (Neon) for a team | No setup to try it; a real database to run it |
| Search | BM25 plus vectors (Qdrant, or in memory), fused and reranked; embeddings cached in the database | Keywords catch exact terms, vectors catch paraphrases; each text is embedded once |
| Answers | Groq `gpt-oss-120b`, a chain of free backup models, then quoting | Free to run, and still answers when every model is out |
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS | Server-rendered landing page for search engines; a same-origin proxy keeps the session cookie simple |
| Sign-in | Passwords (scrypt), Google OpenID Connect with PKCE, invitation links | No paid login service |
| Hosting | Render, Vercel, Neon free plans; a GitHub Actions ping keeps the API awake | $0 a month ([ADR-034](DECISIONS.md)) |

[DECISIONS.md](DECISIONS.md) gives the reasons and alternatives for each choice, and [ARCHITECTURE.md](ARCHITECTURE.md) the module boundaries and data model.

## Configuration

Set these in `.env`. [.env.example](.env.example) explains every option.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `mock` | `groq` or `openai-compatible` to have a model write answers. Also set `LLM_API_KEY` and `LLM_MODEL`. `mock` quotes the policy and needs no key. |
| `LLM_FALLBACK_MODELS` | none | Backup models as `service:model`, tried in order. Each service needs its own free key: `GEMINI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`, `NVIDIA_API_KEY`, `OPENROUTER_API_KEY`. A service without a key is skipped. |
| `EMBEDDING_PROVIDER` | `offline` | `openai` for any OpenAI-style embeddings API, Gemini's free one included. Not passed through by Docker Compose yet. |
| `GUEST_ACCESS` | off | Lets visitors try the app as a guest employee without signing up. The public demo turns it on. |
| `SETUP_CODE` | none | Asked for when creating the workspace. Set it on a company install ([ADR-033](DECISIONS.md)). |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | none | Turns on **Continue with Google**. Steps are in the [runbook](RUNBOOK.md#turn-on-google-sign-in). |
| `PUBLIC_URL` | `http://localhost:3000` | The address people open. Needed for Google sign-in. |
| `DATABASE_URL` | SQLite file | A `postgresql://` URL for PostgreSQL or Neon. Docker Compose runs its own. |
| `RETENTION_DAYS` | `30` | How long question history is kept. |

Connecting a model sends the question and the few passages it needs to that provider. Free plans may use inputs to improve their models; read each provider's terms before loading real policies.

[RUNBOOK.md](RUNBOOK.md#host-it-for-free) has the steps to host it for free.

## Limitations

- The public demo runs on free plans. Render can still sleep if GitHub delays the keep-alive job, and the first request then waits about a minute.
- Free model limits change without notice. When they run out, answers fall back to quoting, which handles everyday wording less well.
- Sign-in is by password or Google. There is no Microsoft sign-in or SAML.
- No email. HR copies invitation links and sends them, and replies appear only in the app.
- Every employee can read every policy. There are no permissions per document.
- No audit trail, and one company per installation.
- Scanned PDFs are rejected, because there is no OCR.
- No real company has used it, and no outside security team has reviewed it. Read [SECURITY.md](SECURITY.md#before-real-use) before loading real policies.

## Project layout

```
app/policy_ai/   API, accounts, ingestion, search, answers, evaluation
web/             Next.js app, landing page and browser tests
tests/           Python tests
eval/            question sets and results
scripts/         evaluation, benchmark, seeding
docs/            product brief, design research, demo script, walkthrough, screenshots
```

More: [interview walkthrough](docs/WALKTHROUGH.md) · [demo script](docs/DEMO_SCRIPT.md) · [architecture](ARCHITECTURE.md) · [security](SECURITY.md) · [testing](TESTING.md) · [runbook](RUNBOOK.md) · [status](STATUS.md) · [roadmap](ROADMAP.md) · [changelog](CHANGELOG.md)

MIT licensed. See [LICENSE](LICENSE). The bundled fonts, Instrument Sans and Newsreader, are under the SIL Open Font License.
