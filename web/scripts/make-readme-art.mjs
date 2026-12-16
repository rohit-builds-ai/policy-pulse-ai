/**
 * Renders the README banner in a dark and a light version (docs/assets/banner-dark.png and
 * banner-light.png, 1280x400 at 2x) from HTML in Chrome, with the site's own fonts, logo and
 * colors. Run from web/: `node scripts/make-readme-art.mjs`. Rerun after the headline changes.
 */
import { chromium } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { readFileSync } from "node:fs";
import path from "node:path";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = path.resolve(web, "..", "docs", "assets");
// Inlined as data URLs: a page set from a string cannot load file:// fonts.
const font = (p) => `data:font/woff2;base64,${readFileSync(path.join(web, "node_modules", p)).toString("base64")}`;
const sans = font("@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2");
const serif = font("@fontsource-variable/newsreader/files/newsreader-latin-opsz-normal.woff2");
const icon = readFileSync(path.join(web, "src", "app", "icon.svg"), "utf8");

const THEMES = {
  dark: { bg: "#13223d", ink: "#f1f5fc", muted: "#b4c1d8", line: "#1f3154", glowA: "rgba(255,215,74,.16)", glowB: "rgba(35,83,181,.45)", shadow: "rgba(0,0,0,.35)", card: "#ffffff", border: "transparent" },
  light: { bg: "#f6f7fb", ink: "#13223d", muted: "#4a5872", line: "#d9dfeb", glowA: "rgba(255,215,74,.30)", glowB: "rgba(35,83,181,.14)", shadow: "rgba(19,34,61,.14)", card: "#ffffff", border: "#dde2eb" },
};

const html = (t) => `<!doctype html><html><head><style>
@font-face { font-family: S; src: url(${sans}); font-weight: 400 700; }
@font-face { font-family: N; src: url(${serif}); font-weight: 200 800; }
* { margin: 0; box-sizing: border-box; }
body { width: 1280px; height: 400px; background: ${t.bg}; color: ${t.ink}; font-family: S; position: relative; overflow: hidden; }
.glow { position: absolute; border-radius: 50%; filter: blur(90px); }
.wrap { position: relative; display: grid; grid-template-columns: 1fr 470px; gap: 56px; padding: 0 72px; height: 100%; align-items: center; }
.brand { display: flex; align-items: center; gap: 18px; }
.brand svg { width: 64px; height: 64px; }
.name { font-family: N; font-weight: 600; font-size: 54px; letter-spacing: -0.5px; }
.eyebrow { display: inline-flex; gap: 10px; align-items: center; border: 1px solid ${t.line}; border-radius: 99px; padding: 5px 14px; color: ${t.muted}; font-size: 17px; margin-top: 26px; }
.dot { width: 9px; height: 9px; border-radius: 50%; background: #ffd74a; }
h1 { font-family: N; font-weight: 500; font-size: 40px; line-height: 1.15; margin-top: 16px; letter-spacing: -0.3px; }
h1 mark { background: #ffd74a; color: #13223d; padding: 0 6px; }
.card { background: ${t.card}; color: #101828; border: 1px solid ${t.border}; border-radius: 14px; padding: 22px; box-shadow: 0 26px 50px ${t.shadow}; }
.q { margin-left: auto; width: fit-content; background: #2353b5; color: #fff; border-radius: 12px 12px 3px 12px; padding: 10px 14px; font-size: 16px; }
.a { margin-top: 16px; font-family: N; font-size: 19px; line-height: 1.5; }
.a mark { background: #ffe894; color: #101828; padding: 0 4px; border-radius: 3px; }
sup { color: #2353b5; font-family: S; font-weight: 600; font-size: 12px; }
.src { margin-top: 12px; border: 1px solid #dde2eb; background: #f8f9fc; border-radius: 8px; padding: 10px 12px; font-size: 14px; color: #364152; }
.src b { font-weight: 600; }
</style></head><body>
<div class="glow" style="width:460px;height:460px;right:-120px;top:-220px;background:${t.glowA}"></div>
<div class="glow" style="width:420px;height:420px;left:-160px;bottom:-260px;background:${t.glowB}"></div>
<div class="wrap">
  <div>
    <div class="brand">${icon}<span class="name">Policy Pulse</span></div>
    <span class="eyebrow"><span class="dot"></span>Open-source HR policy assistant</span>
    <h1>HR policy answers, with <mark>the line</mark> they came from</h1>
  </div>
  <div class="card">
    <p class="q">How many casual leaves do I get?</p>
    <p class="a">You are entitled to <mark>8 days of casual leave</mark> per year.<sup>[1]</sup></p>
    <p class="src"><b>HR policy · page 1 · Leave policy</b><br>“Casual leave 8 For personal work. Take up to 2 days at a time…”</p>
  </div>
</div>
</body></html>`;

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
for (const [name, theme] of Object.entries(THEMES)) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 400 }, deviceScaleFactor: 2 });
  await page.setContent(html(theme), { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(out, `banner-${name}.png`) });
  await page.close();
  console.log(`wrote docs/assets/banner-${name}.png`);
}
await browser.close();
