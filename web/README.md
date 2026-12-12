# Web app

Next.js 16, React 19 and Tailwind 4. It needs the API running; see the [main README](../README.md).

```bash
npm ci
npm run dev         # http://localhost:3000
npm run lint
npm run typecheck
npm run e2e         # starts its own API and web server
```

| Variable | Default | Purpose |
|---|---|---|
| `API_URL` | `http://127.0.0.1:8011` | Where this server finds the API |
| `MAX_UPLOAD_MB` | `20` | Must match the API |

Both are read when the app is built. The browser only talks to this server, which passes `/api` on.

- `src/app/globals.css`: design tokens and all motion
- `src/components/ui.tsx`: shared components
- `src/components/Entry.tsx`: setup, sign-in and joining
- `src/components/*View.tsx`: one file per screen
- `src/lib/api.ts`: typed API client
