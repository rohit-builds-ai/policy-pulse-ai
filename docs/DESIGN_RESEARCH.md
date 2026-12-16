# Design Research — Reference Inspection

**Date:** 2026-12-08 · **Inspector:** product/engineering team · **Access:** browser available, all three URLs returned HTTP 200.

This file records what was actually seen. No proprietary assets were copied.

---

## 1. BoardUI — https://www.boardui.com/ (and /components)

**Pages inspected:** the marketing home page and the Components reference page. Both rendered fully.

**Observed (concrete):**
1. Home is a **marketing page**, not a product: a single strong H1, a short subline, one primary CTA, a "Get Pro" conversion action, and a showcase region of dashboard widgets (profile card, steps/sleep/activity cards with a date-range control, a 31-day calendar heatmap, month-over-month figures).
2. The component library page is organised as **three groups with counts**: Foundations (2: Color, Typography), Base (49 components), Charts, plus Templates. Every component is presented as a **live miniature sample next to a name and one-line description**, with a "View X" link.
3. The component set matches an enterprise dashboard: Accordion, Announcement, Avatar, Breadcrumb, Button (primary/secondary/ghost/delete), Button Group, Checkbox (with indeterminate), Chip, Close Button, Command Palette (⌘K), Data Grid / Data Table, File Upload, Input, Modal, Notification, Pagination, Progress, Select, Skeleton, Spinner, Switch, Table, Tabs, Toast, Tooltip, Tree View.
4. Navigation is a **left sidebar with collapsible category buttons** (GETTING STARTED / FOUNDATIONS / BASE / CHARTS / TEMPLATES), each group expandable, with the current page highlighted.
5. **Theme switch is a first-class control** in the top bar (light/dark), and the library demonstrates both. Status language is explicit words: Completed, Waiting, Confirmed, Failed, In review, Draft, Live, Beta, Archived — not colour alone.
6. Typography is used as hierarchy: large display heading, smaller descriptive line, then component-level labels. The marketing page uses a restrained palette with a single accent; the widget samples are dense and information-first rather than decorative.
7. Interaction patterns observed: segmented controls (Day/Week/Month), prev/plus date ranges, disabled states on exhausted controls, keyboard-command palette with grouped actions and shortcut hints.

**Relevant to Policy Pulse AI:**
- The sidebar + top bar + dense content regions structure is exactly right for a workspace with documents, queries, and evaluation.
- The "component as live sample" habit translates to **showing real retrieval/answer states**, not mock static cards.
- Explicit status words (Indexed, Failed, Needs attention, Archived) map directly onto ingestion states.
- Command palette is worth a lightweight version (⌘K for search/jump), not a full build.

**Adopted:** sidebar navigation with grouped sections; top bar with theme/account; status as text + icon + colour; segmented filters; dense tables; skeleton loading; toast confirmations; small-radius, calm surfaces; primary/secondary/ghost/danger button hierarchy.

**Adapted:** BoardUI is a React/Tailwind component kit with a commercial licence model. We implement our own small local component set on the chosen stack (Next.js + Tailwind) following the same conventions, without copying their code or Figma assets. The showcase-widget density is adapted to HR-specific content (corpus health, retrieval quality, answer feedback).

**Rejected:** treating the marketing landing as the product UI; the fitness-app widget content (steps/sleep) as a domain fit; the heavy Pro template gallery as a build target.

**Licence/attribution:** No BoardUI code, assets, or copies are used. BoardUI is referenced only for documented interaction patterns. The app uses its own icons (inline SVG) and system/Inter-type typography.

---

## 2. MotionSites MCP — https://motionsites.ai/mcp

**Page inspected:** the MCP landing page (single scrolling page with a nav, a hero, a 4-step setup section, and a footer).

**Observed (concrete):**
1. It is an **MCP server landing page for a design agency's asset library**, not a product UI or a motion-system reference. The page describes connecting the server to Claude/Claude Code/Cursor/Codex, choosing a design, and building from a real design.
2. The content is dominated by **setup instructions and a promotional video**; there are no design tokens, component states, or motion specs visible.
3. Interaction cues present in the copy: short numbered steps, a "Copy" action per command, and clear grouping by client app. The page itself is a conventional marketing layout.

**Relevant to Policy Pulse AI:** essentially none for visual design. Its only transferable idea is **documentation as a first-class surface** — the way it separates "what it is", "how to connect", and "what the tools do" is a good model for our Settings/provider and evaluation pages.

**Adopted:** clear step-based setup documentation pattern for the Docker/provider configuration section; tool descriptions that state read-only effects (our API/docs do the same).

**Adapted:** n/a.

**Rejected:** using it as a visual or motion reference. It does not contain a motion system, and no animation guidance was taken from it.

**Limitation recorded:** no usable motion/interaction examples were available on this page. The design system's motion rules (120–220 ms, reduced-motion respected, purposeful only) come from `DESIGN_SYSTEM.md`, not from this site.

---

## 3. TOOOLS.design MCP — https://www.toools.design/mcp

**Page inspected:** the MCP landing page with sidebar navigation.

**Observed (concrete):**
1. It is a **catalogue/search MCP server** (2,572 design tools, 18 categories) that answers read-only questions; three tools: search by need, list categories, get a category/shelf.
2. Visual language is a **dense, scannable information directory**: sidebar with category counts, quick search, article-style content with headings, lists, code blocks for connection JSON, and copy buttons.
3. It emphasises **accuracy and provenance** (curated since 2019, editor-vetted, affiliate disclosure, privacy policy) and clearly labels its own beta status.
4. Content is long-form and reference-like, with the tool call names and JSON shown in inline code.

**Relevant to Policy Pulse AI:**
- The **dense reference-directory pattern** fits our Evaluation and Documents screens: counts, filters, scannable rows, and a clear "what this does" line per section.
- The **read-only, disclosure-forward** stance is a good model for the settings/provider page (what is stored, what leaves the environment, how to delete).
- Inline code + copy buttons for connection details maps to API/config display in Settings.

**Adopted:** category/count navigation, dense scannable rows, disclosure language about data handling, copyable configuration snippets.

**Adapted:** the catalogue's scale (2,572 tools) is irrelevant; we use the same scanning pattern for documents and evaluation cases at our own scale.

**Rejected:** any implication that we use or bundle TOOOLS.design's catalogue; no assets, no data, no affiliation.

---

## 4. Synthesis and design position

**What the three references jointly support:** a calm, dense, information-first enterprise workspace; sidebar navigation with grouped sections; explicit text status; a small set of well-behaved controls; and documentation/settings presented with the same care as the product.

**Position for Policy Pulse AI:** "The evidence desk." A neutral, low-glare interface with a strong typographic hierarchy, one restrained accent, and a persistent evidence rail so the answer and its source are never mentally separated. Density is welcome where it aids trust (document status, retrieval scores, evaluation tables), but the answer composer stays uncluttered.

**Design rules adopted from `DESIGN_SYSTEM.md`:** 4/8/12/16/24/32/48/64 spacing; 6 px controls, 10 px cards, 14 px panels; body 14–16 px at 1.45–1.6 line height; 1440 px content max; 120–220 ms motion; 2 px focus ring with offset; WCAG AA; no colour-only status; no glassmorphism/neon; reduced motion respected.

**What is deliberately not borrowed:** BoardUI's commercial component code and Figma assets, MotionSites' promotional layout, and TOOOLS.design's catalogue content. All interface chrome is original implementation.

**Research gap (documented, not hidden):** no motion-specific reference could be inspected beyond MotionSites' marketing page; motion remains governed by the written design system. This should be revisited if a richer motion library becomes available.
## React Bits (2026-12-16)
Studied through its registry (`reactbits.dev/r/*.json`); the shadcn MCP was not connected. Adopted: Aurora, ShinyText, Magnet, SpotlightCard on the landing page only, recoloured with the navy, highlighter-yellow and accent tokens. Adapted: SpotlightCard's surface and border read the theme tokens; refs are written in a layout effect. Rejected: text-reveal and fade components that need `motion` or `gsap`, and anything that hides the headline on load. The app screens keep the design system's own components. Details in DECISIONS.md ADR-036. Later removed at the owner's request; the landing page keeps its earlier look.
