# Motion catalog — agent-ready UI effects and transitions

**Status:** Reference layer (not an authority). **Ingested:** 2026-09-13 from [libraries.dev](https://libraries.dev/) and [transitions.dev](https://transitions.dev/) (Jakub Antalik). **Precedence:** project tokens/schemas win; `fundamentals/` win on interaction law and reduced-motion; this folder wins only on *which package or recipe to reach for*.

These two sites are a matched pair:

| Source | What it is | What it is not |
| --- | --- | --- |
| [transitions.dev](https://transitions.dev/) | Portable CSS recipes + an installable agent skill | A React component library |
| [libraries.dev](https://libraries.dev/) | Five MIT React effect packages on npm | A motion-token system |

Do not vendor their source into this kit. Point agents at the skill and the npm packages. Copy a recipe into a project only when that project actually uses the pattern.

## Load order

1. Project design schema / tokens (if any).
2. [`../fundamentals/README.md`](../fundamentals/README.md) — hierarchy, states, WCAG, `prefers-reduced-motion`.
3. This file, then only the catalog you need:
   - [`transitions-dev.md`](transitions-dev.md) — CSS recipes + skill commands
   - [`libraries-dev.md`](libraries-dev.md) — React effect packages

## Default policy

- **Motion is a state change, not decoration.** Use a transition when layout, value, or status actually changed. Do not sprinkle effects on idle chrome.
- **One signature effect per surface.** A thinking orb *or* a border beam *or* a shimmer — not all three.
- **CSS first.** Prefer a transitions.dev recipe. Reach for a libraries.dev package only when the effect cannot be an honest CSS transition (liquid merge, WebGL image-gen mosaic, chrome metal).
- **Always ship a static fallback.** Honor `prefers-reduced-motion`. Thinking orbs become a still glyph; beams become a 1px token border; shimmers become opacity.
- **Pro is optional.** Free MIT packages and free recipes are enough. Do not add a paid Studio/Pro dependency to a project unless the user asks.

## Agent ingest (do this in a product repo, not in this kit)

```bash
# Motion skill — Cursor, Claude Code, Codex, Copilot, Gemini CLI
npx skills add Jakubantalik/transitions.dev
npx skills add Jakubantalik/transitions.dev -s transitions-polish

# Optional: drop free CSS recipes into ./transitions/
npx transitions-dev add --free

# React effect packages (only if the project is React 18+)
npm install border-beam thinking-orbs liquid-gooey metal-fx
npm install img-fx three   # img-fx needs three as a peer
```

Skill commands after install: `transitions reveal` · `review` · `apply` · `refine` · `polish`.

Canonical upstream:

- https://github.com/Jakubantalik/transitions.dev
- https://github.com/Jakubantalik/Libraries
