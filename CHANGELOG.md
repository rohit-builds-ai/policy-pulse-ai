# Changelog

## Unreleased

### Changed
- Rewrote the landing page copy: one claim per section, every number sourced, no setup-time claims that were never measured. New sections on the risk of wrong answers, the four checks behind an answer, the HR follow-up loop and a comparison table.
- Tried four React Bits components on the landing page, then removed them to keep the earlier look; see ADR-036.
- Search and AI metadata from one content module: new title and description, WebSite, SoftwareApplication, SoftwareSourceCode and FAQPage structured data, and `/llms.txt`. Sign-in pages are `noindex, follow` with single titles; robots.txt blocks only `/api/`. See ADR-037.
- New link-preview image, rendered by `web/scripts/make-og.mjs`; `scripts/make_og.py` removed.
- Redesigned the README: a light and dark banner with the logo (rendered by `web/scripts/make-readme-art.mjs`), a 10-second animated teaser and a 52-second film in `docs/assets/`, the full evaluation tables, the free-model spot check, collapsible sections and an FAQ.

## 0.2.0 (2026-12-10)

From a demo to something a company can set up and use.

### Added
- Backup answer models (`LLM_FALLBACK_MODELS`): when Groq's free daily requests run out, Gemini, Cloudflare Workers AI, NVIDIA NIM, a smaller Groq model and OpenRouter's free models are tried in turn before quoting. Each uses its own key and is skipped without one; a model out for the day is skipped until it resets.
- A setup assistant that reads your policies, fills in the workspace, tests itself and asks only for what is missing.
- Sign-up and sign-in with Google, off until configured.
- Suggested questions on the Ask page are picked from the current policies, and change when they do. Questions HR writes stay.
- Uploaded file names lose folder parts written with either slash, on every system.
- A GitHub workflow pings the API every 10 minutes so Render's free plan does not put it to sleep. Render's health check now uses `/health/live`, which leaves the database alone.
- Simpler HR onboarding: a three-step sign-up page, no setup code on the public demo, and HR sign-in on the landing page.
- Separate areas: employees sign in at `/login` (or sign up at `/signup` on a public demo) and use `/`; HR signs in at `/admin` and creates a workspace at `/admin/signup`. Each has its own dashboard.
- Public demo mode (`GUEST_ACCESS`): a landing page at `/`, where visitors start asking as a guest employee without signing in; HR uses `/admin`.
- Remote embeddings (such as Gemini's free `gemini-embedding-2`) are stored in the database, so a restart sends nothing again; if the model fails, search uses keywords. `EMBEDDING_DIMENSIONS` asks for shorter vectors.
- Groq answers use `openai/gpt-oss-120b` (Groq retired Llama 3.3 70B), with `LLM_REASONING_EFFORT` to keep its thinking short.
- When the answer model fails or its free limit runs out, the app quotes the policy instead of giving no answer.
- Embeddings through OpenRouter (or any router that names models like `openai/text-embedding-3-small`) get the right vector size.
- Invitations, sign-in, and employee and HR admin roles.
- Private question history for each person.
- Questions can be sent to HR. Replies reach the employee and can be published as answers.
- An overview for HR: totals, unanswered questions, poor ratings and policies due for review.
- A policy library that employees can read, with titles, replacement and review dates.
- A pointer to a person when a question sounds sensitive.

### Changed
- New design throughout.
- The browser no longer holds an API token. The web server passes requests to the API, whose port Docker no longer publishes.
- Documents are split by section, so answers and sources are more precise.
- Common everyday words, such as "PTO", now match policy wording.
- Superseded documents are no longer searched.
- The quality test uses its own copy of the sample documents.
- Sample policies are optional.

### Fixed
- Signing out left the address at `/#` and kept the page in memory. It now loads the landing page fresh at `/`, for employees and HR, and Back does not return to the signed-in page.
- The home page showed only the landing page after it became server-rendered: "Ask a question now" did not start the demo and signed-in employees could not reach the app. The app is mounted again and renders the landing page first, so the HTML for search engines is unchanged; `/#ask` starts a guest session, and people with a session see a loading state instead of the landing page.
- Answers from gpt-oss were refused as uncited when the model wrote its source markers as 【1】 instead of [1]. Every marker style is now read the same way.
- With one policy document uploaded, the model saw only 2 passages. Free places now go to the same document when no other document competes.
- An answer lost the rest of its last cited sentence. Only sentences after it are dropped now.
- A model answer with no source markers was refused; the policy is now quoted instead, and declined only when the policy does not hold the answer. More ways of saying "the policies don't cover this" are recognised.
- Groq's "slow down" reply was retried after under a second. The app now waits as long as Groq asks, up to 10 seconds.
- Quotes no longer stop at "Pvt.", "Dr." and similar abbreviations.
- Bullet points in PDFs made from Word showed as "�" in quotes.
- Word tables lost their column names ("Casual leave | 8"); each row now names its values ("Leave: Casual leave; Days a year: 8").
- Questions in everyday words found the right policy more often: office timings, company address, stolen laptop, final settlement.
- The message for a scanned PDF no longer mentions OCR; it says to upload the Word file or save it as a PDF again.
- The passage splitter joined separate lines together.
- A policy that mentioned an older one could be marked as superseded itself.
- Question history is now also cleared on servers that never restart.

### Upgrading from 0.1
Your documents are kept. See [Upgrade and roll back](RUNBOOK.md#upgrade-and-roll-back). `NEXT_PUBLIC_API_BASE` and `NEXT_PUBLIC_API_TOKEN` are no longer used, and `ACCESS_TOKEN` is now only for scripts.

## 0.1.0 (2026-12-10)

First complete version. It runs locally; nothing is hosted.

### What it does
- Answers HR policy questions with the source passage highlighted, or says the documents don't cover them.
- Adds PDF, DOCX and TXT documents, which are usable at once and gone from search when deleted.
- Compares four search methods on a fixed question set, with every answer open to inspection.
- Works offline by default, with optional Groq or OpenAI-compatible models, PostgreSQL and Qdrant.

### Fixed since the first working build
- `docker compose up` never became healthy, because the Qdrant check used a tool missing from its image.
- Searches and deletes against a real Qdrant server failed.
- The most recent upload could not be searched until the next change.
- Citations could point to the wrong passage.
- Planted instructions in a document could be quoted as an answer.
- Evaluation always reported 100% accuracy.
- API keys and bearer tokens could appear in logs despite redaction.
- Near-miss questions were answered with the wrong rule half of the time on the test set.

### Changed
- The web app was rebuilt, with light and dark themes, a source drawer, a settings page and phone layouts.
- Containers no longer run as root. If you have an older data volume, see "Permission denied" in the [runbook](RUNBOOK.md#problems).
