# Security

One installation serves one company. It has had no outside security review. Read [Before real use](#before-real-use) before loading real policies.

## Who can do what

| | Employee | HR admin |
|---|---|---|
| Ask, read policies, send questions to HR | Yes | Yes |
| See their own question history | Yes | Yes |
| See someone else's history | No | No |
| See questions sent to HR, with the sender's name | Their own | All |
| See unanswered and poorly rated questions | No | Without names, and without sensitive ones |
| Manage documents, people and settings | No | Yes |

Anyone who can read the server's database can read everything in it.

Leaving names out is not full anonymity. In a small company, the wording of a question can reveal who asked it.

## Threats and defences

| Threat | Defence | Remaining risk |
|---|---|---|
| Someone gets in without an account | Every data route needs a session or token, and admin routes check the role. A test covers the whole route table. | No second factor for passwords. Google accounts use whatever Google requires. |
| Stolen or guessed passwords | Passwords are hashed with scrypt. Ten failed sign-ins for an email address pause it for 15 minutes. | The count is kept in memory per process. Someone could use it to lock a person out for a while. |
| Forged or misdirected Google sign-in | Authorization code flow on the server, with PKCE, state and nonce. The token's signature, issuer, audience and expiry are checked. The return address is fixed in configuration. No Google token is kept, and no access to mail or files is requested. | Whoever controls a person's Google account can sign in as them. |
| Someone gets in through a reused or similar address | People are recognised by Google's permanent ID. An address connects a known person once, and only if Google runs that mailbox or they hold their link. Domain sign-up is off by default and checks Workspace membership, not the address. | Suspending a Google account doesn't end sessions here. |
| Stolen sessions | Cookies can't be read by scripts and last 14 days. Only a hash is stored. Removing access ends sessions. | Anyone holding a valid cookie can use it until it ends. |
| Another site acts for a signed-in user | Same-site cookies, and cross-site requests are refused. | Very old browsers don't send the header that is checked. |
| A stranger sets up a new installation first | `SETUP_CODE` | It is optional, so it must be set before the app is reachable. Ten wrong codes pause setup for 15 minutes, which a stranger could use to delay it. |
| An invitation link reaches the wrong person | Links work once and expire after 7 days. | HR sends them by hand, so the channel matters. |
| Malicious upload | Only admins upload. Type is checked by content, and size is limited, including unpacked DOCX size. Files get generated names. Containers don't run as root. | Bugs in the PDF or DOCX parsers. There is no malware scan or sandbox. |
| A document contains instructions for an AI | Matching passages are never used as evidence (ADR-011). | Detection is by known patterns. The app has no tools to misuse, so the damage is limited to a misleading answer. |
| The setup assistant acts on its own | It only reads and tests by itself. Publishing, naming and inviting need the admin who started setup. Invitation links are never stored in the conversation. | What the admin types is stored with the setup and is not removed automatically. |
| Invented answers | Quoted text must match the passage. A model answer without a valid citation is rejected. | A model can cite a real passage and still misread it. |
| Data in logs | Logs hold ids, counts and error types. Keys and tokens are redacted. | Redaction is by pattern. |
| Data sent to a provider | Off by default. Settings shows when a model is connected. | Once on, questions, passages and messages to the setup assistant go to that provider under its terms. |
| Overload | Limits on requests per person, file size, question length, and provider time and retries. | Limits are counted per process. |
| Vulnerable dependencies or leaked secrets | Versions are locked. CI is set up to run `pip-audit`, `npm audit` and Gitleaks. A test scans for committed keys. | New advisories between runs. |

`ACCESS_TOKEN` and `API_KEYS` are for scripts, and each token has full admin rights. Leave them empty unless you need them.

## Data kept

| Data | Removed |
|---|---|
| Documents, passages and vectors | When the document is deleted |
| Questions, answers, quoted excerpts and ratings | By the person who asked, or after `RETENTION_DAYS` (30). Checked at start, then daily when questions are asked |
| Questions sent to HR, and replies | **Not removed automatically** |
| Names, email addresses, password hashes and Google account IDs | Not removed when access is removed |

An answer that quoted a document stays in the history after that document is deleted, until retention removes it. Backups are yours to manage.

## Before real use

1. Serve it over HTTPS through a reverse proxy that sends `X-Forwarded-Proto`, or set `COOKIE_SECURE=true`.
2. Set `SETUP_CODE` and `POSTGRES_PASSWORD` before the first start.
3. Set up encrypted storage and tested backups.
4. Upload only policies that every employee may read. There are no permissions per document.
5. Decide how long questions to HR are kept, and tell employees. Get legal advice on privacy and employment law where you operate.
6. If you connect an AI provider, agree its data terms first.
7. Commission a security review.

## Rules for contributors

- Never commit `.env`, keys, personal data or confidential documents. `.env.example` holds placeholders only.
- If a key is ever committed or shared, revoke it. Deleting the text is not enough.
- Treat uploaded and retrieved text as data, never as instructions.
- Keep anything that writes to an outside service off by default and behind human approval.
- Don't use this app for decisions about hiring, discipline or eligibility.
