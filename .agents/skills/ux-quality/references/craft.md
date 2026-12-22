# Craft: the numbers behind "looks professional"

Use as a lookup while building. `theme.py` already bakes most of this into the
tokens; these are the decisions that remain yours.

## Hierarchy

Contrast between things *is* the hierarchy: size, weight, position, colour.
Change two of them at once, by a lot. 16 beside 18 px is a mistake; 16 beside
56 px is a decision.

- Rank everything on the screen 1, 2, 3 before styling. One item gets 1.
  Loud 1, normal 2, quiet 3; nothing else is loud.
- Say it with form, not a label: price large and right-aligned needs no
  "Price:"; an arrow between two towns needs no "From" and "To".
- Emphasise by calming the neighbours first; only then raise the item.
- **Signifiers:** grouped = related, filled = pressable, tinted = selected,
  faded = unavailable. If it needs a sentence of instruction, redesign it.

## Type

- One family is enough; two at most (display and text). Six sizes on a site,
  four or five in a tool. In dense tools headings rarely pass 24 px, but the
  one number that matters may be huge.
- 40 px and up: line height 0.95 to 1.1, letter spacing -0.02 to -0.035em.
  20 to 40 px: 1.15 to 1.3, -0.01em. Body: 1.5, 0. Never tighten small text.
- Prose 45 to 75 characters wide, left-aligned. Centre only one short block.
- Numbers that change or align: tabular. Units smaller and quieter than the
  number (`12.4` large, `km` small, same baseline).
- Phones do not get smaller type: body 16 to 17 px there too.

## Space

- 4 px scale. Inside a group 4 to 12, between groups 24 to 32, between
  sections 64 to 128. **The gap between groups is at least twice the gap
  inside them**; that alone replaces most boxes and lines.
- More space above a heading than below it.
- Empty space is where the eye rests; do not fill it. But a large gap that
  separates nothing reads as broken: fix the composition instead.
- Break the grid once, on purpose, for the signature; align the rest strictly.
- Vary the pace of a long page: dense, open, full-bleed. Never the same
  section shape three times.
- Long lists: chunk into groups of three to seven with headings.

## Colour

- About 85% neutral, 10% support, 5% accent. The accent means "act here" or
  "you are here", nothing else. Status colours mean status, nothing else.
- Tint the neutrals slightly towards the accent; on a coloured surface,
  secondary text is a tint of that surface, never grey.
- To be bold, commit: one full-bleed `.band` (deep) or `.flood` (the accent)
  beats ten small coloured pieces; so does bare paper with one huge thing on it. Fields, options and buttons inside it re-colour themselves;
  `.btn.primary` turns `pop` on a band, ink or white on a
  flood. Do not write your own buttons for them.
- Text on a filled status shape: `--color-surface`, never fixed white; the
  fill changes with the scheme.
- **Dark mode is its own design:** no pure inversions. Higher = lighter,
  shadows almost vanish, large fills lose saturation, chips are dim with
  bright text. Photos drop to about 90% brightness.

## Depth, corners, icons, images

- If you notice the shadow, it is too strong. Cards: barely there. Things
  that float above content (menus, sheets): clearly lifted.
- Inner radius = outer radius minus padding. Never a card in a card.
- One icon set, one stroke weight, the size of the text's line height (20 to
  24 px), aligned optically. An icon without a label must be universal
  (search, close, play); otherwise label it.
- Buttons: side padding is twice the top padding.
- **Text on a picture:** never a flat grey veil. A gradient in the picture's
  own dark colour from transparent to about 85% under the text, plus a masked
  blur if the picture is busy. `look.mjs` measures the real pixels.
- No stock filler. No image available? Draw with SVG, canvas or CSS from the
  product's data or the dealt thing. A few precise shapes beat a complex
  clumsy scene; do not hand-draw people or animals unless it is truly good.

## Drawing with SVG that does not look amateur

- Work in one `viewBox` with round numbers; name the few constants (ground
  line, unit, gap) and compute positions from data in a small function.
- Three tones of one hue plus the accent. Light from one side, always.
- Two stroke weights at most; round or square caps, not both.
- Repetition with small variation (50 marks from data) looks rich; five large
  clip-art shapes look poor.
- Text inside SVG scales down with it: put labels in HTML, or keep them at
  12 px or more *as rendered* on a phone.

## Motion

- Ask how often it is seen. Hundreds of times a day or by keyboard: none.
  Often: under 150 ms. Sometimes: 150 to 300 ms. Once (first run, a finished
  goal): up to 800 ms, this is where delight belongs.
- Things enter with ease-out from close by (8 to 16 px, scale 0.96 or more,
  plus opacity), never from scale 0. Leaving is faster than entering.
- Menus grow from their trigger. Sheets follow the finger and can be thrown.
- Animate `transform` and `opacity`; name properties, never `all`.
- Hover effects only under `(hover: hover) and (pointer: fine)`; move a child,
  not the hit area, or it flickers at the edge.
- Reduced motion keeps short fades, drops movement and loops.
- One authored moment per screen, and it shows cause and effect. Content is
  visible without JavaScript or scroll triggers.
