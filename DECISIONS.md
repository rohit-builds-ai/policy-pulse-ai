# Architecture Decision Records

## ADR-001 — Separate relational metadata and vector search
**Decision:** Use Neon PostgreSQL for relational application data and Qdrant for vector embeddings/search.
**Reason:** They solve different data access problems and are complementary.
**Trade-off:** Two services add operational complexity; keep local Docker/dev setup and health checks simple.
**Status:** Accepted. Local default is SQLite (same SQL surface, documented); Docker Compose provides PostgreSQL 16 so the production-shaped path is one environment variable away.

## ADR-002 — Hybrid retrieval
**Decision:** Evaluate BM25 and dense retrieval separately before combining them.
**Reason:** Exact terms, identifiers, and policy names can benefit from lexical search; semantic queries benefit from dense retrieval.
**Status:** Accepted; must be validated with the fixed evaluation set before being claimed better than either baseline.

## ADR-003 — Deterministic demo mode
**Decision:** Provide a no-paid-key demo path.
**Reason:** Recruiters should be able to try the workflow without provisioning a model account.
**Details:** Offline mode uses deterministic hashed TF-IDF embeddings and a clearly labelled extractive answer generator. It is not claimed to match LLM quality; it proves the pipeline, citations, abstention, and evaluation harness. A real provider can be enabled by configuration.

## ADR-004 — Evaluation before the answer model
**Decision:** Build the retrieval and evaluation harness before investing in answer-generation quality.
**Reason:** If retrieval misses the passage, a better generator cannot fix it. A fixed, versioned dataset with baselines makes later improvements measurable.
**Trade-off:** Upfront measurement work; payoff is that no feature ships without a comparison.

## ADR-005 — Storage portability for the offline demo
**Decision:** Use SQLAlchemy with a portable subset of SQL so the same code runs on SQLite locally and PostgreSQL in Docker.
**Reason:** Neon/Postgres is the target, but the demo must run without a hosted account. JSON is used for retrieval diagnostics; no Postgres-specific syntax in domain logic; JSONB only where the driver supports it, with a JSON fallback.
**Trade-off:** Some operational features (e.g. advanced indexing, JSONB operators) are deferred; acceptable for this scale.

## ADR-006 — Evidence-first extractive answers in demo mode
**Decision:** In demo/offline mode, answers are composed from the highest-ranked evidence sentences, with every sentence tied to a citation, rather than free-form generation.
**Reason:** Guarantees that every claim in the demo is traceable to a passage and keeps abstention honest. It also makes the demo deterministic and cheap.
**Trade-off:** Answers are less fluent and cannot synthesise across passages as flexibly as an LLM. Clearly labelled; the provider interface supports real generation later.

## ADR-007 — Reciprocal Rank Fusion for hybrid retrieval
**Decision:** Fuse BM25 and dense rankings with RRF (k=60, weights configurable) rather than score normalisation across two different scales.
**Reason:** RRF is robust to incompatible score ranges, deterministic, and easy to explain; it avoids arbitrary normalisation choices that can mask retrieval problems.
**Trade-off:** It discards calibrated scores; mitigated by returning raw scores in diagnostics and evaluating fusion variants.

## ADR-008 — Explicit abstention thresholds, not model guesswork
**Decision:** Decline when search finds no passage above a score floor, or when the answerer finds no sentence that meets configured thresholds.
**Reason:** Declining must be testable behaviour, not something hoped for from a prompt.
**Trade-off:** A badly set threshold declines questions it could answer. Both kinds of error are measured.
**Status:** Accepted, refined by ADR-012. The original plan was to decide from search scores alone. Those scores did not separate answerable from unanswerable questions, so the decisive check is in the answerer.

## ADR-009 — Bearer tokens, always required
**Decision:** Every data route needs a bearer token, in demo mode too. Use one shared `ACCESS_TOKEN`, or `API_KEYS` to give callers names.
**Reason:** The first version left demo mode open, so one wrong setting could have exposed every document. Single sign-on is out of scope.
**Trade-off:** The web app ships its token to the browser, so this is not user authentication.
**Status:** Superseded by ADR-018. Tokens remain for scripts.

## ADR-010 — Qdrant as the vector store with a local fallback
**Decision:** Qdrant is the default vector store (Docker, or a URL); a deterministic local index fallback exists for runs without Docker, clearly reported in health/stats.
**Reason:** The PRD requires Qdrant; the demo must run anywhere. The fallback must never silently pretend to be semantic retrieval — it is labelled in every response and in the UI.
**Trade-off:** Two code paths to maintain; mitigated by one retrieval interface and tests that assert which backend served a query.

The fallback searches with NumPy. A plain Python loop took 1.6 s (p95) at 2,000 passages; NumPy took 28 ms with identical evaluation scores.

## ADR-011 — Never answer from passages that contain instructions
**Decision:** Drop passages that match prompt-injection patterns before answering, for every provider. Keep the document and flag it.
**Reason:** Telling a model to ignore instructions is not enough, and the quoting answerer could repeat planted text word for word.
**Trade-off:** A real policy that discusses such text can't be quoted from that passage. New wording can avoid the patterns.

## ADR-012 — Require every key word of the question in the evidence
**Decision:** The quoting answerer declines if any key word, after stemming, is missing from all retrieved passages. It then ranks sentences by shared key words, with rare words counting more.
**Reason:** Counting shared words answered a question about one kind of leave with the rule for another. On the near-miss set it wrongly answered 6 of 12.
**Trade-off:** Synonyms cause declines: correct answers on that set went from 12 to 11 of 12, while correct declines went from 6 to 12 of 12. A language model provider does not use this rule.
**Status:** Accepted, refined by ADR-021.

## ADR-013 — Rerank by default
**Decision:** `RERANK_ENABLED=true`, using word overlap.
**Reason:** It has the best ranking scores on the main set (MRR 0.969 against 0.781 without) for about 3 ms more.
**Trade-off:** The set is small, and correct answers are the same with or without it. Compare again with a semantic embedding model.

## ADR-014 — Evaluate the answer the user would see
**Decision:** Score evaluation through the real search and answer path, checking facts, cited documents and declines.
**Reason:** The earlier harness reported accuracy of 1.00 whatever the system answered.
**Trade-off:** One wrong label or missing key fact moves the score. Known cases are listed in `EVALUATION.md` and the set stays frozen.

## ADR-015 — Reject unreadable files without keeping them
**Decision:** Files that fail validation return an error and leave no record. Only failures after validation leave a "failed" document, and uploading the file again replaces it.
**Reason:** The person uploading sees the reason at once, and the library isn't filled with files that were never accepted.
**Trade-off:** There is no history of rejected uploads.

## ADR-016 — Native dialogs, hash navigation, no UI library
**Decision:** Build drawers and dialogs on `<dialog>`, keep each view in the URL hash, and animate with CSS only.
**Reason:** The browser supplies the focus trap, Escape and inert background. Links to views and the Back button work without a router.
**Trade-off:** Browsers without `@starting-style` show dialogs without the opening animation.

## ADR-017 — Keep questions for 30 days
**Decision:** Delete questions, answers and feedback older than `RETENTION_DAYS` when the server starts, then on the first question of each day.
**Reason:** HR questions can be sensitive, and no scheduler is needed.
**Trade-off:** If nobody asks anything, nothing is deleted until someone does. Questions sent to HR are kept, because they are a conversation with a person.

## ADR-018 — Accounts with two roles, built in
**Decision:** People have accounts with a password and are employees or HR admins. Sessions are random tokens in an HttpOnly cookie, stored as hashes. People join through one-time links.
**Reason:** Private history, replies from HR and admin-only documents all need to know who is asking. Built-in accounts work offline and need no outside service.
**Alternatives:** A hosted login service adds a cost and a dependency. Google sign-in was added later (ADR-025).
**Trade-off:** We own password security, and there is no second factor. HR must send links by hand until email is added.

## ADR-019 — One origin, through the web server
**Decision:** The browser calls `/api` on the web server, which passes it to the API. Docker publishes only the web port.
**Reason:** Cookies work without cross-site exceptions, no token reaches the browser, and there is one address to protect.
**Trade-off:** The API address and upload limit are fixed when the web app is built. Every upload passes through two servers.

## ADR-020 — One passage per section
**Decision:** Split documents at headings, and split long sections further.
**Reason:** Fixed-size windows mixed several rules in one passage, which blurred both search and the source shown to the reader.
**Trade-off:** Documents without recognisable headings still fall back to size. Ranking scores now count documents instead of passages, so they can't be compared with earlier ones.

## ADR-021 — A short, one-way list of everyday words
**Decision:** Accept a policy's word as evidence for an employee's word, such as "annual" for "PTO", but not the reverse.
**Reason:** ADR-012 declined ordinary questions because people don't talk like policies.
**Trade-off:** The list is hand-written, English only, and was developed with the evaluation questions in view. Plenty of casual wording is still declined.

## ADR-022 — HR sees gaps, not people
**Decision:** The overview shows unanswered and poorly rated questions without names, and leaves out sensitive ones. HR sees a name only when an employee sends a question to them.
**Reason:** People won't ask honest questions if HR is watching, but HR needs to know what is missing.
**Trade-off:** Wording can still identify someone in a small company. Sensitive topics are found by matching words, so some will be missed.

## ADR-023 — Evaluate on an isolated copy
**Decision:** The quality test in the app builds a temporary index of the fictional documents.
**Reason:** It used to run against live documents, so results changed with every upload and said little.
**Trade-off:** It measures the software, not a company's own policies.

## ADR-024 — An assistant sets up the workspace
**Decision:** After email and password, an assistant replaces the setup form. It picks its next step from the state of the workspace: read, test itself, or ask for the one thing it needs.
**Reason:** The policies already hold most of what a form would ask for, and testing shows HR the gaps before employees find them.
**Safety:** Reading and testing run alone. Names, published answers and invitations need the admin. The password never goes through the conversation. Text aimed at an AI is ignored when looking for facts, and each fact shows the line it came from.
**Model:** Rules choose the steps. A connected model only sorts typed messages. It can't approve, skip or finish, and any value it returns must appear in the message.
**Alternative:** A model that plans every step. It would need a key, behave differently each time, and be harder to test.
**Trade-off:** Without a model, only common phrasings are understood. Names are found by English patterns, so some will be missed or wrong, which is why the admin confirms them.

## ADR-025 — Google sign-in, by invitation
**Decision:** Run OpenID Connect on the server: authorization code flow with PKCE, state and nonce, and full ID token checks with PyJWT. Invited people can use Google without their link. Passwords stay.
**Identity:** The key is Google's `sub`, as Google advises, because addresses change hands. An address connects an existing person only for Gmail or Google Workspace mailboxes, where Google is authoritative, or together with the person's link.
**Joining:** Google proves who someone is, not that they work here, so strangers are refused. `GOOGLE_SIGNUP_DOMAIN` opens it to one Workspace domain, checked by the `hd` claim.
**Attempt state:** Kept in an HttpOnly cookie for ten minutes, so there is no table to fill or clean. The visitor could edit it, so the setup code and link are checked again on return.
**Alternatives:** Google's browser button loads third-party code on the sign-in page. A hosted login service adds a cost and a dependency.
**Trade-off:** Two new dependencies (PyJWT and cryptography). Microsoft and SAML would need their own work.

## ADR-026 — Suggested questions follow the policies
**Problem:** The Ask page's questions were chosen once, at setup. After a policy was replaced, they asked about things it no longer covered.
**Decision:** After any change to the documents, the app picks again in the background. It takes the topics the policies mention most, from a fixed list of everyday questions, and keeps up to four that get a quoted answer.
**Cost:** The check uses the quoting answerer, so it makes no AI model calls and gives the same result every time. At most 12 questions are checked per change.
**HR's own:** Questions HR writes in Settings are kept until HR clears the box.
**Alternative:** Ask a model to write questions from the policies. It would find more topics, but needs a key, costs money on every upload, and its questions would still need checking.
**Trade-off:** Topics outside the list are never suggested, and a question is dropped if its wording doesn't match how the policy puts it.

## ADR-027 — Free hosting on Render and Neon
**Decision:** Both services on Render's free plan, from the repository, with the database on Neon's free plan.
**Reason:** No cost, deploys from GitHub, and one host for web and API, so uploads and slow answers aren't cut off between them.
**Alternative:** The web app on Vercel. Its free plan is fast, but it limits request bodies to about 4.5 MB, below the 20 MB upload limit.
**Trade-off:** Free services sleep when idle and have no disk, so original files are lost on restart. A paid plan with a disk, or object storage for originals, removes that.

## ADR-028 — Quote the policy when the model fails
**Decision:** If the answer model cannot be reached, has no key, or returns nothing usable, the app answers with its quoting answerer instead. A model that reads the passages and finds no answer is not overruled. Evaluation runs never fall back.
**Reason:** The project runs on free plans (Groq's free API, OpenRouter free models). Their daily limits run out and they are sometimes rate-limited; an employee should still get a cited answer.
**Alternative:** Abstain with "couldn't answer", as before. Honest, but it turns a quota into an outage.
**Trade-off:** Some answers are quotes rather than written prose, without a visible label. Each fallback is logged as `llm_fallback_to_quoting`.

## ADR-029 — The web app moves to Vercel
**Decision:** The web app runs on Vercel's Hobby plan; Render keeps only the API (amends ADR-027).
**Reason:** Vercel serves the web app fast and never sleeps, and Render's free hours go to the API alone. `/api` reaches Render through a Next.js rewrite, which Vercel proxies at its edge rather than in a function, so the 4.5 MB function body limit that ADR-027 avoided should not apply.
**Trade-off:** Vercel does not document the body limit for proxied requests, and waits at most 120 seconds for the API, so a sleeping API must wake within that. Large uploads have not been tried there yet.

## ADR-030 — Store remote embeddings in the database
**Decision:** Vectors from a remote embedding model are kept in an `embedding_cache` table, keyed by a hash of model, width and exact text. Passages and questions are embedded once. If the model refuses some passages (Gemini's free plan limits texts per minute), search uses keywords for them and a background top-up retries every 65 seconds until all are embedded. The hosted site uses Gemini's free `gemini-embedding-2` at 768 dimensions.
**Reason:** The search index is rebuilt in memory on every start, and a free host restarts whenever it wakes. Without storage, each wake-up would re-send every policy and use up a free quota.
**Alternative:** Qdrant Cloud as a persistent vector store. It adds a third hosted service for the same gain.
**Trade-off:** Gemini's free tier may use inputs to improve Google's products. Acceptable for this portfolio deployment with public documents; a company deployment should use a paid tier or the offline embedder. Unused cache rows are not cleaned up.

## ADR-031 — A public demo: guests ask at /, HR works at /admin
**Decision:** With `GUEST_ACCESS=true`, a visitor to `/` gets a throwaway guest employee account and can ask at once. HR sets up and signs in at `/admin`. Off by default.
**Reason:** The hosted site is a portfolio demo. A visitor should see the product working, not a setup or sign-in form.
**Alternative:** One shared demo login published in the README. Visitors would then see each other's questions.
**Trade-off:** Guest accounts accumulate in the database (hidden from HR's People list), limited to 20 new guests per address per hour. A company deployment keeps it off.

## ADR-032 — Separate areas for employees and HR
**Decision:** Employees use `/` (`/login`, `/signup`) and HR uses `/admin` (`/admin/signup` creates the workspace). Each area has its own sign-in page, its own Google flow that returns there, and its own dashboard: employees see Ask, My questions and Policies; HR sees Overview, Inbox, Documents, People and Settings. An HR admin can open the employee view from the HR dashboard. Employee self sign-up exists only on a public demo (`GUEST_ACCESS`); a company invites people.
**Reason:** One mixed navigation made HR tools and employee questions compete for the same screen, and a visitor could not tell which door was theirs.
**Trade-off:** Two places to keep consistent. They share one component and one API, so the split is routing and copy, not duplicated logic.

## ADR-033 — No setup code on the public demo
**Decision:** The Render deployment no longer generates `SETUP_CODE`. The first HR person to sign up at `/admin/signup` owns the workspace. The HR sign-up page shows the three steps (sign in, drop in policies, share the link).
**Reason:** HR users are not technical. Copying a value out of a hosting dashboard was the one step that needed IT.
**Trade-off:** Between deploying and setting up, anyone who finds the address could claim the workspace. The owner sets it up immediately after deploying; a company install should keep a setup code (still supported, and recommended in `.env.example`).

## ADR-034 — Keep the free API awake without waking the database
**Decision:** A scheduled GitHub workflow requests `/health/live` every 10 minutes. Render's health check moves from `/health` to `/health/live`.
**Reason:** Render's free plan sleeps after 15 idle minutes and the next visitor waits about a minute. `/health` runs a database query; pinging it, or letting Render check it, around the clock would keep Neon's free compute running all month. `/health/live` answers without the database, so Neon still sleeps between real requests.
**Trade-off:** GitHub runs scheduled jobs late at busy times and pauses them after 60 days without commits, so an occasional cold start can still happen. An external uptime monitor on the same address is the more reliable addition, and needs an account, so it is left to the owner.

## ADR-035 — A list of free answer models before quoting
**Context:** Groq's free plan allowed 100 requests a day for `openai/gpt-oss-120b` on this account (read from its rate-limit headers on 2026-12-16). A day of testing used it up, and every answer after that fell back to quoting, which declines questions asked in everyday words.
**Decision:** `LLM_FALLBACK_MODELS` lists `service:model` entries to ask, in order, when the one before fails or is out of requests. Every service speaks the OpenAI chat format, so one client serves all of them; each has its own key, and a service without one is left out. The deployment order: Gemini 3.5 Flash-Lite (the embedding key), Cloudflare Workers AI `@cf/openai/gpt-oss-120b` (10,000 free neurons a day), NVIDIA NIM `nvidia/nemotron-3-ultra-550b-a55b`, Groq `openai/gpt-oss-20b`, then OpenRouter `google/gemma-4-31b-it:free` (50 free requests a day). A model that answers 429 with a Retry-After over a minute, or 402 (no credit), is skipped until it should be back. `<think>` reasoning some open models print is removed. Quoting stays the last resort, and the chain stops after 30 seconds.
**Alternatives:** Hugging Face's router: on 2026-12-16 every model returned 402, since it bills from account credits; still supported as `hf:`, not in the default list. A paid plan: no budget.
**Trade-off:** Wording varies with the model that answered. Every model gets the same rules and every answer is checked the same way: each sentence must cite a real passage. On 2026-12-16 each model answered three questions about a real policy PDF on its own: Gemini, Cloudflare, NVIDIA and Groq `gpt-oss-20b` passed all three; Groq `gpt-oss-120b` was out of its daily requests and OpenRouter's free Gemma was rate-limited upstream (both had answered correctly earlier that day). NVIDIA's `nemotron-3.5-lightning` was dropped: it spent its whole token budget reasoning and replied with nothing, so an empty reply now passes to the next model. Gemini's free daily limit was not measured.

## ADR-036 — Four React Bits components on the landing page, copied in (reverted)
**Context:** The landing page needed more life than CSS fades give, without a motion library in the bundle or a hero that hides its headline while it animates in. The shadcn MCP was not connected in this session, so components came from the React Bits registry over HTTP (`https://reactbits.dev/r/{name}-TS-TW.json`).
**Decision:** Copy four React Bits components into `web/src/components/reactbits/`: Aurora (a WebGL hero background, hidden from assistive tech), ShinyText (the hero eyebrow), Magnet (the main call to action) and SpotlightCard (the feature cards, pointed at the theme tokens so light and dark mode both work). None needs a dependency and each respects `prefers-reduced-motion`. One change in each: the settings ref is written in `useLayoutEffect` instead of during render, which React 19's `react-hooks/refs` lint rule forbids. Each file names its source and licence in a header comment.
**Licence:** React Bits is MIT with the Commons Clause, which forbids selling the components themselves; using them inside an app is allowed. This project's MIT licence covers its own code; the copied files keep their terms.
**Rejected:** BlurText, FadeContent and AnimatedContent need `motion` or `gsap`, and a blurred-in headline delays the largest contentful paint and the first thing a crawler or a screen reader meets. Mouse interaction on Aurora is off: the hero text sits on it.
**Trade-off:** The copies do not update with the registry; a fix upstream means copying again.
**Reverted (2026-12-16):** The owner preferred the earlier look. The components were removed and the landing page went back to its CSS glows, plain buttons and icon list; the new copy and metadata stayed.

## ADR-037 — One content module for the page, structured data and /llms.txt
**Decision:** The landing copy, FAQ, comparison and stack live in `web/src/content/site.ts`. The page renders them; `page.tsx` builds WebSite, SoftwareApplication, SoftwareSourceCode and FAQPage JSON-LD from them; `/llms.txt` serves them as Markdown for AI assistants. Sign-in pages carry `noindex, follow` and stay crawlable (a robots.txt block hides the noindex tag); robots.txt blocks only `/api/`. The link-preview image is rendered from HTML in Chrome (`web/scripts/make-og.mjs`) with the site's fonts, replacing a Pillow script whose output overlapped.
**Reason:** Search engines and answer engines penalise structured data that disagrees with the visible page; one source keeps them equal. Every number on the page cites its source (Capterra's survey); unmeasured claims such as setup time were removed.
**Trade-off:** `/llms.txt` is a proposal, not a standard; no engine has been shown to read it. It costs one static file.
