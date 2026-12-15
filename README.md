# Policy Pulse

[![CI](https://github.com/rohit-builds-ai/policy-pulse-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/rohit-builds-ai/policy-pulse-ai/actions/workflows/ci.yml)

**Cited answers to HR policy questions, or an honest "that isn't covered".**

Employees ask about HR policy in their own words and get an answer with the exact passage it came from. When the policies don't cover something, Policy Pulse says so and passes the question to HR. HR's reply can be published, so the next person gets an answer straight away.

You host it yourself, and it runs without an AI key.

**Why it exists.** People answer policy questions by asking HR, or by opening three documents and guessing which is current. Search misses paraphrases ("time off when my parent is ill" against "carer's leave"), and a chatbot that guesses is worse than none. Policy Pulse is built to decline rather than invent, and to show its source every time.

![An answer about unused vacation days, with its source beside it](docs/assets/03-answer.png)

## Try it

**With Docker:**

```bash
git clone https://github.com/rohit-builds-ai/policy-pulse-ai.git
cd policy-pulse-ai
docker compose up --build
```

**Hosted for free:** the API on Render ([render.yaml](render.yaml)), the web app on Vercel, and the database on Neon. Steps and limits are in the [runbook](RUNBOOK.md#host-it-for-free).

**Without Docker** (Python 3.11+, Node 20+), from the cloned folder:

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -c requirements.lock -e .
cp .env.example .env
uvicorn policy_ai.api.main:create_app --factory --port 8011
cd web && npm ci && npm run dev                      # in a second terminal
```

Open http://localhost:3000, sign up, and hand the setup assistant your policies, or try it with the samples. Then:

1. Ask "How many weeks of parental leave do I get?" and open the source.
2. Ask "Is there a company gym membership?" It isn't covered, so send it to HR.
3. Open **Inbox**, reply, and tick the box to publish the answer. Ask again.

## Setup without forms

![The setup assistant showing the company name and HR contact it found, with the policy lines they came from](docs/assets/14-setup-plan.png)

The assistant reads your policies, finds your company name, HR contact and review dates, and shows the line each came from. It asks itself 12 common employee questions and shows you what it could and couldn't answer. You approve one plan, fill the gaps you care about, and paste the addresses of people to invite. You can also type to it at any point.

It publishes nothing and invites nobody without you. It follows rules and needs no AI model. If one is connected, the model also helps it understand what you type.

## What it does

**For employees**
- Answers with the quoted sentence highlighted in its policy.
- A private question history, and replies from HR in the same place.
- Every current policy, readable and searchable.

**For HR**
- An overview of what people ask and what the policies miss, without names.
- An inbox for questions sent by employees, with replies that can become published answers.
- Documents with replacement, review dates and removal. Changes apply at once.
- Invitations, roles and access removal. People can sign in with Google.
- Suggested questions on the Ask page are picked from the current policies, only where they give an answer, and change when the policies do.

| What the policies miss | Questions for HR |
|---|---|
| ![Overview with totals, unanswered questions and a chart](docs/assets/07-overview.png) | ![Inbox with one question waiting for a reply](docs/assets/08-inbox.png) |
| **The source in context** | **When there is no answer** |
| ![Source panel with the quoted sentence highlighted](docs/assets/04-source.png) | ![A question the policies do not cover, with a button to send it to HR](docs/assets/05-not-covered.png) |

## How it works

```mermaid
flowchart LR
  P[PDF, DOCX, TXT] --> S[Split into sections] --> I[(Keyword and<br/>vector indexes)]
  Q[Question] --> F[Search both, combine, rerank] --> A{Supported by<br/>a passage?}
  I --> F
  A -- yes --> Y[Answer with checked citations]
  A -- no --> N[Send to HR] --> R[HR replies] -- publish --> S
```

- **Citations are checked.** By default, answers are sentences copied from a policy, and the copy is verified. With an AI model connected, an answer without a valid citation is rejected.
- **It would rather decline than guess.** If the evidence doesn't mention a key word of the question, or a known synonym, the default answerer declines.
- **Uploaded text is untrusted.** Passages that look like instructions to an AI are never used.
- **Outdated policies are left out.** A document that says it has been superseded is not searched.
- **Sensitive questions are treated with care.** Words such as "harassment" add a pointer to a person, and those questions are left out of HR's overview.

## Results

Measured offline on two small sets of questions about fictional policies.

| | Main set (24) | Near-miss set (24) |
|---|---:|---:|
| Correct answers | 15 of 16 | 12 of 12 |
| Correctly declined | 8 of 8 | 12 of 12 |

**Expect lower results from real employees.** The app was tuned with these questions in view. In an informal check with 15 casually worded questions, it answered 6, got 5 of those right, and declined at least 4 that the policies do cover. Connecting an AI model is meant to close that gap, but this is **not evaluated yet**. See [EVALUATION.md](EVALUATION.md).

## Tested

Every result below comes from a run on Windows 11. [STATUS.md](STATUS.md) has the exact commands and what was not run.

| Check | Result |
|---|---|
| Python tests (API, security, ingestion, search, Google sign-in) | 348 passed. 2 PostgreSQL tests are skipped without a database |
| Browser tests with Playwright, including axe accessibility checks in light and dark themes | 21 passed |
| Ruff, mypy, ESLint, TypeScript | Clean |
| `pip-audit`, `npm audit`, Gitleaks | Nothing found |
| Docker Compose stack in a separate project | Started and answered questions, including with Qdrant stopped |

Google sign-in was tested against a stand-in that signs real tokens, including forged ones, and tried once with Google itself.

## Configuration

Set these in `.env`. [.env.example](.env.example) explains the rest.

| Variable | Default | Purpose |
|---|---|---|
| `SETUP_CODE` | none | Asked for when creating the workspace. Set it on a company install; the public demo leaves it off (ADR-033). |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | none | Turns on **Continue with Google**. Steps are in the [runbook](RUNBOOK.md#turn-on-google-sign-in). |
| `PUBLIC_URL` | `http://localhost:3000` | The address people open. Needed for Google sign-in. |
| `GOOGLE_SIGNUP_DOMAIN` | none | Lets everyone in that Google Workspace join without an invitation. |
| `LLM_PROVIDER` | `mock` | `groq` or `openai-compatible` to have a model write answers. Also set `LLM_API_KEY` and `LLM_MODEL`. |
| `EMBEDDING_PROVIDER` | `offline` | `openai` for search by meaning. Not passed through by Docker Compose yet. |
| `DATABASE_URL` | SQLite file | A `postgresql://` URL for PostgreSQL or Neon. Docker Compose runs its own. |
| `QDRANT_URL` | `http://localhost:6333` | Vectors are kept in memory if nothing is there. |
| `RETENTION_DAYS` | `30` | How long question history is kept. |

Connecting a model sends questions and policy passages to that provider.

## Limitations

- Sign-in is by password or Google. There is no Microsoft sign-in or SAML.
- No email. HR copies invitation links and sends them, and replies appear only in the app.
- Every employee can read every policy. There are no permissions per document.
- No audit trail, and one company per installation.
- Scanned PDFs are rejected, because there is no OCR.
- It has not been hosted, used by a real company, or reviewed by an outside security team. Read [SECURITY.md](SECURITY.md#before-real-use) before loading real policies.

## Development

| Part | Choice | Why |
|---|---|---|
| API | FastAPI, Pydantic, SQLAlchemy | Typed requests and responses, checked at the edge |
| Data | SQLite, or PostgreSQL in Docker | No setup for a trial; a real database for a team |
| Search | BM25 plus Qdrant vectors, combined and reranked | Keywords catch exact terms, vectors catch paraphrases |
| Answers | Quoting answerer, or Groq or any OpenAI-compatible model | Works offline at no cost; a model is optional |
| Web | Next.js 16, React 19, Tailwind | Same-origin proxy keeps the session cookie simple |
| Sign-in | Passwords (scrypt) and Google OpenID Connect with PKCE | No third-party login service to pay for |

[TESTING.md](TESTING.md) lists every check, and [DECISIONS.md](DECISIONS.md) gives the reasons for each choice.

```
app/policy_ai/   API, accounts, ingestion, search, answers, evaluation
web/             Next.js app and browser tests
tests/           Python tests
eval/            question sets and results
scripts/         evaluation, benchmark, seeding
```

More: [architecture](ARCHITECTURE.md) · [security](SECURITY.md) · [runbook](RUNBOOK.md) · [status](STATUS.md) · [roadmap](ROADMAP.md) · [demo script](docs/DEMO_SCRIPT.md) · [changelog](CHANGELOG.md)

MIT licensed. See [LICENSE](LICENSE). The bundled fonts, Instrument Sans and Newsreader, are under the SIL Open Font License.
