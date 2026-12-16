# Screenshots

Captured from the running app by `web/e2e/screenshots.spec.ts`, using the sample policies of a fictional company. The people shown are made up. To refresh them:

```bash
cd web && SCREENSHOTS=1 npm run e2e -- screenshots
```

`00-landing.png` is a capture of the live landing page at https://policy-pulse-ai-theta.vercel.app (1440 x 860, light theme), taken with Playwright on 2026-12-16.

`banner-dark.png` and `banner-light.png` are the README banner, rendered from HTML with the site's fonts and logo by `web/scripts/make-readme-art.mjs`:

```bash
cd web && PW_CHANNEL=chrome node scripts/make-readme-art.mjs
```

`policy-pulse-film.mp4` is a 52-second narrated film (720p, captions burned in), made on 2026-12-16 from real screenshots of the live demo with the cinematic-film skill. Its voice is generated with Chatterbox TTS; its music and sound effects are synthesised in code. `film-teaser.webp` is a 10-second animated clip from it (24 s to 34.5 s).
