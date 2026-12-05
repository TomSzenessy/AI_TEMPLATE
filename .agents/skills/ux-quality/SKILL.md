---
name: ux-quality
description: "The UI/UX bar for building and reviewing interfaces: the owner's visual-first, borderless, Apple/Google-style look, platform conventions, tokens, every screen state, accessibility, ethical onboarding, and screenshot review at real device sizes. Use whenever a change touches what users see or tap."
pack: product
---

# UX quality

The bar for anything users see or touch. Builders apply it while working; the
`critic` role reviews against it. Project choices live in `docs/design.md`
(from `product-kickoff`); record deliberate deviations there.

## Foundations

- **Platform conventions first:** Apple Human Interface Guidelines on iOS and
  macOS, Material 3 on Android, established web patterns on the web. Deviate
  deliberately and record why.
- **Tokens are the single source:** colours, type, spacing, radius, and motion
  come from one tokens file (the `design-tokens` skill defines its format),
  never ad-hoc values. Check contrast with
  `python3 .agents/skills/design-tokens/contrast.py <tokens file>`.
- **Hierarchy:** one primary action per screen, a consistent spacing scale,
  readable body text (16 px web, Dynamic Type on Apple platforms).

## Default taste: visual first

The owner's look unless `docs/design.md` says otherwise. Read
[`references/visual-first.md`](references/visual-first.md) before designing a
screen (numbers, graph spec, captures).

- **Show, do not tell:** lead with a graph, diagram or live visual; text is a
  1-4 word label, detail behind "More".
- **Specific, with options:** real names and numbers; 2-4 previewable options
  at a decision, the best preselected.
- **Shade, not borders:** depth from surface tiers and soft shadow; no
  outlines, dividers, boxed inputs or one-sided accent borders (focus ring
  excepted).
- **Apple neutrals, Google-clear accents:** the `design-tokens` palette, light
  and dark.
- **An interface:** everything reacts, with satisfying, purposeful motion;
  reduced motion respected.
- **Connected data gets a graph view:** clusters, Colour by, legend as filter.
- **Impress by polish, not volume;** never overcomplicate.
- **Verify visually:** light and dark, every state, mid-transition frames.

## Visual bar: designed, not assembled

- **Build on proven parts:** a component library and one icon set that fit the
  stack (shadcn/ui or Radix with Lucide on the web; native controls with SF
  Symbols or Material Symbols on mobile), styled by the tokens.
- **Rhythm:** a 4 or 8 point scale, three or four type sizes, one accent
  colour, consistent radius and elevation.
- **Real content:** real copy, names and data; never lorem ipsum or framework
  defaults (favicon, titles, starter pages).
- **Redesign options** are real renders with the app's own components and
  tokens, changing only what is in question: screenshot the current page, then
  show several distinct options.
- **Benchmark:** compare your screenshots with `docs/product/research.md`
  references; iterate if yours look out of place.

## Avoid the generic AI look

Defaults a model reaches for when the brief leaves the look free; each needs a
product reason, not habit. A brief in `docs/design.md` wins.

- **Palette:** purple/indigo gradients; near-black with one neon accent and
  glowing edges; warm cream with serif display and terracotta accent. If the
  category alone predicts the look, redo it; pick light or dark from use.
- **Type:** one overused display face (Inter as display, Space Grotesk,
  Fraunces, Playfair, DM Sans), gradient text, an eyebrow above every heading,
  mono type as a "technical" costume, 01/02/03 section numbers.
- **Layout:** rows of same-size icon + heading + text cards, nested cards,
  the big-number hero block, a modal for a task needing no interruption,
  oversized padding.
- **Surface:** any border or divider used to separate things, above all
  one-sided accent borders on cards, alerts and tabs; decorative glass/blur,
  hard offset shadows (outside neobrutalism), maximum rounding, sparkline/ring
  filler instead of content.
- **Text:** paragraphs where a graph, shape or option set would do; a heading
  plus a sentence under every card.
- **Icons:** emoji or unicode glyphs; mixed strokes.
- **Unthemed defaults:** browser selection, caret, scrollbars, focus rings,
  untabulated numerals in data tables; style them from the tokens.
- **Motion:** one entrance animation repeated on every section, or loops that
  carry no state; feedback everywhere, one authored moment per screen.
- **Automated tell check:** run
  `python3 .agents/skills/ux-quality/check_tells.py <tokens.json> [--strict]`
  against `known-tells.json` to flag default AI colours and first-choice fonts
  unless recorded in `allow_tells`.

## Every screen has every state

Empty (previewing the result, with a next action), loading (skeletons over
spinners), error (what happened, how to recover), offline, partial data,
success, long or localized content, permission denied. Happy path only is not
done.

## Accessibility is part of done

WCAG 2.2 AA contrast; touch targets of at least 44 pt (iOS) or 48 dp
(Android); screen-reader labels; logical focus and keyboard order; respect
reduced motion; layouts survive 200% text size; never use colour alone.
Prove large text with a capture at that size: `xcrun simctl ui booted
content_size accessibility-extra-large` (reset `large`), `adb shell settings
put system font_scale 2.0`, or browser zoom 200%.

## Onboarding and user psychology, used ethically

- **Time to value:** the core thing before sign-up; permissions in context,
  with the reason.
- **Lower effort:** progressive disclosure, good defaults, few fields,
  recognition over recall, visible progress.
- **Feedback:** within about 100 ms; optimistic updates where safe; undo over
  confirmation dialogs.
- **Never deceive:** no dark patterns (confirmshaming, hidden costs, forced
  continuity, pre-checked consent, fake urgency or proof). Privacy and cancel
  choices get equal visual weight.

## Copy

Plain and specific; buttons start with a verb; errors say what happened and
what to do next; no blame or jargon.

## Review loop (vision-capable reviewer)

**Audit** is measurable (contrast, states, targets, responsive, performance via
`web-quality`) and fixes nothing; **critique** is judgment (hierarchy, fit,
specificity, cognitive load: more than four visible choices at a decision is a
finding; the `critic` role runs it, not the builder); **polish** fixes both, in
order: blocked or inaccessible tasks, missing states, system drift, visual
detail. Steps 1-2 audit and critique; step 3 polishes.

1. Run `make ui-review` (mechanics in `docs/building.md`) plus the captures in
   `references/visual-first.md` (light and dark, states, motion frames). For
   native apps use the simulator or emulator. Without a browser, say so and ask
   the owner for screenshots; never claim a visual review you did not do.
2. Open every screenshot (you or the vision-capable `critic`) and compare it with
   this list, `docs/design.md`, the approved mockup and the references; count
   borders and words. In the run's entry in `docs/product/ui-reviews.md`, write
   findings and set `Verdict: pass` only when nothing blocks. A passing review
   of the current code closes a UI feature and is required before release.
3. Fix, re-screenshot, and use `parity-check`'s `imgdiff.py --mode pixel` at the
   same viewport and state to catch unintended changes.
4. Walk key flows as a first-time user: count steps to the first value.

**UI UX Pro Max** (`make upstream ID=ui-ux-pro-max-design-intel`): CSVs of
styles, palettes, font pairings, chart types, motion timings and UX rules. Pull
the one for a style, palette, pairing or chart choice `docs/design.md` leaves
open; skip it otherwise. Read as data; never run its
script.

## Done when

You ran the real build and looked at it, every state exists, contrast and
accessibility pass, screenshots were reviewed with no blocker, and deviations
are in `docs/design.md`.

Impeccable (`make upstream ID=impeccable-frontend-polish`): one reference per dimension (typeset, layout, colorize, animate, harden, polish); pull the one a screen failed in review.
