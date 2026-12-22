# Drawing: making the signature look good

Weak pictures sink good ideas. Copy `draw.js` beside the page, load it with
`<script src="draw.js"></script>` and compose from parts that already look
right: `const { el, edge, curve, tone, scatter, box, grain, tween } = Draw;`

## What makes a flat drawing look rich

1. **Big and cropped.** Let it bleed off at least one side of its area. A
   complete little picture floating in the middle looks like clip art.
2. **Layers of one colour family.** 5 to 8 layers, each a `tone()` step from
   the last, far = close to the background. Step from
   `--color-bg` towards `--color-text` (inside a band or flood these change
   with it), never towards the other hue: two hues mixed make mud. One other hue appears once, on the
   thing that matters: `--color-pop` on a band, `--color-on-accent`
   on a flood, the accent on paper.
3. **Many small marks from data.** 60 boats, 200 crumbs, 1 tick per minute.
   Quantity with small seeded variation reads as detail.
4. **One light.** Everything lighter on the same side; one soft radial
   gradient behind the focus; at most one cast shadow.
5. **Texture last.** `grain()` at 0.05 to 0.1 takes the plastic away.
6. **Type inside the picture,** aligned to something drawn: a horizon, an edge,
   a tick. Not a caption box on top.
7. **Precise edges.** Round to whole pixels, align to the page grid, two
   stroke weights.

## Recipes

| To show | Build it from |
|---|---|
| Level, amount, tide, stock, budget | `edge()` as the surface, `curve(points, height)` as the body, 4 tonal layers offset in phase, a ruler of ticks at the side; `tween` the level |
| Place, journey, height | 6 `edge()` ridges from pale to deep, route as one accent line, marks by `scatter()` |
| Time of day, shift, season | sky or ground colour mixed by the hour, one `tick` per unit on a line or `polar()` dial, now as the only accent |
| Things in slots: ovens, lockers, shelves, rooms | `box()` in isometric, or a front view at true proportions; light on = occupied |
| People, seats, orders | one mark each on `scatter()` or a jittered grid; colour = state, size = amount |
| Growth, age, quality | concentric `blob()` rings, one per period, thickness = value |
| Parts of a whole | the real object cut into true shares, not a pie |

## Skeleton

```js
const W = 1200, H = 700, svg = document.querySelector('#scene'); // <svg viewBox="0 0 1200 700" preserveAspectRatio="xMidYMax slice">
function draw(level) {                                            // level 0..1, from real data
  const y = scale(level, [0, 1], [H * .85, H * .25]);
  svg.replaceChildren(
    ...[0, 1, 2, 3, 4].map(i => el('path', {
      d: curve(edge(W, y + i * 46, 16 - i * 2, 'layer' + i, .4), H),
      style: `fill:${tone('--color-bg', '--color-text', .42 - i * .09)}` })),
    ...Array.from({ length: 13 }, (_, i) => el('rect', { x: 40, y: H - 40 - i * 48, width: i % 4 ? 14 : 28, height: 3, style: 'fill:var(--color-text)' })),
    grain(W, H));
}
let level = 0;
const show = next => { tween(level, next, 700, draw); level = next; };
```

## Let people touch it

Lay a real control over the drawing, so keyboard and screen reader work free:

```html
<div class="scene"><svg id="scene" aria-hidden="true">...</svg>
  <input type="range" min="0" max="24" step="1" aria-label="Hour" class="over"></div>
<style>
  .scene { position: relative } .over { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: ew-resize; touch-action: pan-y }
  .scene:has(.over:focus-visible) { outline: 2px solid var(--color-focus); outline-offset: 2px }
</style>
```

Echo the value as text next to the drawing (`<output>`), and keep the same
facts available as a list or table.

## Photos

Use real ones the owner has. Crop hard to one subject, one treatment for all
(same warmth, same contrast), never a collage. No suitable photo: draw.
