# transitions.dev — portable CSS + agent skill

**Site:** https://transitions.dev/  
**Skill repo:** https://github.com/Jakubantalik/transitions.dev  
**Legacy mirror:** https://github.com/Jakubantalik/transitions-dev  
**License:** free recipes are copy-ready CSS. Pro recipes require a Transitions Pro plan.

Not a component library. Each pattern is namespaced under `t-*` selectors, uses semantic custom properties, documents HTML hooks, and ships a `prefers-reduced-motion` guard.

## Install

```bash
npx skills add Jakubantalik/transitions.dev
npx skills add Jakubantalik/transitions.dev -s transitions-polish
npx transitions-dev add --free          # optional: dump recipes into ./transitions/
npx transitions-dev list
npx transitions-dev add card-resize     # one recipe
```

Pro (only if the user has a plan): `npx transitions-dev skill` and `npx transitions-dev add --pro`.

## Skill commands

| Command | Does |
| --- | --- |
| `transitions reveal` | List the catalog |
| `transitions review` | Scan the repo for ad-hoc durations/keyframes; suggest a catalog fit (read-only) |
| `transitions apply` | Detect context (or take a named slug) and install after confirm |
| `transitions refine` | Map hardcoded values onto the motion-token scale (read-only) |
| `transitions polish` | Same as refine, plus open/close asymmetry, hover in/out, stagger/delay |

Also triggered by phrases like "add a transition", "animate the dropdown", "tokenize my animations".

## Decision tree (pick one)

- Trigger + small floating dot → **notification badge**
- Trigger + surface growing from it → **dropdown** (anchored) or **modal** (centered)
- Surface sliding into a page region → **panel reveal**
- Two screens (list↔detail, step 1↔2) → **page side-by-side**
- Container width/height change → **card resize**
- Number update → **number pop-in** or **spinning counter**
- Label/status swap → **text states swap**
- Icon change in place → **icon swap**
- Form invalid → **error state shake**
- Long load → **skeleton loader and reveal** or **matrix dot loader**
- Agent status line → **thinking states** / **reasoning stream** / **streaming text**
- Image being generated → prefer `img-fx` (libraries.dev), not a CSS shimmer alone

## Free catalog (use these first)

card resize · number pop-in · notification badge · text states swap · menu dropdown · toggle modal · toggle panel · page side-by-side · icon swap · success check · avatar group hover · error state shake · input clear with dissolve · skeleton loader and reveal · texts reveal · tabs sliding · tooltip open/close · 3D tilt · accordion · toast open/close · like button · learn-more hover · checkbox check · spinning counter · toggle · shimmer text · thinking states · reasoning stream · streaming text · matrix dot loader · banner stacking

## Pro catalog (do not copy unless licensed)

confetti burst · gooey plus menu · card stack hover · drag & drop with physics · organic shimmer · image open tilt · spinner to check morph · pro gradient text · delete with smoky dissolve · image generation placeholder

## Kit rules when applying a recipe

1. Paste the snippet; keep the `t-*` namespace. Do not restyle it into project class names until it works.
2. Wire only the documented HTML hooks. Do not invent extra wrappers.
3. Leave the reduced-motion guard intact.
4. If the project already has motion tokens, run `transitions polish` rather than adding a second duration scale.
5. Decorative physics (confetti, smoke, gooey fan) is never the default path.
