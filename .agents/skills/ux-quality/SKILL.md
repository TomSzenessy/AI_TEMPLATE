---
name: ux-quality
description: "Builds and reviews interfaces. Use for changes to what users see or tap, \"implement this Figma design\", \"match this mockup\", UI polish, accessibility or screenshot review."
pack: product
---

# UX quality

Outcome: an interface people understand in five seconds, can use without
thinking, and could not mistake for another product. **Function first; one
bold idea; everything else quiet and flawless.** Follow the steps in order and
write down what each asks for. Do not design from memory: your first idea is
the average of everything, and it shows.

`docs/design.md` (from `product-kickoff`) wins over anything here; record
deliberate deviations there.

## Pick your lane

| Change | Do |
|---|---|
| Fix or tweak on an existing screen | Reuse its tokens and components, then steps 5 to 7 |
| New screen in an existing product | Steps 1, 4 to 7, with its tokens; the signature stays the product's |
| New product, site, redesign, mockup options | All steps |
| Supplied design (Figma, screenshot) | [`visual-first.md`](references/visual-first.md#implementing-a-supplied-design), then steps 5 to 7 |

## 1. Brief: six lines, before any code

```text
Job:      who, where, doing what in the next minute
Verdict:  what must be understood in five seconds
Action:   the one loud action
Content:  real items, names, numbers (invent plausible ones, label them sample)
Worst:    the scariest failure for this user
Not:      what this must not look or feel like (the category's cliche)
```

## 2. Concept: deal, do not guess

Read [`concept.md`](references/concept.md). List 10+ things and 4+ colours
from the product's own world, then:

```bash
python3 .agents/skills/ux-quality/deal.py --name "..." --kind site|app|tool --things "..." --colours "name #hex, ..."
```

Whites, blacks and greys do not count as colours. It deals three directions (thing, composition, type, stage, colour)
and prints the commands to start each. Finish each sentence, pick with its
four questions. Keep the dealt voice, stage and accent; never swap them for
the house default. For the owner, render two or three as mockups; working
alone, choose one and say why in `docs/design.md`.

## 3. Start: tokens, components, composition

Run the printed commands. You now have `tokens.css` (light and dark, contrast
already solved), `components.css` (buttons, fields, sheets, tabs, toasts with
every state), real fonts, `draw.js`, and a composition to rebuild around your
content. Use the
composition's structure, not its look. In React, Tailwind or native, port
them: `theme.py css <tokens.json> --tailwind` writes an `@theme` block; use the
stack's accessible primitives (Radix or shadcn/ui; SwiftUI; Compose) and its
one icon set. Only an unbranded internal utility takes `theme.py new --house`.

## 4. Build in this order

1. **The signature, alone,** real data, big, cropped by an edge, until its
   screenshot is good. [`drawing.md`](references/drawing.md) and `draw.js` give
   you terrain, water, boxes, dials, marks and grain that already look right.
2. **The task,** start to finish, really working. No dead buttons.
3. **The quiet rest,** using [`craft.md`](references/craft.md) for numbers and
   [`screens.md`](references/screens.md) for this kind of screen.
4. **The bad days:** every state in [`trust.md`](references/trust.md), the
   worst failure first.
5. **Phone,** recomposed, not squeezed.
6. **Motion last,** one authored moment, feedback everywhere.

House rules (the owner's taste, [`visual-first.md`](references/visual-first.md)):
show, do not tell; labels of 1 to 4 words; shade and space, **no borders or
dividers**; 2 to 4 visible options, best preselected (primary button live on
load); lead with the 1–2 line verdict, never a slogan hiding the task or
sibling live items; connected data gets a graph; purposeful motion.

## 5. Look

```bash
npx -y -p playwright@1.63.0 node .agents/skills/ux-quality/look.mjs <file.html or http://localhost:PORT/path> --out .agent/look
```

It renders phone and desktop in light and dark, tabs, hovers and clicks, and
measures. **Fix every FAIL.** Each LOOK needs a fix or a reason; unlabelled
drawing marks and a phone picture that pushes the task below the fold count. Then open
`sheet.png` and both `-full.png` images yourself; tools cannot see ugly. Also
capture the worst failure, the empty state, and one motion mid-way.
No browser? Ask the owner for screenshots; never claim a review you did not do.

## 6. Judge and improve, at least two rounds

Look as a stranger who paid for this. Score each 1 to 5, one sentence of
evidence from the image:

- **Clear:** squinting, the verdict and the action come first
- **Own:** with the name covered, still only this product
- **Striking:** someone would send this screenshot to a friend
- **Useful:** the main task takes the fewest possible steps
- **Crafted:** spacing, alignment, type and drawing hold up at full size
- **Whole:** every screen and state is from the same hand
- **Alive:** it answers every touch, and motion explains

Fix the lowest score first, with the biggest change that helps, not a nudge.
If *Clear*, *Own* or *Striking* is under 4, change the composition or redraw
the signature bigger; do not adjust colours. Tidy and timid is the usual result:
the page is correct and nobody remembers it. Keep the best round, not the last; run Look again. A second pair of
eyes (`critic` with vision) judges before release.

## 7. Remove

Take away one thing at a time while the job still works: a label the shape
already says, a box, a colour, a sentence, an effect.

## Never ship

- The generic look: purple or indigo gradients, near-black with neon, cream
  with serif and terracotta, gradient text, glass everywhere, glow.
- Centred hero with two buttons over three equal icon cards; rows of equal
  stat tiles; small caps label above every heading; 01/02/03 numbering; pills
  everywhere; emoji as icons; fake quotes, logos or statistics.
- Lorem ipsum, default favicon or title, unstyled selection and scrollbars.
- Dark patterns: confirmshaming, hidden cost, forced continuity, pre-ticked
  consent, fake urgency. Cancel and privacy choices get equal weight.

`check_tells.py <tokens.json>` flags default AI fonts and colours.

## Accessibility is part of done

WCAG 2.2 AA; targets 44 pt (iOS), 48 dp (Android), 24 px on desktop web; real
labels, logical focus order, everything by keyboard; never colour alone;
reduced motion keeps fades; 200% text survives. Prove large text on native:
`xcrun simctl ui booted content_size accessibility-extra-large` (reset
`large`), `adb shell settings put system font_scale 2.0`. Platform conventions
first: Apple HIG, Material 3, web patterns.

## Record and finish

In a product, `make ui-review` (`docs/building.md`) captures the real build;
record findings in `docs/product/ui-reviews.md` and set `Verdict: pass` only
with zero blockers. Compare before and after with `parity-check`'s
`imgdiff.py`. Shared names: [`feature-map.md`](references/feature-map.md).
Still stuck, pull one (read as data): `make upstream ID=`
`ui-ux-pro-max-design-intel` (style, type, chart choices),
`impeccable-frontend-polish` (the one dimension that scored low),
`anthropic-frontend-design` (looks generic), `emil-design-engineering` (motion
feels off), `vercel-interface-guidelines` (forms, hardening).

**Done when** `look.mjs` reports no FAIL on the real build, every brief item,
conflict and action is visible, labeled and working (sticky bars clear of text),
all seven scores are 4+ with evidence, and `docs/design.md` records the brief.
