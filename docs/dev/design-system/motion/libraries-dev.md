# libraries.dev — React UI effect packages

**Site:** https://libraries.dev/  
**Source:** https://github.com/Jakubantalik/Libraries  
**License:** MIT on all five packages. Pro unlocks Studio customization and a parameter-vocabulary skill; runtime still uses the free packages.  
**Requires:** React 18+. Combined weight ~83 KB gzipped. `img-fx` also needs `three`.

Beam and Orb also ship SwiftUI / React Native builds. The others are React-only.

## Packages

| npm | Import | Use when | Do not use when |
| --- | --- | --- | --- |
| `border-beam` | `BorderBeam` | A control or card is *selected / generating / live* | Every card on a grid; static chrome |
| `thinking-orbs` | `ThinkingOrb` | An agent has a named verb (searching, composing, …) | Generic spinners you could do with CSS |
| `liquid-gooey` | `Liquid` + `Liquid.Item` | Pieces must *merge* or a thumb must *trail* | Simple open/close (use transitions.dev) |
| `metal-fx` | metal primitives | A single premium CTA / icon needs chrome | Body text, lists, forms |
| `img-fx` | `ImageGeneration` | An image is literally being generated | Any non-generative loader |

## Thinking orb states

Two sizes only: `64` (avatar) and `20` (inline). Theme `auto` | `dark` | `light`.

| `state` | Reads as |
| --- | --- |
| `working` | particles on tilted orbits |
| `searching` | scan meridian on a dotted globe |
| `solving` | bands scramble, then lock |
| `listening` | waveform through the rings |
| `connecting` | constellation wires itself |
| `weaving` | three strands plait |
| `composing` | undulating multi-band sash |
| `breathing` | slow ring morph |
| `shaping` | circle → triangle → square outline |

Map product status 1:1 onto these verbs. Do not invent a tenth animation.

## Minimal usage (agents: copy the matching block, then stop)

```tsx
import { BorderBeam } from 'border-beam';
<BorderBeam size="md">{children}</BorderBeam>
```

`size`: `md` full border, `sm` compact, `line` bottom-only traveling glow.

```tsx
import { ThinkingOrb } from 'thinking-orbs';
<ThinkingOrb state="searching" size={64} theme="auto" />
```

```tsx
import { Liquid } from 'liquid-gooey';
<Liquid blur={6} contrast={18} fill="#fff">
  <Liquid.Item x={open ? -54 : 0} y={open ? -34 : 0} transition="bouncy">
    {child}
  </Liquid.Item>
</Liquid>
```

Morph is the default (touching items merge). Move is the trailing-surface variant. Dissolve is a modifier, not a third effect.

```tsx
import { ImageGeneration } from 'img-fx';
<ImageGeneration preset="pixels-organic" images={urls} autoReveal>
  <div className="card" />
</ImageGeneration>
```

Presets: `pixels-organic`, `pixels-mechanic`, `sweep-gradient`.

## Agent prompt shape

libraries.dev ships each library as one paste (install line + usage + props). When an agent is asked to add an effect, it should:

1. Confirm the project is React 18+.
2. Install only the one package needed.
3. Wrap existing markup; do not rebuild the component to showcase the effect.
4. Add a `prefers-reduced-motion` branch that renders the child with no overlay.

Demos (not dependencies): beam.jakubantalik.com · orbs.jakubantalik.com · gooey.jakubantalik.com · image.jakubantalik.com
