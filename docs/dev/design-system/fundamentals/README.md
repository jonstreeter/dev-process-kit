# Design Fundamentals — universal UI/UX principles (harness-agnostic)

**Status:** Vendored reference layer. **Source:** [TypeUI](https://www.typeui.sh) `skills/fundamentals` ([bergside/typeui](https://github.com/bergside/typeui), MIT, v0.7.1, vendored 2026-08-24). **Precedence:** subordinate to [`../README.md`](../README.md).

Universal design principles that define **why** patterns work, **how** to apply them, and **which** accessibility requirements are non-negotiable. They are design-system-agnostic and apply to every surface — Studio, Mirror, Mobile.

This directory is a **reference layer, not an authority**. Any project-level GUI schema or component contracts govern this project's interfaces. These files fill the gaps the schema deliberately leaves open.

## Precedence

1. **Project-specific design tokens and schemas win** for concrete values and component contracts — palette tokens, typography scales, surface taxonomy, and progressive-disclosure contracts.
2. **These files decide** when the schema is silent — visual hierarchy, spacing rhythm, type scale reasoning, interaction laws, state contracts, motion logic.
3. **Never contradict the schema.** If a principle here conflicts with a schema rule, the schema wins; flag the conflict for §9 governance rather than following the principle.

Accessibility is the one non-negotiable at every level. Where these files cite WCAG, the schema's **WCAG 2.2 Level AA** target and its named criteria (SC 2.5.8 target size 24×24, SC 2.5.7 dragging, SC 2.4.11 focus not obscured) are authoritative — `accessibility.md` cites 2.1/2.2 generally and is the fuller explanation, not a competing target.

## Load order

Read the schema first, then load only the module you need. These files are large (~4,300 lines total); do not read the directory wholesale.

| File | Purpose |
|---|---|
| [ui-principles.md](ui-principles.md) | Visual design — hierarchy, layout rhythm, typography placement, color theory, depth & layering, interaction design, responsive adaptation, component behavior |
| [spacing-principles.md](spacing-principles.md) | 4-point grid, proximity grouping, inner vs outer gaps, vertical/horizontal rhythm, section and component spacing tiers |
| [ux-principles.md](ux-principles.md) | 30 UX laws, button/control state contracts (9 states), hover/active technique palettes, touch targets, cognitive load, feedback loops |
| [typography-principles.md](typography-principles.md) | Type system foundations, modular scale, readability & measure, responsive type, brand tone through type |
| [accessibility.md](accessibility.md) | WCAG compliance detail — contrast, color-as-information, focus visibility, keyboard navigation, motion safety, target sizes, text spacing, semantic structure, ARIA |

For *which* transition or effect package to reach for, read [`../motion/README.md`](../motion/README.md) after this file. Do not load that catalog unless the task is motion, loading, or agent-status UI.

## What these files are NOT

They do not define workflow phases, quality gates, anti-pattern catalogs, or project-specific design tokens. Those live in [`docs/dev/README.md`](../../README.md), [`docs/dev/workflows/`](../../workflows/), and [`docs/dev/reviewers/`](../../reviewers/).

## Upstream

Vendored deliberately: the repo keeps one harness-agnostic copy rather than per-harness plugins or a hosted dependency. TypeUI also publishes a hosted MCP server (`https://mcp.typeui.sh`, OAuth account required) for curated design systems, UI prompts, and layout variations — not installed here, since it is a per-harness network dependency rather than portable content. To refresh this layer, re-copy the five module files from upstream `skills/fundamentals/` and re-check the precedence claims above.

## Curated Reference Library for Design Choices

When exploring UI variations, auditing layouts, seeking pattern precedents, or generating component guidelines, consult these curated external design resources:

### Real-World Patterns & Screen Inspiration
- **[Refero Design](https://styles.refero.design)** — Searchable real-world web/mobile design patterns, style explorations, and product UI flows.
- **[Mobbin](https://mobbin.com)** — Comprehensive library of 600,000+ searchable iOS, Android, and Web product screenshots and interaction flows.

### Iconography & Asset Libraries
- **[Rune Icons](https://www.runeicons.com/)** — Minimalist, modern SVG icon set for clean interface controls.
- **[Lucide](https://lucide.dev/)** — Primary icon set used in Studio components (`StagePanel.tsx`).
- **[Phosphor Icons](https://phosphoricons.com/)** & **[Heroicons](https://heroicons.com/)** — Alternative clean, consistent stroke-based families.

### Motion & Transitions
- **Kit catalog:** [`../motion/README.md`](../motion/README.md) — ingest notes, default policy, and when to use CSS vs a React effect package.
- **[Transitions.dev](https://transitions.dev)** — Copy-paste (and agent-skill) collection of small essential UI transitions. Install with `npx skills add Jakubantalik/transitions.dev`. Still apply `prefers-reduced-motion` and the static-fallback rules in `ui-principles.md` / `accessibility.md`.
- **[Libraries.dev](https://libraries.dev)** — MIT React effect packages for agent UIs: `border-beam`, `thinking-orbs`, `liquid-gooey`, `metal-fx`, `img-fx`. Use one signature effect per surface. Details in [`../motion/libraries-dev.md`](../motion/libraries-dev.md).

### AI Design Systems & DESIGN.md Directories
- **[TypeUI](https://typeui.sh)** — Universal UI/UX foundation, vendored locally in this directory.
- **[Neuform](https://neuform.ai)** — AI design systems and component specifications.
- **[Aura](https://aura.build)** — AI web design and prompt-driven layout generator.
- **[Design MD Supply](https://designmd.supply)** — Curated directory of `DESIGN.md` guidelines and rules for AI coding agents.
- **[DesignMD](https://designmd.me)** — Rulesets and style contracts for AI design pair-programming.
- **[Hyperbrowser Design-MD](https://design-md.hyperbrowser.ai)** — Markdown design system and style guide generator for agentic coding.
- **[Open Design](https://open-design.ai)** — Open-source design system and UI pattern reference for AI development.

### UI Kits, Component Libraries & Interaction Utilities
- **[AICSS](http://aicss.dev)** — UI blocks for AI agent interactions.
- **[UI Kit for AI Products](http://ui.halaska.com)** — UI components for AI products.
- **[Bencho](http://bencho.dev)** — UI blocks for interactive AI experiences.
- **[Built by Designers](http://builtbydesigners.com)** — Showcase of products built by designers.
- **[Torph](http://torph.lochie.me)** — Text morphing library with zero dependencies.
- **[TypeHug](http://typehug.aliszu.com)** — Typography utility for keeping text together.

### Design Engineer Tools (curated directory)
**[Design Engineer Tools](https://designengineer.tools/)** — James Warner's directory of 150+ tools for web design engineers, in 23 categories. The picks below are the ones useful for interface design choices. For the rest (3D, glTF, volumetric, video capture, audio, browsers, desktop apps, AI coding assistants), go to the site.

- **Inspiration:** [60fps](https://60fps.design) (motion-heavy web), [Godly](https://godly.website), [Minimal Gallery](https://minimal.gallery), [Saaspo](https://saaspo.com) (SaaS product UI), [Supahero](https://supahero.io) (hero sections), [Design Spells](https://designspells.com) (micro-interaction details), [Game UI Database](https://gameuidatabase.com) and [HUDS+GUIS](https://hudsandguis.com) (dense/HUD interfaces), [loadmo.re](https://loadmo.re) (loading states), [Same Energy](https://same.energy) (visual similarity search), [Cosmos](https://cosmos.so), [Layers](https://layers.to/explore).
- **Components:** [shadcn/ui](https://ui.shadcn.com) (accessible primitives), [Component Gallery](https://component.gallery) (the same component compared across design systems), [21st.dev](https://21st.dev), [Motion Primitives](https://motion-primitives.com), [React Bits](https://reactbits.dev), [Fancy Components](https://fancycomponents.dev), [NumberFlow](https://number-flow.barvian.me) (animated numbers).
- **Color & motion utilities:** [OKLCH Color Picker](https://oklch.com), [Color.review](https://color.review) (contrast checks), [Easing Functions](https://easings.net), [Easing Editor](https://animejs.com/easing-editor), [Easing Gradients](https://larsenwork.com/easing-gradients/), [SVGOMG](https://jakearchibald.github.io/svgomg/) (SVG optimization).
- **Fonts:** [Fontshare](https://fontshare.com), [Free Faces](https://freefaces.gallery), [UNCUT](https://uncut.wtf), [Fonts In Use](https://fontsinuse.com) (type in real-world context).
- **Design, prototyping & motion tools:** [Figma](https://figma.com), [Penpot](https://penpot.app) (open source), [Framer](https://framer.com), [Paper](https://paper.design), [Rive](https://rive.app), [Jitter](https://jitter.video), [Lottielab](https://lottielab.com), [Theatre.js](https://theatrejs.com).
- **Shaders & visual effects:** [ShaderToy](https://shadertoy.com), [cables](https://cables.gl), [NodeToy](https://nodetoy.co), [Unicorn.studio](https://unicorn.studio).
- **Whiteboarding:** [Excalidraw](https://excalidraw.com), [tldraw](https://tldraw.com).

