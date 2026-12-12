# Design System

## Design intent
Create a calm, credible, high-quality B2B product interface. The UI should feel deliberate and production-minded rather than like a generic AI-chat template. Favor clarity, information hierarchy, readable density, and evidence visibility.

## Research references
- BoardUI — https://www.boardui.com/ — inspect component patterns and interaction conventions.
- MotionSites MCP — https://motionsites.ai/mcp — inspect motion/interaction examples.
- Toools.design MCP — https://www.toools.design/mcp — inspect visual design references and resources.

The coding agent must record actual observations, URLs/pages inspected, and which ideas were adopted/adapted/rejected in `DESIGN_INSPIRATION.md`. If access is unavailable, mark `Not inspected` and do not claim findings.

## Visual principles
- Strong typographic hierarchy; concise page titles and helpful supporting text.
- Neutral, low-noise surfaces with one restrained accent color and clear semantic status colors.
- Use spacing consistently; align cards, tables, forms, and navigation to a grid.
- Prefer useful data visualization and evidence panels over decorative gradients.
- Avoid excessive glassmorphism, neon effects, oversized rounded cards, and gratuitous animation.
- Keep text contrast WCAG AA where practical; never encode status by color alone.
- Use real product copy, realistic but clearly synthetic demo data, and meaningful empty states.

## Tokens (initial defaults; refine after reference review)
- Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64 px.
- Radius: 6 px controls, 10 px cards, 14 px large panels.
- Typography: system/Inter-like sans serif; body 14–16 px; line height 1.45–1.6.
- Layout: desktop content max width 1440 px; responsive side navigation; mobile single-column.
- Motion: purposeful, short transitions (120–220 ms); respect `prefers-reduced-motion`.
- Focus: visible 2 px focus ring with offset; all actions keyboard reachable.

## Required component states
Buttons: default, hover, focus, disabled, loading.
Inputs: default, focus, invalid, disabled, helper text.
Data views: loading, empty, populated, partial, error.
Dialogs: focus trap, Escape handling, clear cancel/confirm actions.
Notifications: success, warning, error, informational; never rely only on color.

## Accessibility and responsive requirements
- Semantic HTML and correct labels.
- Keyboard-only operation for primary workflows.
- Accessible names for icon-only controls.
- Responsive from 360 px upward; no horizontal overflow on core screens.
- Respect reduced motion and adequate touch target sizes.
- Include accessibility checks in the test plan.

## Required screens
Derive the final screen inventory from the PRD. At minimum include: sign-in/demo entry (if auth exists), main workspace, primary workflow, history/detail view, settings/provider status, and useful empty/error states.

## As built (2026-12-10)

Tokens live in `web/src/app/globals.css`; components in `web/src/components/ui.tsx`.

**Idea.** The app speaks in a sans serif (Instrument Sans) and policies speak in a serif (Newsreader), so readers can tell the two apart. A yellow highlighter marks quoted text, and the same yellow marks the current page and the logo. Both fonts are bundled.

**Colour.** Navy sidebar, neutral surfaces and one blue accent. Green, amber and red show status, always with words. Light and dark themes follow the system until the user chooses. Chart colours were checked for colour blindness in both themes.

**Layout.** 256 px sidebar, which becomes a drawer on small screens. HR tools are grouped under their own heading and hidden from employees.

**Setup.** A conversation, not a form. Work the assistant has done is a ticked list, facts appear with their highlighted source, and a fact becomes a field only when it is missing or wrong. A side panel shows the workspace taking shape.

**Screens.** Sign-up, setup assistant, sign-in, join, Ask, My questions, Policies. For HR: Overview, Inbox, Documents, People, Settings.

**Motion.** Each animation explains a change:

| Change | Motion |
|---|---|
| An answer arrives | Rises 6 px over 220 ms; its sources follow 50 ms apart, so the eye moves from claim to evidence |
| A source or document opens | Drawer slides in from the edge over 220 ms, and back out on closing |
| A dialog or the command list opens | Fades and settles over 180 to 220 ms |
| Pointing at a citation | Its source lights up over 120 ms, and the reverse |
| Waiting | Skeleton pulses slowly; the only animation that repeats |

With reduced motion requested, all of it is off.

**Keyboard.** Ctrl or Cmd+K opens commands, Enter asks, Shift+Enter adds a line, Escape closes, and focus returns to where it was.
