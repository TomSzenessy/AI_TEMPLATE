# Visual-first: the owner's default look

The default for anything users see, unless `docs/design.md` records another
brief. It exists because the owner's verdict on default model output is "visual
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
- **Touch targets** stay 44 pt (iOS) / 48 dp (Android) even when the visible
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

## 4. Palette: Apple neutrals, Google-clear accents

- Neutrals are Apple system greys, not warm cream: light `#f5f5f7` page,
  `#ffffff` cards, `#1d1d1f` ink; dark `#000000` page, `#1c1c1e` cards, `#f5f5f7`
  ink. Ship both themes; follow `prefers-color-scheme`.
- **One UI accent**, system blue (`#0071e3` fill, `#0066cc` as text, `#0a84ff` text
  on dark). Vivid `#007aff` with white text is 4.0:1, below AA; use the
  `design-tokens` values, which are checked.
- **Semantic colours** are exact and few: green done, orange waiting, red
  failed, blue active. A sixth colour needs a reason.
- **Categorical set** for graphs and legends: the 13 `chart.*` tokens (blue,
  green, orange, purple, teal, pink, indigo, yellow, mint, red, cyan, brown,
  grey). Marks sit on a tint and carry direct labels, so these do not need 3:1
  alone; colour is never the only signal.
- One logo-style gradient at most (brand mark); no gradient text, no
  gradient buttons, no neon glow.
- Type is the system face (SF on Apple, Segoe on Windows, Roboto on Android) at
  14-16 px body, weights 400/600/700, tabular numerals for data.

## 5. An interface, not a page: satisfying motion

- Everything reacts: hover lifts (`shadow.lift`, 1-2 px rise), press squashes to
  0.96 with the spring curve, toggles slide, counters count up, bars and rings
  fill, lists reorder with FLIP, new items pop in, removed ones collapse.
- Timings: press 120 ms, state change 250 ms, enter 400 ms; spring
  (`cubic-bezier(.34,1.45,.64,1)`) for things that arrive or press, ease-out
  (`cubic-bezier(.2,.8,.2,1)`) for things that move. Stagger lists 30-40 ms per
  item, capped at about 10 items.
- Never show the same number twice (a ring and a bar of one value). Pick the
  one shape that fits.
- Motion shows cause and state (what changed, where it went), never loops for
  decoration. A live process may pulse once per 2 s; nothing else repeats.
- Animate `transform` and `opacity` only. Honour `prefers-reduced-motion`
  (state changes become instant, not removed).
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
  token scale (11 / 16 / 22).
- Defer detail: show the summary, reveal on hover, focus, tap or "More".

## 8. Verify visually, every time

You have not reviewed a design you did not look at. For each change:

1. Run the real build, then screenshot the changed screens in **light and
   dark**, at a phone (about 390 px) and a desktop (about 1440 px) width.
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
