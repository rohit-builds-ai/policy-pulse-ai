# Design Inspiration Research Log

**Status:** Inspected 2026-12-08. Full observations, adopt/adapt/reject decisions, and attribution are in `docs/DESIGN_RESEARCH.md`. This file is the short-form record required by the design system.

## Sources

### 1. BoardUI — https://www.boardui.com/
- **Pages inspected:** home (`/`) and Components reference (`/components`), both rendered.
- **3–5 observations:** (a) marketing home with one strong headline, single primary CTA, and a dashboard-widget showcase; (b) component library grouped with counts (Foundations 2, Base 49, Charts, Templates) and each component shown as a live sample + one-line description; (c) left sidebar with grouped, collapsible categories and a top-bar theme switch; (d) explicit status words alongside colour (Completed, Failed, In review, Draft, Live); (e) real density: date-range segmented controls, paginated/heatmap data, skeleton-style widgets, disabled states.
- **Relevant:** sidebar + top-bar + dense content structure for a workspace; text-first status; controlled, calm surfaces; command palette pattern.
- **Adopted:** grouped sidebar navigation; top bar with theme/account; status as text+icon+colour; segmented filters; skeleton loading; toast confirmations; primary/secondary/ghost/danger buttons.
- **Adapted:** own small component set on the actual stack (Next.js + Tailwind) following the same conventions; no copy of code, Figma files, or assets. Widget content replaced with HR/policy domain content.
- **Rejected:** the marketing landing as the product UI; fitness-app widget content; the Pro template gallery as a build target.
- **Licence:** no BoardUI code/assets used; patterns only, documented.

### 2. MotionSites MCP — https://motionsites.ai/mcp
- **Page inspected:** `/mcp` landing page (hero, 4-step setup, promo video, footer).
- **Observations:** an MCP-server marketing page for a design asset library; dominated by setup instructions and a video; no design tokens, component states, or motion specs; conventional marketing layout; per-client setup blocks with copy actions.
- **Relevant:** documentation-as-first-class-surface; clear step-based setup; read-only tool descriptions.
- **Adopted:** step-based setup pattern for provider/Docker configuration; read-only effect statements in docs.
- **Adapted:** n/a.
- **Rejected:** visual or motion reference — no usable motion examples exist there.
- **Limitation:** no motion/interaction examples available; motion rules come from `DESIGN_SYSTEM.md` only.

### 3. TOOLS.design MCP — https://www.toools.design/mcp
- **Page inspected:** `/mcp` landing page with sidebar.
- **Observations:** read-only catalogue/search MCP for 2,572 design tools across 18 categories; three tools (search, list categories, get category); dense scannable directory with category counts, quick search, article-style content, code blocks and copy buttons; beta label; disclosure/privacy/security-forward copy.
- **Relevant:** dense reference-directory scanning pattern for Evaluation/Documents; disclosure-forward settings copy; copyable configuration snippets.
- **Adopted:** category counts + scannable rows; disclosure language on data handling; copyable config snippets.
- **Adapted:** same scanning pattern at our scale (not 2,572 items).
- **Rejected:** any use of its catalogue content or implication of affiliation.

## Synthesis

The references support a **calm, dense, information-first enterprise workspace**: grouped sidebar navigation, top-bar context controls, explicit text status, controlled density, and documentation treated as product. Position: **"The evidence desk"** — answer and source side by side, one restrained accent, typographic hierarchy, no decorative excess. Rules from `DESIGN_SYSTEM.md` govern tokens, motion (120–220 ms), focus (2 px ring), AA contrast, 360 px minimum, reduced motion, and no colour-only status.

**Constraint:** no proprietary assets copied; all chrome is original. **Not inspected claim avoided:** all three were reachable and inspected via browser; MotionSites yielded no motion assets.