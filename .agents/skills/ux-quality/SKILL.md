---
name: ux-quality
description: "The UI/UX bar for building and reviewing interfaces: visual-first minimal structure, tonal shading over borders, Apple/Google-calibrated palettes, interactive graph/structured views, tactile motion, platform conventions, accessibility, and mandatory visual review. Use whenever a change touches what users see or tap."
pack: product
---

# UX quality

The bar for anything users see or touch. Builders apply it while working; the
`critic` role reviews against the same list. Project choices live in
`docs/design.md` (`product-kickoff`) and override nothing silently: record
deliberate deviations there.

## Foundations

- **Platform conventions first:** Apple HIG on iOS/macOS, Material 3 on Android,
  clean web patterns on the web. Deviate deliberately and record why.
- **Tokens are the single source:** colours, tonal surfaces, type, spacing,
  radius, and motion come from one tokens file (`design-tokens`), never ad-hoc
  values. Check contrast with
  `python3 .agents/skills/design-tokens/contrast.py <tokens file>`.
- **Visual-first, minimal text:** show hierarchy and relationships via graphs,
  diagrams, spatial grouping, icons, and scannable controls rather than prose.
  Keep default views crisp; reveal extended descriptions, metadata, and help on
  demand (inspect drawers, tooltips, expandable rows).
- **Hierarchy:** one primary action per screen, consistent 4/8 pt spacing,
  readable body text (16 px web, Dynamic Type on Apple platforms).

## Visual bar: designed, not assembled

- **Tonal shading over borders:** separate regions with layered neutral surface
  tiers (`bg` -> `surface` -> `surface-elevated`) and whitespace instead of
  boxing cards or rows in borders. Reserve visible strokes for form inputs
  (`border-input`) and focus rings (`focus`) where WCAG 3:1 UI contrast needs
  them.
- **Apple / Google-calibrated palette (when open):** crisp neutral surface
  tiers (white + cool-grey in light mode; neutral charcoal in dark mode),
  high-contrast neutral ink, one restrained system-blue accent, and clear
  semantic colours (`design-tokens` ships an AA-checked default).
- **Structured, interactive interfaces:** build usable, domain-specific tools
  with filters, search, view switchers, grouping/sorting, and inspect controls,
  not static summaries or filler chrome. For relational, hierarchical, or
  multi-type data (files, embeddings, entities, dependencies), prefer
  interactive views such as clustered graphs or structured maps with distinct
  categorical colour-coding (`category-*` paired with legends, labels, or
  shapes), cluster controls, and click-to-inspect panels.
- **Satisfying, tactile motion:** responsive spring or ease-out transitions
  (150-250 ms) on state changes, hover/press, expand/collapse, and layout or
  cluster shifts; immediate tap feedback and helpful empty states.
- **Proven parts & real content:** one component library and icon set for the
  stack (shadcn/ui or Radix + Lucide; native controls + SF/Material Symbols),
  3-4 type sizes, consistent radius, and real copy/data (never lorem ipsum).
- **Redesign options & benchmark:** screenshot the current screen first, render
  distinct options with real components and tokens, and compare against
  `docs/product/research.md` references.

## Avoid the generic AI look

Defaults models reach for when a brief leaves the look open; `docs/design.md`
wins when explicit, otherwise eliminate all of these:

- **Borders & surfaces:** box-bordering every card/panel, **one-sided accent
  borders (`border-left` / `border-top` coloured stripes on cards, alerts, or
  callouts)**, decorative glass/blur, hard offset shadows outside neobrutalism,
  max rounding on everything, decorative sparkline/ring filler. Use tonal
  shading, soft tinted fills, or compact badges instead.
- **Text walls & filler:** default-view prose paragraphs, redundant subtitles,
  kickers/eyebrows above every heading, 01/02/03 numbers on non-sequential
  items.
- **Palette clichés:** purple/indigo gradients, near-black neon glow, warm cream
  + serif display + terracotta defaults. Pick light or dark from usage context.
- **Type & layout clichés:** overused display faces (Space Grotesk, Fraunces,
  Playfair, DM Sans, Inter as display), gradient text, mono as "technical"
  costume, repetitive icon+heading+text card grids, nested cards, big-number
  hero-metric blocks, interrupting modals for inline tasks, oversized padding.
- **Icons, defaults, motion:** emoji/unicode icons, mixed stroke weights,
  unthemed selection/carets/scrollbars/focus rings, untabulated table numerals,
  or identical entrance animations pasted onto every section.

## Every screen has every state

Empty, loading (skeletons over spinners), error (cause and recovery), offline,
partial data, success, long/localized content, and permission denied.

## Accessibility is part of done

WCAG 2.2 AA contrast; touch targets >= 44 pt (iOS) or 48 dp (Android);
screen-reader labels; logical focus/keyboard order; respect
`prefers-reduced-motion`; survive 200% text size; never rely on colour alone
(pair categorical/status colours with labels, icons, or shapes). Prove large
text with a capture taken at that size:
`xcrun simctl ui booted content_size accessibility-extra-large` (reset `large`),
`adb shell settings put system font_scale 2.0`, or browser zoom 200%.

## Onboarding, psychology, and copy

- **Time to value & low effort:** act before sign-up when possible; request
  permissions in context with the reason; progressive disclosure, good defaults,
  few fields, recognition over recall, visible progress.
- **Feedback & ethics:** respond within ~100 ms; optimistic updates where safe;
  undo over confirmation modals; zero dark patterns (confirmshaming, hidden
  costs, pre-checked consent, fake urgency); equal weight for privacy/cancel.
- **Copy:** crisp, plain, specific — verbs on buttons; errors state what
  happened and next step; zero prose bloat, blame, or jargon.

## Review loop (vision-capable reviewer)

**Audit** is measurable (contrast, states, targets, responsive, `web-quality`)
and fixes nothing; **critique** is judgment (hierarchy, tonal shading, text
density, visual clarity, cognitive load: >4 visible choices at a decision point
is a finding; run with `critic`, not the builder); **polish** fixes findings in
order: blocked/inaccessible tasks, missing states, system drift, visual detail.

1. Run `make ui-review` (`docs/building.md`) or simulator/emulator captures.
   Without a browser, say so and ask the owner for screenshots; never claim an
   unperformed visual review.
2. Visually inspect every screenshot (you or vision-capable `critic`) against
   this skill, `docs/design.md`, and references: tonal shading (no border
   clutter or one-sided accent stripes), concise text with on-demand details,
   structured/graph clarity with legends, interactive states, and palette
   restraint. Log findings in `docs/product/ui-reviews.md`; set `Verdict: pass`
   only with zero blockers.
3. Fix, re-screenshot, and run `parity-check`'s `imgdiff.py --mode pixel` at the
   same viewport and state to catch regressions.
4. Walk key flows as a first-time user: count steps and time to first value.

**UI UX Pro Max** (`make upstream ID=ui-ux-pro-max-design-intel`): style,
palette, pairing, chart, and motion CSVs when `docs/design.md` leaves a choice
open (read as data, never run its script). **Impeccable**
(`make upstream ID=impeccable-frontend-polish`): one reference per dimension
(typeset, layout, colorize, animate, harden, polish) when a screen fails it.

## Done when

Real build rendered and visually reviewed with zero blockers, tonal shading
replaces border clutter, default views stay visual and concise with details on
demand, every state and a11y check passes, and deviations live in
`docs/design.md`.
