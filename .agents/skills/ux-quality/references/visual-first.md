# Visual-first: the owner's default look

The default for anything users see, unless `docs/design.md` records another
brief. Sections 1-3 and 5-8 are the owner's taste and always apply; the
palette and typeface in section 4 are one theme among many. It exists because the owner's verdict on default model output is "visual
AI slop": walls of text, outlined boxes, same-size card rows, purple gradients.
The reference implementation is the OctoPush panel (`ui/v2/*.js`,
`ui/styles/v2.css` in the owner's OctoPush repo); read it, do not copy its
domain.

The owner's own words, which win over any paraphrase here: everything visual
with graphs, structures, minimal and clean instead of lots of text unless they
want a description; specific and with options; an interface with satisfying
animations; structured; impress me; do not overcomplicate; avoid borders, use
shading for contrast; verify everything visually.

## Implementing a supplied design

Identify the exact frame, variant, viewport and state. If only a screenshot
is available, label inferred interactions and responsive behavior. Match
the design to existing components and tokens before adding any. Treat
generated snippets as reference material. Flag conflicts with accessibility
or project conventions and record the choice. Compare the rendered result
with the same frame at the same size, then exercise the flow at a second
width to catch layout assumptions.

## 1. Show it, then say less

- Lead every screen with a visual: graph, diagram, map, timeline, meter, grid of
  previews. Text labels it; it does not carry it.
- **Text budget:** a label is 1-4 words, a caption one line, nothing needs a
  paragraph. Longer detail sits behind a "More" disclosure or a hover, focus or
  tap card and appears only when asked. Error, empty-state and consent copy is
  exempt from the 4-word label rule (it must say what happened and what to do)
  but stays one or two lines. If a screen reads like a document, redo the screen.
- **Numbers become shapes:** a share is a bar or ring, a trend a line, a state a
  coloured dot with a label, a flow a diagram. Keep the exact number beside it.
- **One idea per screen, one primary action.** Cut until removing more would
  hide something needed.

## 2. Specific, with options

- Use the real names, files, numbers and states of this product, never
  placeholder categories.
- Where the user decides, show 2-4 concrete **visual options** (cards with a
  live preview, a segmented control, swatches), the recommended one preselected
  and marked, each with a one-line consequence. Not a blank text field, not a
  dropdown of ten.
- Every option is previewable before commit (hover, focus or press-and-hold shows the result);
  every choice is undoable.

## 3. Shade, not borders

- **Depth comes from surface tiers:** `bg` (page) < `surface` (card) <
  `surface-2` (well, field, chip) < `surface-3` (pressed, selected track). A
  card is a lighter or darker tier plus a soft two-layer shadow
  (`shadow.rest`), nothing outlined. In dark mode tiers step lighter and the
  shadow nearly vanishes.
- **No** `border`, `outline` as decoration, `<hr>`, divider rules, table grid
  lines, boxed inputs, ring-around-selected, or one-sided accent borders
  (`border-left` on cards, alerts, quotes, active tabs). Separate with gap
  (16-24 px), a tier change, or alignment. Selected = filled accent tint or
  raised tier, not an outline.
- **Touch targets** stay 44 pt (iOS) / 48 dp (Android), 24 px on desktop web, even when the visible
  shape is smaller: a 28 px legend chip gets padding or a larger hit area on
  touch layouts.
- Allowed edges: the keyboard focus ring (2 px accent, 2 px offset), and a
  border that *is* the content (a drawn chart axis, a hull in a graph).
- **Accessibility trade-off:** tier steps are about 1.1:1, so they group but do
  not identify. A control gets found by a filled accent, a visible label, an
  icon, a shadow lift, and a focus ring checked at 3:1. Borderless text fields
  rest on label plus fill plus focus ring; that is judgment, not a checked WCAG
  1.4.11 pass, so record it in `docs/design.md`.
- Quick heuristic scan (it can miss a fake border and flags legitimate
  focus rings, so read each hit and also look at the screenshots):
  `grep -rnE "\bborder(-[a-z0-9]+)*\b|\bring(-[0-9])?\b|outline|0 0 0 1px|<hr|divide-" <ui dir>`
  Each remaining hit is either a focus ring, content, or a bug.

## 4. Colour: house theme or the product's own

- **House theme** (`theme.py new --house`) for utilities, internal tools and
  anything without a brand: Apple system greys rather than warm cream, system
  blue, the system typeface. Vivid `#007aff` with white text is 4.0:1, below
  AA; the tokens hold the checked values.
- **A product with its own identity** takes accent, ground and type voice from
  its concept (`deal.py`, `theme.py new --accent ...`). The rest of this page
  still applies. Ship light and dark; follow `prefers-color-scheme`.
- **One accent.** Semantic colours are exact and few: success, warning,
  danger. Another colour needs a reason.
- **Categorical set** for graphs and legends: the `chart.*` tokens. Marks carry
  direct labels, so they do not need 3:1 alone; colour is never the only
  signal.
- No gradient text, no gradient buttons, no neon glow. Tabular numerals for
  data.

## 5. An interface, not a page: satisfying motion

- Everything reacts: hover changes tier or lifts the shadow, press squashes to
  0.97, toggles slide, counters count up, bars and rings fill, lists reorder
  with FLIP, new items pop in, removed ones collapse.
- Timings come from the `motion` tokens (press about 120 ms, state change 200,
  enter 300); spring only for things that arrive, ease-out for the rest. How
  often a motion is seen decides how much of it to allow
  ([`craft.md`](craft.md#motion)). Stagger lists 30-40 ms per item, capped at
  about 10 items.
- Never show the same number twice (a ring and a bar of one value). Pick the
  one shape that fits.
- Motion shows cause and state (what changed, where it went), never loops for
  decoration. A live process may pulse once per 2 s; nothing else repeats.
- Animate `transform` and `opacity` only. Under
  `prefers-reduced-motion` movement and loops stop; short fades stay, because
  they still explain the change.
- Make it satisfying, not busy: one signature moment per screen (the graph
  settling into clusters, a progress ring completing), the rest is feedback.

## 6. Graph view for anything connected

Use when the data has relationships, hierarchy, dependencies or similarity
(files and imports, agents and tasks, people, pages, embeddings).

- **Force layout with cluster hulls:** nodes settle into soft shaded blobs per
  group, with a caption and a count per cluster, no outlines.
- **Group by** and **Colour by** are two separate switches. Cluster hulls and
  captions stay in every Colour by mode (a neutral tint when the colour means
  something else), so a blob never loses its name. Colour by: cluster,
  type (file extension, entity kind), role (entry, storage, hub, leaf),
  importance (degree ramp), age (recency ramp), live activity. Any property of
  the data qualifies; offer the ones that answer a real question.
- **Legend is a filter:** one chip per category with its count; click hides or
  isolates it. Continuous colourings show a gradient bar with named ends.
- **Semantic zoom:** map (clusters only) to files (labels) to detail; labels
  fade in by zoom and are collision-hidden, hubs labelled first.
- **Hover** dims all but the node and its neighbours; **click** opens a side
  panel with facts and actions; **search** highlights matches and flies the
  camera there; flag overlays (cycles, unused) toggle on demand.
- Node size encodes importance, edge opacity encodes weight. Edges between
  clusters stay faint until a node is hovered or selected; a mesh of grey lines
  is noise. Pan and zoom on
  trackpad, wheel and touch; a fit-to-view control; 60 fps with hundreds of
  nodes (canvas, not DOM).

## 7. Impress, without overcomplicating

- Impress by polish and one clever, legible idea, not by feature count. If a
  feature needs an explanation, show it instead (an empty state that previews
  the result).
- Fewer elements, larger targets, generous gaps, consistent radius from the
  token scale.
- Defer detail: show the summary, reveal on hover, focus, tap or "More".

## 8. Verify visually, every time

You have not reviewed a design you did not look at. For each change:

1. Run `look.mjs` on the real build (`SKILL.md`, step 5): light and dark, phone
   and desktop, measured defects.
2. Screenshot the **states** that matter: empty, loading, error, populated with
   many items, and the hover, pressed, selected and focus states of the new
   controls.
3. Check **motion** by capturing frames mid-transition (for example 0, 120 and
   400 ms after the trigger) or a recording; a still of the end state proves
   nothing about animation. Test once with reduced motion on.
4. Open every screenshot and compare it with sections 1-7: count borders,
   count words, find the one primary action, look for text-only screens.
   Findings go in `docs/product/ui-reviews.md` (see the review loop in
   `SKILL.md`).
5. For a graph, load realistic data (hundreds of nodes, several clusters), not
   a toy set, and test every Colour by mode and the filter legend.
