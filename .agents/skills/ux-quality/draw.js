/* Drawing helpers: copy this file beside your page, load it with a plain script tag (or import it, or paste it inline),
   then: const { el, edge, curve, tone } = Draw. No dependencies; works from file:// too.
   Everything returns numbers, path strings or elements; colour comes from the tokens. See references/drawing.md. */
globalThis.Draw = (() => {
  /** Seeded random: the same data always draws the same picture. */
  function random(seed) {
    let s = typeof seed === 'number' ? seed : [...String(seed)].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261);
    return () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }

  /** Create an SVG element with attributes and children: el('g', { fill }, child, child). */
  function el(tag, attributes = {}, ...children) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    node.append(...children.flat());
    return node;
  }

  /** Map a value from one range to another, clamped. */
  const scale = (value, [a, b], [c, d]) => c + (Math.min(1, Math.max(0, (value - a) / (b - a)))) * (d - c);

  const n = v => Math.round(v * 10) / 10;

  /** A smooth path through [x, y] points that never overshoots them. closed: 'loop' joins ends, a number drops to that y (an area). */
  function curve(points, closed) {
    if (closed === 'loop') {
      const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], start = mid(points.at(-1), points[0]);
      return `M${start.map(n)}` + points.map((p, i) => `Q${p.map(n)} ${mid(p, points[(i + 1) % points.length]).map(n)}`).join('') + 'Z';
    }
    // Monotone cubic: smooth through every point, never beyond it, so it is honest for data too.
    const slope = points.slice(1).map((p, k) => (p[1] - points[k][1]) / (p[0] - points[k][0]));
    const lean = points.map((_, k) => { const a = slope[k - 1] ?? slope[k], b = slope[k] ?? a; return a * b <= 0 ? 0 : 2 * a * b / (a + b); });
    let d = `M${points[0].map(n)}`;
    for (let k = 1; k < points.length; k++) { const [x0, y0] = points[k - 1], [x1, y1] = points[k], third = (x1 - x0) / 3; d += `C${n(x0 + third)} ${n(y0 + lean[k - 1] * third)} ${n(x1 - third)} ${n(y1 - lean[k] * third)} ${n(x1)} ${n(y1)}`; }
    return typeof closed === 'number' ? d + `V${closed}H${n(points[0][0])}Z` : d;
  }

  /** Points of a natural edge (hill, shore, crust, fabric): width, base y, height of the relief, roughness 0..1. */
  function edge(width, y, height, seed, rough = .5, steps = 48) {
    const r = random(seed), waves = [1, 2.3, 4.7, 9.1].map((f, i) => [f, r() * 7, rough ** i]), sum = waves.reduce((a, w) => a + w[2], 0);
    return Array.from({ length: steps + 1 }, (_, i) => [i / steps * width, y - height * waves.reduce((a, [f, p, k]) => a + Math.sin(i / steps * f * 6.28 + p) * k, 0) / sum]);
  }

  /** Closed organic outline around a centre: stone, dough, puddle, island. */
  function blob(cx, cy, radius, seed, wobble = .15, points = 9) {
    const r = random(seed);
    return curve(Array.from({ length: points }, (_, i) => { const a = i / points * 6.283, d = radius * (1 + (r() - .5) * 2 * wobble); return [cx + Math.cos(a) * d, cy + Math.sin(a) * d]; }), 'loop');
  }

  /** Evenly scattered positions that do not collide: seeds, stars, people, crumbs. */
  function scatter(count, width, height, gap, seed) {
    const r = random(seed), out = [];
    for (let tries = 0; out.length < count && tries < count * 40; tries++) { const p = [r() * width, r() * height]; if (out.every(q => Math.hypot(p[0] - q[0], p[1] - q[1]) >= gap)) out.push(p); }
    return out;
  }

  /** Point on a circle, 0 = top, turn 0..1 clockwise. Ticks, dials, clocks. */
  const polar = (cx, cy, radius, turn) => [cx + Math.sin(turn * 6.28318) * radius, cy - Math.cos(turn * 6.28318) * radius];

  /** Arc path between two turns (0..1). Stroke it. */
  function arc(cx, cy, radius, from, to) {
    const a = polar(cx, cy, radius, from), b = polar(cx, cy, radius, Math.min(to, from + .9999));
    return `M${a.map(n)}A${radius} ${radius} 0 ${to - from > .5 ? 1 : 0} 1 ${b.map(n)}`;
  }

  /** Isometric projection: real units in, screen units out. box() returns the three visible faces, back to front. */
  const iso = (x, y, z, unit = 1) => [(x - y) * .866 * unit, (x + y) * .5 * unit - z * unit];
  function box(x, y, z, w, d, h, unit = 1) {
    const p = (...c) => iso(...c, unit).map(n).join(' '), face = (...c) => `M${c.map(q => p(...q)).join('L')}Z`;
    return { left: face([x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]), right: face([x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]), top: face([x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]) };
  }

  /** A tone between two tokens: tone('--color-band', '--color-accent', .3). Layers of one family look rich. */
  const tone = (from, to, amount) => `color-mix(in oklab, var(${from}), var(${to}) ${Math.round(amount * 100)}%)`;

  /** Fine paper or film grain over a drawing; append last. strength .04 to .12; x, y for a viewBox that does not start at 0. */
  function grain(width, height, strength = .07, x = 0, y = 0) {
    const id = 'grain' + Math.random().toString(36).slice(2);
    return el('g', { 'pointer-events': 'none', opacity: strength, 'aria-hidden': 'true' },
      el('filter', { id, x: 0, y: 0, width: '100%', height: '100%' }, el('feTurbulence', { type: 'fractalNoise', baseFrequency: .8, numOctaves: 2, stitchTiles: 'stitch' }), el('feColorMatrix', { type: 'saturate', values: 0 })),
      el('rect', { x, y, width, height, filter: `url(#${id})` }));
  }

  /** Move a number smoothly and redraw on the way: tween(old, next, ms, v => draw(v)). Instant under reduced motion. */
  function tween(from, to, ms, draw) {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || document.hidden) { draw(to); return () => {}; }
    const start = performance.now(); let frame;
    const step = now => { const t = Math.min(1, (now - start) / ms); draw(from + (to - from) * (1 - (1 - t) ** 3)); if (t < 1) frame = requestAnimationFrame(step); };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }

  return { random, el, scale, curve, edge, blob, scatter, polar, arc, iso, box, tone, grain, tween };
})();
