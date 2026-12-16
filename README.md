<div align="center">

<a href="https://policy-pulse-ai-theta.vercel.app">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <img alt="Policy Pulse: HR policy answers, with the line they came from" src="docs/assets/banner-light.png" width="100%">
  </picture>
</a>

<p>
  <a href="https://github.com/rohit-builds-ai/policy-pulse-ai/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/rohit-builds-ai/policy-pulse-ai/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2353b5"></a>
  <a href="https://policy-pulse-ai-theta.vercel.app"><img alt="Live demo" src="https://img.shields.io/badge/live_demo-try_it-ffd74a?labelColor=13223d"></a>
  <img alt="No AI key needed" src="https://img.shields.io/badge/AI_key-not_needed-13223d">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white">
  <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white">
</p>

<h3>
  <a href="https://policy-pulse-ai-theta.vercel.app">Live demo</a>
  <span> · </span>
  <a href="#-watch-the-52-second-film">Film</a>
  <span> · </span>
  <a href="#-evaluation">Evaluation</a>
  <span> · </span>
  <a href="#-run-it-in-3-commands">Quickstart</a>
  <span> · </span>
  <a href="docs/WALKTHROUGH.md">Walkthrough</a>
</h3>

</div>

Employees ask about HR policy in their own words. **Policy Pulse** finds the clause in the company's own documents, answers in one sentence and quotes the line, with the page. When the policies don't cover a question, it says so and sends the question to HR. HR's reply can be published, so the next person gets an answer straight away.

It is open source, runs on free plans, and works without any AI key.

> [!TIP]
> **[Try the live demo](https://policy-pulse-ai-theta.vercel.app).** No sign-up: you join a sample company as a guest employee. Its policies are synthetic.

## 🎬 Watch the 52-second film

<div align="center">
  <a href="docs/assets/policy-pulse-film.mp4">
    <img alt="Clips from the Policy Pulse film: the title over the landing page, an answer quoting 8 days of casual leave, and a question the policies don't cover being sent to HR" src="docs/assets/film-teaser.webp" width="800">
  </a>
  <br>
  <sub><a href="docs/assets/policy-pulse-film.mp4"><b>▶ Play the full film with sound</b></a> (720p, 4.9 MB). Real screens from the live demo; the voice is generated.</sub>
</div>

## 📊 At a glance

<table>
  <tr>
    <td align="center" width="25%"><h2>15 / 16</h2>answerable questions<br>answered correctly</td>
    <td align="center" width="25%"><h2>20 / 20</h2>unanswerable questions<br>declined, across both sets</td>
    <td align="center" width="25%"><h2>349 + 21</h2>Python and browser<br>tests passing</td>
    <td align="center" width="25%"><h2>$0</h2>a month to host<br>on free plans</td>
  </tr>
</table>

<sub>Offline results with the quoting answerer, on question sets written next to the code. Real employees should expect less: see <a href="#-evaluation">Evaluation</a>.</sub>

<details open>
<summary><b>Contents</b></summary>

- [Why it exists](#-why-it-exists)
- [What it does](#-what-it-does)
- [Run it in 3 commands](#-run-it-in-3-commands)
- [How an answer is made](#-how-an-answer-is-made)
- [Evaluation](#-evaluation)
- [Tested](#-tested)
- [Stack, and why](#-stack-and-why)
- [Configuration](#%EF%B8%8F-configuration)
- [Limitations](#-limitations)
- [FAQ](#-faq)
- [Project layout and docs](#-project-layout-and-docs)

</details>

## 💡 Why it exists

People answer policy questions by asking HR, or by opening three documents and guessing which one is current. Keyword search misses everyday wording ("time off when my parent is ill" against "carer's leave"). A chatbot fixes the wording and adds a worse problem: it answers with confidence when the handbook says nothing.

In [Capterra's survey of 300 US HR workers who use an HR chatbot](https://www.capterra.com/resources/hr-chatbot-research/), **67%** were completely confident in its accuracy and **49%** had received complaints about it.

Policy Pulse is built to **decline rather than invent**, and to **show its source on every answer**.

## ✨ What it does

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📌 Answers with the line it came from</h3>
      Each answer quotes the policy sentence, with the document, page and section. Open the source to see it highlighted in context.
      <br><br>
      <img alt="An answer about unused vacation days, with its source beside it" src="docs/assets/03-answer.png">
    </td>
    <td width="50%" valign="top">
      <h3>🙋 Says so when the policy is silent</h3>
      With no supporting passage, it tells the employee the policies don't cover the question, and offers to send it to HR.
      <br><br>
      <img alt="A question the policies do not cover, with a button to send it to HR" src="docs/assets/05-not-covered.png">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>📥 HR answers once, for everyone</h3>
      Questions sent to HR land in an inbox. HR replies, and can publish the reply so the next person gets it straight away.
      <br><br>
      <img alt="Inbox with one question waiting for a reply" src="docs/assets/08-inbox.png">
    </td>
    <td width="50%" valign="top">
      <h3>📈 Shows what the policies miss</h3>
      An overview of what people ask and which questions went unanswered, without names.
      <br><br>
      <img alt="Overview with totals, unanswered questions and a chart" src="docs/assets/07-overview.png">
    </td>
  </tr>
</table>

<details open>
<summary><b>Setup without forms</b>: HR drops in the PDFs they already have</summary>
<br>

![The setup assistant showing the company name and HR contact it found, with the policy lines they came from](docs/assets/14-setup-plan.png)

The setup assistant reads the policy PDFs and Word files, finds the company name, HR contact and review dates, and shows the line each came from. It asks itself 12 common employee questions and shows what it could and couldn't answer. HR approves one plan, fills the gaps they care about, and shares one link. It publishes nothing and invites nobody without HR's approval, and it needs no AI model.

</details>

<details open>
<summary><b>Everything employees and HR get</b></summary>
<br>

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

</details>

## 🚀 Run it in 3 commands

No AI key needed. With Docker:

```bash
git clone https://github.com/rohit-builds-ai/policy-pulse-ai.git
cd policy-pulse-ai
docker compose up --build
```

Open http://localhost:3000, create a workspace and load the sample policies. Without a key, the app answers by quoting the matching policy sentences and checks every quote. Add a free Groq key later to have a model write the answers (see [Configuration](#%EF%B8%8F-configuration)).

<details open>
<summary><b>Without Docker</b> (Python 3.11+, Node 20+)</summary>

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -c requirements.lock -e .
cp .env.example .env
uvicorn policy_ai.api.main:create_app --factory --port 8011
cd web && npm ci && npm run dev                      # in a second terminal
```
</details>

<details open>
<summary><b>A two-minute tour</b></summary>
<br>

1. Ask "How many weeks of parental leave do I get?" and open the source.
2. Ask "Is there a company gym membership?" The policies don't cover it, so send it to HR.
3. Open **Inbox** as HR, reply, and tick the box to publish the answer. Ask again.

[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) has a longer script and a plan for a short screen recording.

</details>

## 🧠 How an answer is made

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

| Rule | How it works |
|---|---|
| **Search reads everyday wording** | BM25 keyword search and embeddings (Gemini's free `gemini-embedding-2` on the demo) are fused and reranked, with a synonym list for HR terms such as PTO and WFH. |
| **The model sees five passages and nothing else** | Each sentence it writes must cite one of them. An answer with a missing or invalid citation is dropped, and the matching policy text is quoted instead. |
| **It would rather decline than guess** | With no supporting passage, the employee is told the policies don't cover the question. |
| **Free models back each other up** | `LLM_FALLBACK_MODELS` lists backups tried in order: Gemini, Cloudflare Workers AI, NVIDIA NIM, a smaller Groq model and OpenRouter. A model out of requests is skipped until it resets. When every model is busy, the app still quotes the policy ([ADR-035](DECISIONS.md)). |
| **Uploaded text is untrusted** | Passages that look like instructions to an AI are never used. |
| **Outdated policies are left out** | A document that says it has been superseded is not searched. |
| **Sensitive questions get care** | Words such as "harassment" add a pointer to a person, and those questions stay out of HR's overview. |

## 🧪 Evaluation

Measured offline on 2026-12-10 and rerun on 2026-12-17 with identical quality numbers, using the quoting answerer and no model, on two small sets of questions about fictional policies. Every question goes through the same search and answer code that users reach. Raw output, with every question and answer: [latest.json](eval/results/latest.json) and [near_miss.json](eval/results/near_miss.json). Full write-up: [EVALUATION.md](EVALUATION.md).

To run the evaluation yourself, from the repo root after the Python setup above:

```bash
python scripts/run_eval.py
python scripts/run_eval.py --dataset eval/datasets/near_miss_v1.jsonl --out eval/results/near_miss.json
```

The first command scores the main set and writes `eval/results/latest.json`; the second scores the near-miss set. `make eval` runs both. No AI key or network is needed with the default settings, and the quality numbers come out the same on every run (only the timings vary). If your `.env` points at Qdrant Cloud or an online embedding service, the run uses them and the numbers will differ. Admins can also run the main set from **Settings** in the app.

### Main set: `policy_pulse_v1` (16 answerable, 8 not)

| Search method | Correct | Citation precision | Abstention precision | Abstention recall | Recall@5 | MRR | nDCG@10 | p50 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25` (baseline) | 0.938 | 0.938 | 1.000 | 1.000 | 1.000 | 0.896 | 0.923 | 0.6 ms | 0.8 ms |
| `dense` | 0.938 | 0.938 | 1.000 | 1.000 | 0.875 | 0.844 | 0.852 | 1.1 ms | 1.3 ms |
| `hybrid` | 0.938 | 0.938 | 1.000 | 1.000 | 0.938 | 0.844 | 0.868 | 1.2 ms | 1.4 ms |
| **`hybrid_rerank` (default)** | **0.938** | **0.938** | **1.000** | **1.000** | **1.000** | **0.969** | **0.977** | 1.6 ms | 1.7 ms |

### Near-miss set: `near_miss_v1` (12 answerable, 12 not)

The unanswerable questions closely resemble real policy text.

| Search method | Answered correctly | Declined correctly | Citation precision |
|---|---:|---:|---:|
| `bm25` | 12 of 12 | 12 of 12 | 1.000 |
| `dense`, `hybrid`, `hybrid_rerank` | 12 of 12 | 12 of 12 | 0.958 |

### A less friendly check: 15 casually worded questions

Informal: one person wrote and judged them, and the app was not changed afterwards.

| Outcome | Count |
|---|---:|
| Answered correctly | 5 |
| Answered off topic ("when do we get paid" returned reimbursement rules) | 1 |
| Declined | 9, of which at least 4 are covered by the policies |

### Free model spot check (2026-12-16)

Each model in the chain answered three questions about a real-format policy PDF on its own ([ADR-035](DECISIONS.md)).

| Model | Result |
|---|---|
| Gemini 3.5 Flash-Lite | ✅ 3 of 3 |
| Cloudflare Workers AI `gpt-oss-120b` | ✅ 3 of 3 |
| NVIDIA NIM `nemotron-3-ultra` | ✅ 3 of 3 |
| Groq `gpt-oss-20b` | ✅ 3 of 3 |
| Groq `gpt-oss-120b` | ⏸️ Not tested: out of its daily requests (answered correctly earlier that day) |
| OpenRouter `gemma-4-31b-it:free` | ⏸️ Not tested: rate-limited upstream (answered correctly earlier that day) |

> [!IMPORTANT]
> **How much to read into this.** The synonym list and the section splitting were developed with both sets in view, so these are regression guards, not predictions. The sets are small: 15 of 16 correct has a 95% interval of about 0.72 to 0.99 (Wilson). The one failure, `carers-leave-days`, is a label error in the frozen set. **Not evaluated yet:** model-written answers on the formal sets, their faithfulness and cost, semantic embeddings on the formal sets, and real policies or real employee questions.

<details open>
<summary><b>What each metric means</b></summary>
<br>

| Metric | Meaning |
|---|---|
| Correct | Of answerable questions: answered, with every expected fact, citing an expected document |
| Citation precision | Share of citations that point to an expected document |
| Abstention precision | Share of declined questions that really were unanswerable |
| Abstention recall | Share of unanswerable questions that were declined |
| Recall@5, MRR, nDCG@10 | How high the expected documents rank |
| p50, p95 | Time to search and answer, in process, without HTTP |

</details>

<details open>
<summary><b>Dataset card and speed at a larger size</b></summary>
<br>

| | `policy_pulse_v1` | `near_miss_v1` |
|---|---|---|
| Size | 24 (16 answerable, 8 not) | 24 (12 answerable, 12 not) |
| Purpose | Compare search methods | Test declining when wording is close |
| Source | Written by hand for the fictional documents | Same |
| Personal data | None | None |
| License | MIT, with the repo | MIT, with the repo |

Known bias: the questions were written by people who had read the documents, so they share vocabulary with them. That favours keyword search.

**Speed:** `python scripts/benchmark.py` on Windows, Python 3.11, SQLite and in-memory vectors, 100 questions over 10 generated documents (2,000 passages): p50 13 ms, p95 16 ms ([benchmark.json](eval/results/benchmark.json)).

**Regression gate:** `tests/integration/test_eval_regression.py` runs with the normal tests and fails if quality drops on either set.

</details>

## ✅ Tested

Every result below comes from a run on Windows 11 with `python -m pytest tests` and `npx playwright test`. [STATUS.md](STATUS.md) has the exact commands and what was not run.

| Check | Result |
|---|---|
| Python tests (API, security, ingestion, search, answers, model chain, Google sign-in) | ✅ 349 passed, 0 failed, 2 skipped (they need a PostgreSQL database). Rerun on 2026-12-17 |
| Browser tests with Playwright, including axe accessibility checks in light and dark themes | ✅ 21 passed, 1 skipped (the screenshot capture, which runs separately) |
| Landing page | ✅ One H1, four JSON-LD blocks in the server HTML, no axe WCAG A/AA violations in either theme |
| Ruff, mypy, ESLint, TypeScript | ✅ Clean |
| `pip-audit`, `npm audit`, Gitleaks | ✅ Nothing found |
| Docker Compose stack in a separate project | ✅ Started and answered questions, including with Qdrant stopped |
| GitHub Actions | ✅ Backend, web, security and Docker jobs on every push |

## 🧱 Stack, and why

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

## ⚙️ Configuration

<details open>
<summary><b>Environment variables</b>: set them in <code>.env</code>; <a href=".env.example">.env.example</a> explains every option</summary>
<br>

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

[RUNBOOK.md](RUNBOOK.md#host-it-for-free) has the steps to host it for free.

</details>

> [!WARNING]
> Connecting a model sends the question and the few passages it needs to that provider. Free plans may use inputs to improve their models; read each provider's terms before loading real policies.

## 🚧 Limitations

- The public demo runs on free plans. Render can still sleep if GitHub delays the keep-alive job, and the first request then waits about a minute.
- Free model limits change without notice. When they run out, answers fall back to quoting, which handles everyday wording less well.
- Sign-in is by password or Google. There is no Microsoft sign-in or SAML, and no Slack or Teams app.
- No email. HR copies invitation links and sends them, and replies appear only in the app.
- Every employee can read every policy. There are no permissions per document.
- No audit trail, and one company per installation.
- Scanned PDFs are rejected, because there is no OCR.
- No real company has used it, and no outside security team has reviewed it. Read [SECURITY.md](SECURITY.md#before-real-use) before loading real policies.

## ❓ FAQ

<details>
<summary><b>Does it work without an AI key?</b></summary>
<br>
Yes. Without a key it answers by quoting the matching policy sentences, and checks every quote. A model makes the answers read more naturally and handles casual wording better.
</details>

<details>
<summary><b>Can it make up an answer?</b></summary>
<br>
A model only sees five retrieved passages, and every sentence it writes must cite one of them. An answer with a missing or invalid citation is thrown away and the policy text is quoted instead. With no supporting passage, it declines. Whether model-written text stays faithful to the passages it cites has <b>not been evaluated yet</b>.
</details>

<details>
<summary><b>What leaves my machine?</b></summary>
<br>
With the default settings, nothing: search and quoting run locally. If you connect a model or a hosted embedding service, the question and the passages it needs go to that provider.
</details>

<details>
<summary><b>Why not just use ChatGPT?</b></summary>
<br>
A general chatbot isn't tied to your handbook and doesn't refuse when the handbook is silent. Policy Pulse answers only from your policies, shows the line, and sends the rest to HR. The comparison with paid HR bots and other open-source tools is on the <a href="https://policy-pulse-ai-theta.vercel.app">landing page</a>.
</details>

## 🗂️ Project layout and docs

```
app/policy_ai/   API, accounts, ingestion, search, answers, evaluation
web/             Next.js app, landing page and browser tests
tests/           Python tests
eval/            question sets and results
scripts/         evaluation, benchmark, seeding
docs/            product brief, design research, demo script, walkthrough, screenshots, film
```

| Read | For |
|---|---|
| [Interview walkthrough](docs/WALKTHROUGH.md) | The project in ten minutes |
| [Demo script](docs/DEMO_SCRIPT.md) | A live demo, step by step |
| [Architecture](ARCHITECTURE.md) · [Decisions](DECISIONS.md) | How it fits together, and why |
| [Security](SECURITY.md) · [Testing](TESTING.md) | Threats, controls and how it is tested |
| [Runbook](RUNBOOK.md) · [Status](STATUS.md) | Hosting, operations, and what is done |
| [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) | What comes next, and what changed |

<div align="center">
<br>
<img alt="" src="docs/assets/logo-120.png" width="48">
<br>
<sub>MIT licensed. See <a href="LICENSE">LICENSE</a>. The bundled fonts, Instrument Sans and Newsreader, are under the SIL Open Font License.<br>The film's voice is generated with Chatterbox TTS; its music and sound effects are synthesised in code.</sub>
</div>
