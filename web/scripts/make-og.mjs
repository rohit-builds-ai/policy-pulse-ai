/**
 * Renders public/og.png (1200x630), the link-preview image, from HTML in Chrome,
 * with the site's own fonts and colors. Run from web/: `node scripts/make-og.mjs`.
 * Rerun after the headline changes.
 */
import { chromium } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { readFileSync } from "node:fs";
import path from "node:path";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
// Inlined as data URLs: a page set from a string cannot load file:// fonts.
const font = (p) => `data:font/woff2;base64,${readFileSync(path.join(web, "node_modules", p)).toString("base64")}`;
const sans = font("@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2");
const serif = font("@fontsource-variable/newsreader/files/newsreader-latin-opsz-normal.woff2");

const html = `<!doctype html><html><head><style>
@font-face { font-family: S; src: url(${sans}); font-weight: 400 700; }
@font-face { font-family: N; src: url(${serif}); font-weight: 200 800; }
* { margin: 0; box-sizing: border-box; }
body { width: 1200px; height: 630px; background: #13223d; color: #f1f5fc; font-family: S; position: relative; overflow: hidden; }
.glow { position: absolute; border-radius: 50%; filter: blur(90px); }
.wrap { position: relative; display: grid; grid-template-columns: 600px 1fr; gap: 56px; padding: 72px 80px; height: 100%; align-items: center; }
.eyebrow { display: inline-flex; gap: 10px; align-items: center; border: 1px solid #1f3154; border-radius: 99px; padding: 6px 16px; color: #b4c1d8; font-size: 20px; }
.dot { width: 10px; height: 10px; border-radius: 50%; background: #ffd74a; }
h1 { font-family: N; font-weight: 500; font-size: 70px; line-height: 1.04; margin-top: 26px; letter-spacing: -0.5px; }
mark { background: #ffd74a; color: #13223d; padding: 0 8px; }
.sub { margin-top: 24px; font-size: 23px; line-height: 1.45; color: #b4c1d8; }
.url { position: absolute; left: 80px; bottom: 36px; font-size: 19px; color: #b4c1d8; }
.card { background: #fff; color: #101828; border-radius: 14px; padding: 26px; box-shadow: 0 30px 60px rgba(0,0,0,.35); }
.q { margin-left: auto; width: fit-content; max-width: 90%; background: #2353b5; color: #fff; border-radius: 12px 12px 3px 12px; padding: 12px 16px; font-size: 19px; }
.a { margin-top: 22px; font-family: N; font-size: 23px; line-height: 1.5; }
.a mark { background: #ffe894; color: #101828; padding: 0 4px; border-radius: 3px; }
sup { color: #2353b5; font-family: S; font-weight: 600; font-size: 14px; }
.src { margin-top: 16px; border: 1px solid #dde2eb; background: #f8f9fc; border-radius: 8px; padding: 12px 14px; font-size: 16px; color: #364152; }
.src b { display: block; font-weight: 600; margin-bottom: 4px; }
</style></head><body>
<div class="glow" style="width:520px;height:520px;right:-140px;top:-200px;background:rgba(255,215,74,.16)"></div>
<div class="glow" style="width:460px;height:460px;left:-160px;bottom:-240px;background:rgba(35,83,181,.45)"></div>
<div class="wrap">
  <div>
    <span class="eyebrow"><span class="dot"></span>Open-source HR policy assistant</span>
    <h1>HR policy answers, with <mark>the line</mark> they came from</h1>
    <p class="sub">Answers quoted from your own policies. When the policy is silent, it says so and asks HR.</p>
  </div>
  <div class="card">
    <p class="q">Can I take time off when my baby is born?</p>
    <p class="a">Yes. Eligible employees receive <mark>16 weeks of paid parental leave</mark> after the birth or adoption of a child.<sup>[1]</sup></p>
    <p class="src"><b>Leave Policy · page 3 · Parental leave</b>“Eligible employees receive 16 weeks of paid parental leave…”</p>
  </div>
</div>
<p class="url">Policy Pulse · policy-pulse-ai-theta.vercel.app</p>
</body></html>`;

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(html, { waitUntil: "load" });
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: path.join(web, "public", "og.png") });
await browser.close();
console.log("wrote public/og.png");
