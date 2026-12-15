# Runbook

## Start and stop

```bash
docker compose up --build --wait    # web on :3000, with the API, PostgreSQL and Qdrant behind it
docker compose down                 # keeps data
docker compose down -v              # deletes everything, including accounts
```

Only the web port is published, and only to this machine. The web server passes `/api` to the API. To run without Docker, see the [README](README.md#try-it).

## Put it on a network

1. Set `SETUP_CODE` and `POSTGRES_PASSWORD` in `.env` before the first start. PostgreSQL keeps the password it was created with, so changing the setting later isn't enough.
2. Put an HTTPS reverse proxy in front of port 3000. Make sure it sends `X-Forwarded-Proto` and allows uploads of `MAX_UPLOAD_MB`.
3. Open the site, create the workspace with the setup code, and invite people.

These steps have not been tried on a real host yet. See also [Before real use](SECURITY.md#before-real-use).

## Host it for free

The API runs on [Render](https://render.com)'s free plan, the web app on [Vercel](https://vercel.com)'s Hobby plan, and the database on [Neon](https://neon.tech)'s free plan. [render.yaml](render.yaml) describes the API. The browser only talks to Vercel, which forwards `/api` to Render, so sign-in cookies stay first-party.

Free plan limits:
- The API sleeps after about 15 minutes without visits, and the first visit after that takes about a minute. The `Keep the API awake` workflow in `.github/workflows/keep-alive.yml` pings `/health/live` every 10 minutes to prevent this; one service running all month stays inside Render's 750 free hours. GitHub can run it late and pauses it after 60 days without commits: re-enable it under **Actions**, or add a free uptime monitor (for example UptimeRobot, every 5 minutes) on the same address. To ping a different address, set the repository variable `API_URL`.
- There is no disk on Render. The database keeps documents, answers and accounts, but the original uploaded files are lost when the API restarts. Downloading the original then fails, and the setup assistant can't reread it.
- Vercel does not document a size limit for forwarded uploads. Large uploads have not been tried there yet.
- Neon's free plan has a storage and compute allowance. See their pricing page for the current numbers.

Steps:

1. Create a Neon project and copy its connection string (Neon console, **Connect**).
2. **API on Render:** choose **New**, then **Blueprint**, and connect `https://github.com/rohit-builds-ai/policy-pulse-ai`. When asked, fill in:
   - `DATABASE_URL`: the Neon connection string.
   - `PUBLIC_URL`: the Vercel address from step 3. If you don't know it yet, put `https://policy-pulse-ai.vercel.app` and correct it later.
   - `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`: from Google, or leave empty.
   - `LLM_API_KEY`: a free Groq key from https://console.groq.com/keys, or leave empty. Without it, answers quote the policy.
   Note the API's address, such as `https://policy-pulse-api.onrender.com`. `/health` there should answer `"status":"ok"`.
   Optional, for semantic search with Gemini's free embeddings: add these under the API's **Environment**, all at once, since the API will not start with the provider set and no key: `EMBEDDING_PROVIDER=openai`, `EMBEDDING_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`, `EMBEDDING_MODEL=gemini-embedding-2`, `EMBEDDING_DIMENSIONS=768` and `EMBEDDING_API_KEY` (from https://aistudio.google.com/apikey). `/health` then shows `"embedding":"gemini-embedding-2"`. The same key also powers the first backup answer model in `LLM_FALLBACK_MODELS`. For the other backups, add `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`, `NVIDIA_API_KEY` and `OPENROUTER_API_KEY` under **Environment**; each is optional, and one left empty is skipped.
3. **Web app on Vercel:** **Add New**, **Project**, import the same repository. Set **Root Directory** to `web` (Vercel detects Next.js), and add the environment variables `API_URL` (the Render address from step 2) and `MAX_UPLOAD_MB` = `20`. Deploy. `API_URL` is read when the app is built: after changing it, redeploy.
4. If the Vercel address differs from `PUBLIC_URL` on Render, correct it there.
5. At Google, add `<Vercel address>/api/google/callback` to the client's redirect addresses.
6. Open `<Vercel address>/admin/signup` straight away and create the workspace: with no `SETUP_CODE`, the first person to do so owns it. To require a code, add `SETUP_CODE` under the API's **Environment** in Render. HR signs in at `/admin`; employees at `/login`. With `GUEST_ACCESS=true` (set in render.yaml), visitors to the main address ask as a guest employee without signing in.

## Turn on Google sign-in

You need a Google account that can create a project in the [Google Cloud console](https://console.cloud.google.com/). The menu names there may change.

1. Create a project and set up its OAuth consent screen. Choose **Internal** if everyone is in your Google Workspace, otherwise **External**. The app asks only for `openid`, `email` and `profile`.
2. Create an OAuth client of type **Web application**.
3. Under **Authorized redirect URIs**, add your address followed by `/api/google/callback`. It must match exactly:
   - on this computer: `http://localhost:3000/api/google/callback`
   - on a server: `https://policies.example.com/api/google/callback`
4. Put the client ID and secret in `.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, and set `PUBLIC_URL` to the address people open.
5. Restart the API. With Docker, run `docker compose up -d`. **Continue with Google** appears on the sign-in, setup and invitation pages.

While an External app is in testing, only the test users you list at Google can sign in. Publish it before inviting others.

Only invited people can join. To let everyone in your Google Workspace join as an employee, set `GOOGLE_SIGNUP_DOMAIN`. Someone who leaves can't sign in with Google once their Google account is suspended, but a session already open lasts up to 14 days, so remove their access here too.

If the secret leaks, create a new one at Google, update `.env`, restart, and delete the old one.

## People

- **Invite:** People, then Invite. Copy each link and send it. Links work once, for 7 days.
- **Forgotten password:** an admin makes a new link for that person on the People page.
- **Someone leaves:** remove their access on the People page. Their sessions end at once.
- **The only admin is locked out:** there is no recovery command yet. Keep two admins.

## Check health

```bash
docker compose exec api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8011/health').read().decode())"
```

Without Docker: `curl http://127.0.0.1:8011/health`.

| Field | Good | Otherwise |
|---|---|---|
| `status` | `ok` | `degraded`: the database is not reachable |
| `checks.vector_store` | `qdrant` | `local-fallback`: Qdrant was not reachable at start, so vectors are in memory |
| `checks.llm` | `mock`, or your provider | Shows configuration only; the provider isn't called |

`/health` returns 200 even when degraded, so alert on `status`. Logs are JSON lines on standard output.

## Problems

| Symptom | Cause and fix |
|---|---|
| The web app can't reach the server | The API is down, or the web app was built with the wrong `API_URL`. That setting is read at build time. |
| Large uploads fail | `MAX_UPLOAD_MB` was raised for the API only. Rebuild the web app with the same value, and check the proxy's limit. |
| "Searched by keyword only" | Qdrant stopped. Start it again; the API reconnects by itself. |
| `local-fallback` when Qdrant is running | It was down when the API started. Restart the API. |
| Google shows `redirect_uri_mismatch` | The address registered at Google differs from `PUBLIC_URL` plus `/api/google/callback`. Check http or https, the port, and the final slash. |
| "Open … to continue with Google" | The site was opened at another address, such as `127.0.0.1` instead of `localhost`. Use `PUBLIC_URL`. |
| "Something went wrong with Google" | See `google_sign_in_refused` in the API log. Often a wrong client secret, or a server clock that is off by more than a minute. |
| Sign-in is paused | Ten failed attempts for that email address. Wait 15 minutes, or restart the API. |
| People are signed out at once | `COOKIE_SECURE=true` without HTTPS. |
| Answers are quotes, not written sentences | The model failed, its free limit ran out, or `LLM_API_KEY` is missing; the app quotes the policy instead. The API log shows `llm_fallback_to_quoting`. |
| A PDF is rejected for too little text | It is probably a scan. Run OCR on it first. |
| Permission denied under `/data` | The volume was created by an older image that ran as root. Run `docker compose run --rm --no-deps --user root --entrypoint chown api -R policy /data`, then start again. |

## Data

- **Rebuild the search index:** restart the API. Both indexes are rebuilt from the database.
- **Back up:** PostgreSQL and the uploads folder. Qdrant can be rebuilt from PostgreSQL.

```bash
docker compose exec -T db pg_dump -U policy policy_pulse > backup.sql
docker compose cp api:/data/uploads ./uploads-backup
```

Restoring a backup has not been rehearsed yet.

## Upgrade and roll back

Back up first. On start, the API creates missing tables and adds missing columns, and never removes any. A 0.1 database keeps its documents, including sample ones, and asks you to create the workspace. Questions from 0.1 belong to nobody, so they appear in no one's history. Replace documents added in 0.1 so that they are split into sections.

Images aren't published or versioned yet. To roll back, restore the earlier code and its backup.
