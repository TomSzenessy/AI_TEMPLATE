#!/usr/bin/env node
/* Render a page, use it, measure it, and photograph it.
 *
 *   npx -y -p playwright@1.63.0 node .agents/skills/ux-quality/look.mjs <file.html | http://localhost:PORT/path>
 *       [--out .agent/look] [--state storage.json] [--clock 2026-01-02T03:04:05Z] [--click] [--no-shots]
 *
 * FAIL lines are defects: fix all of them (exit code 1). LOOK lines are taste signals: each needs a
 * fix or a reason. Buttons are clicked to find dead ones only on local files, or with --click,
 * because a click on a running app can change real data.
 */
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readdirSync, realpathSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { delimiter, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const VIEWS = { phone: { width: 390, height: 844 }, desktop: { width: 1440, height: 900 } };

function loadPlaywright() {
  // `npx -p playwright` only puts its .bin folder on PATH, so look beside every .bin as well as here.
  const bins = (process.env.PATH || '').split(delimiter).filter(p => /node_modules[\\/]\.bin$/.test(p));
  for (const base of [process.cwd(), ...bins.map(p => resolve(p, '..'))]) {
    for (const name of ['playwright', 'playwright-core', '@playwright/test']) {
      try { return createRequire(join(base, 'x.js'))(name); } catch { /* try the next place */ }
    }
  }
  throw new Error('Playwright not found. Run: npx -y -p playwright@1.63.0 node <this file> <page>');
}

async function launch({ chromium }) {
  const cache = process.env.PLAYWRIGHT_BROWSERS_PATH || (process.platform === 'darwin' ? join(homedir(), 'Library/Caches/ms-playwright') : join(homedir(), '.cache/ms-playwright'));
  const cached = existsSync(cache) ? readdirSync(cache).filter(d => d.startsWith('chromium')).flatMap(d =>
    ['chrome-headless-shell-linux64/chrome-headless-shell', 'chrome-linux64/chrome', 'chrome-linux/chrome', 'chrome-linux/headless_shell']
      .map(p => join(cache, d, p))).filter(existsSync) : [];
  let first;
  for (const options of [{}, { channel: 'chrome' }, ...cached.map(executablePath => ({ executablePath }))]) {
    try { return await chromium.launch(options); } catch (error) { first ??= error; }
  }
  throw new Error(`No browser: run npx playwright install chromium (${String(first.message).split('\n')[0]})`);
}

/* Runs inside the page. Everything measurable without pixels or input. */
function inspect(phone) {
  const found = [], add = (level, rule, el, detail) => found.push({ level, rule, where: el ? name(el) : '', detail });
  const name = el => {
    const text = (el.getAttribute?.('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 36);
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '';
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : cls) + (text ? ` "${text}"` : '');
  };
  const style = el => getComputedStyle(el), px = v => parseFloat(v) || 0;
  const modal = window.lookModal(); // what lies behind it is out of reach
  const shown = el => { if (modal && !modal.contains(el)) return false; const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true }); };
  const all = [...document.body.querySelectorAll('*')].filter(el => !el.closest('svg svg') && shown(el));
  const html = all.filter(el => el instanceof HTMLElement);
  const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = colour => { pen.clearRect(0, 0, 1, 1); pen.fillStyle = '#000'; pen.fillStyle = colour; pen.fillRect(0, 0, 1, 1); const d = pen.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const vivid = ([r, g, b, a]) => a > .6 && Math.max(r, g, b) - Math.min(r, g, b) > 60;

  // Structure and names
  if (!document.title.trim()) add('FAIL', 'title', null, 'give the page a <title>');
  if (!document.documentElement.lang) add('FAIL', 'lang', null, 'set lang on <html>');
  if (/user-scalable\s*=\s*no|maximum-scale\s*=\s*1\b/.test(document.querySelector('meta[name=viewport]')?.content || '')) add('FAIL', 'zoom blocked', null, 'remove user-scalable=no / maximum-scale from the viewport tag');
  const h1 = [...document.querySelectorAll('h1')].filter(el => el.checkVisibility({ visibilityProperty: true })); // one for screen readers only counts too
  if (h1.length !== 1) add('FAIL', 'h1', null, `${h1.length} visible h1; a page has exactly one`);
  for (const el of document.querySelectorAll('[data-slot]')) if (shown(el)) add('FAIL', 'empty slot', el, 'a composition placeholder is still here: build the real thing and remove data-slot');
  for (const img of document.images) {
    if (!img.hasAttribute('alt')) add('FAIL', 'image without alt', img, 'describe it, or alt="" when decorative');
    if (shown(img) && img.complete && !img.naturalWidth) add('FAIL', 'broken image', img, img.src.slice(0, 80));
  }
  // A drawing people must read: its bars, ticks and colours need words where they are, not wallpaper.
  const ink = el => {
    if (el.matches('svg')) return el.querySelectorAll('path, rect, circle, ellipse, line, polyline, polygon, use').length;
    try {
      const ctx = el.getContext('2d');
      if (!ctx) return 1;
      const w = el.width, h = el.height;
      if (!w || !h) return 0;
      const rows = Math.max(1, Math.floor(262144 / w));
      for (let y = 0; y < h; y += rows) {
        const data = ctx.getImageData(0, y, w, Math.min(rows, h - y)).data;
        for (let i = 3; i < data.length; i += 4) if (data[i]) return 1;
      }
      return 0;
    } catch { return 1; }
  };
  const painted = t => {
    const s = style(t);
    const fillAlpha = s.fill && s.fill !== 'none' ? rgba(s.fill)[3] * (s.fillOpacity === '' ? 1 : parseFloat(s.fillOpacity)) : 0;
    const strokeAlpha = s.stroke && s.stroke !== 'none' && px(s.strokeWidth) > 0 ? rgba(s.stroke)[3] * (s.strokeOpacity === '' ? 1 : parseFloat(s.strokeOpacity)) : 0;
    return fillAlpha > .05 || strokeAlpha > .05;
  };
  const inked = el => [...el.querySelectorAll('text, tspan')].filter(t => [...t.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && shown(t) && painted(t)).length;
  const overlap = (a, b) => {
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return w > 1 && h > 1 && w * h > Math.min(a.width * a.height, b.width * b.height) * .12;
  };
  for (const pic of document.querySelectorAll('svg, canvas')) {
    if (!shown(pic) || pic.closest('[aria-hidden="true"], [role="presentation"], button, a, label')) continue;
    const box = pic.getBoundingClientRect();
    if (box.width * box.height < innerWidth * innerHeight * .04 || !ink(pic) || (pic.matches('svg') && inked(pic))) continue;
    const labels = [...document.body.querySelectorAll('*')].filter(el => el !== pic && !pic.contains(el) && !el.contains(pic)
      && el.children.length === 0 && el.textContent.trim() && shown(el) && overlap(box, el.getBoundingClientRect()));
    if (!labels.length) add('LOOK', 'unlabelled marks', pic, 'the drawing has marks but no visible label: say what each bar, tick or colour means where it is, or hide it as decoration');
  }
  const labelled = el => (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title || el.labels?.length || el.textContent.trim() || el.querySelector?.('img[alt]:not([alt=""]), svg title, [aria-label]') || (/submit|reset|button/.test(el.type) && el.value));
  const controls = html.filter(el => el.matches('a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=tab], [role=switch], [tabindex="0"]'));
  for (const el of controls) {
    const field = el.matches('input, select, textarea') && !/submit|reset|button/.test(el.type);
    if (field ? !(el.labels?.length || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')) : !labelled(el)) add('FAIL', 'no name', el, field ? 'add a visible <label for>; a placeholder is not a label' : 'icon-only control: add aria-label');
    if (field && phone && !/checkbox|radio|range|color|file/.test(el.type) && px(style(el).fontSize) < 16) add('FAIL', 'input under 16px', el, 'phones zoom the page on focus; use 16px or more');
    const inline = el.matches('a') && style(el).display === 'inline';
    let r = el.getBoundingClientRect();
    if (inline || el.disabled || r.bottom + scrollY <= 0 || r.right <= 0) continue; // a parked skip link is not a target yet
    const label = el.closest('label') || el.labels?.[0];
    if (/checkbox|radio/.test(el.type) && label && shown(label)) { const l = label.getBoundingClientRect(); r = { width: Math.max(r.width, l.width), height: Math.max(r.height, l.height) }; }
    const need = phone ? 44 : 24;
    const slack = phone ? 4 : .5; // 44 is a platform guideline; one pixel under it hurts nobody
    if (r.width < need - slack || r.height < need - slack) add('FAIL', 'small target', el, `${Math.round(r.width)}x${Math.round(r.height)}, needs ${need}x${need} at this width: add padding`);
  }
  for (const a of document.querySelectorAll('a[href^="#"]')) {
    const raw = a.getAttribute('href').slice(1); let id = raw; try { id = decodeURIComponent(raw); } catch { /* a stray % is part of the id */ }
    if (/^[/!]/.test(raw) || window.lookHeard?.routes) continue; // a hash route, not an anchor
    if (shown(a) && (!id || !document.getElementById(id)) && id !== 'top') add('FAIL', 'dead link', a, `href="#${id}" leads nowhere`);
  }

  // Layout breaks
  const wide = document.documentElement.scrollWidth;
  if (wide > innerWidth + 1) {
    const guilty = html.filter(el => el.getBoundingClientRect().right > innerWidth + 1 && ![...el.children].some(c => c.getBoundingClientRect().right > innerWidth + 1))[0];
    add('FAIL', 'sideways scroll', guilty, `page is ${wide}px wide in a ${innerWidth}px window; wrap, shrink, or add min-width: 0`);
  }
  // The part of a box that its scrolling or clipping ancestors let through.
  const clip = (el, r) => {
    let { left, top, right, bottom } = r;
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      const s = style(e), b = e.getBoundingClientRect();
      if (s.overflowX !== 'visible' && s.display !== 'inline') { left = Math.max(left, b.left); right = Math.min(right, b.right); }
      if (s.overflowY !== 'visible' && s.display !== 'inline') { top = Math.max(top, b.top); bottom = Math.min(bottom, b.bottom); }
      if (s.position === 'fixed') break;
    }
    return { left, top, right, bottom, width: right - left, height: bottom - top, whole: bottom - top > r.height * .6 };
  };
  const texts = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    const el = node.parentElement;
    if (!node.data.trim() || !el || !shown(el) || el.closest('script, style, noscript, .sr-only')) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const rects = [...range.getClientRects()].filter(r => r.width > 2 && r.height > 2);
    const seen = rects.map(r => clip(el, r)).filter(r => r.width > 2 && r.height > 2);
    if (seen.some(r => r.bottom + scrollY > 0 && r.right > 0)) texts.push({ el, rects, seen: seen.filter(r => r.whole), data: node.data.trim(), size: px(style(el).fontSize) });
  }
  for (const el of html) {
    const s = style(el);
    if (!texts.some(t => t.el === el) || s.display === 'inline') continue;
    const hides = /hidden|clip/;
    if (hides.test(s.overflowX) && s.textOverflow !== 'ellipsis' && el.scrollWidth > el.clientWidth + 2) add('FAIL', 'cut-off text', el, 'let it wrap or shrink');
    else if (hides.test(s.overflowY) && !px(s.webkitLineClamp) && el.scrollHeight > el.clientHeight + 4) add('FAIL', 'cut-off text', el, 'its box is shorter than its text');
  }
  const fixed = html.filter(el => /fixed|sticky/.test(style(el).position));
  const free = texts.filter(t => !t.el.closest('[aria-hidden="true"]') && !fixed.some(f => f.contains(t.el)));
  const scrolls = el => { for (let e = el; e && e !== document.body; e = e.parentElement) if (/auto|scroll|hidden|clip/.test(style(e).overflowX)) return true; return false; };
  const jammed = free.filter(t => t.el instanceof HTMLElement && t.size < 60 && t.rects.some(r => r.left < 8 && r.right > 0 || r.right > innerWidth - 6 && r.left < innerWidth) && !scrolls(t.el));
  if (jammed.length) add('FAIL', 'text at the edge', jammed[0].el, `${jammed.length} pieces touch the side of the window: give the page side padding of 16px or more`);
  // Text sliced by a box that hides its overflow. Cut on the left it can never be reached; on the right it may be a peeking card.
  const sliced = texts.filter(t => t.size < 60).map(t => {
    for (let e = t.el; e && e !== document.body; e = e.parentElement) {
      const s = style(e), box = e.getBoundingClientRect();
      if (s.overflowX === 'visible' || s.textOverflow === 'ellipsis') continue;
      const side = t.rects.some(r => r.left < box.left - 3 && r.right > box.left + 2) && e.scrollLeft < 1 ? 'left'
        : /hidden|clip/.test(s.overflowX) && t.rects.some(r => r.right > box.right + 3 && r.left < box.right - 2) ? 'right' : '';
      if (side) return { ...t, side };
      if (/auto|scroll/.test(s.overflowX)) return null;
    }
  }).filter(Boolean);
  for (const side of ['left', 'right']) {
    const hit = sliced.find(t => t.side === side);
    if (hit) add(side === 'left' ? 'FAIL' : 'LOOK', 'cut-off text', hit.el, `"${hit.data.slice(0, 20)}" is sliced on the ${side} by a box that hides its overflow`);
  }
  let clashes = 0;
  for (let i = 0; i < free.length && clashes < 4; i++) for (let j = i + 1; j < Math.min(free.length, i + 60); j++) {
    const hit = free[i].seen.some(a => free[j].seen.some(b => {
      // Line boxes of tight display type overlap harmlessly, so compare only the middle of each, where the glyphs are.
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom - a.height * .24, b.bottom - b.height * .24) - Math.max(a.top + a.height * .24, b.top + b.height * .24);
      return w > 4 && h > Math.min(a.height, b.height) * .2;
    }));
    if (hit) { clashes++; add('FAIL', 'text on text', free[i].el, `collides with ${name(free[j].el)}`); break; }
  }

  // Taste signals
  const fold = el => { const r = el.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0; }, count = list => { const m = new Map(); list.forEach(v => m.set(v, (m.get(v) || 0) + 1)); return m; };
  const plain = texts.filter(t => t.el instanceof HTMLElement);
  const sizes = count(plain.map(t => Math.round(t.size)));
  if (sizes.size > 7) add('LOOK', 'too many type sizes', null, `${[...sizes.keys()].sort((a, b) => a - b).join(', ')}px: snap to the scale, 7 at most`);
  const families = count(plain.map(t => style(t.el).fontFamily.split(',')[0]));
  if (families.size > 3) add('LOOK', 'too many typefaces', null, [...families.keys()].join(', '));
  const biggest = Math.max(0, ...plain.filter(t => fold(t.el)).map(t => t.size)), body = [...count(plain.flatMap(t => Array(Math.ceil(t.data.length / 10)).fill(Math.round(t.size))))].sort((a, b) => b[1] - a[1])[0]?.[0] || 16;
  if (biggest / body < (phone ? 1.4 : 1.7) && plain.length > 8) add('LOOK', 'flat hierarchy', null, `largest text above the fold is ${Math.round(biggest)}px against ${body}px body: make the one thing that matters clearly bigger`);
  if (body < (phone ? 15 : 14)) add('LOOK', 'small body text', null, `${body}px carries most of the words`);
  const tiny = plain.filter(t => t.size < 11.5 && !t.el.closest('[aria-hidden="true"]')); if (tiny.length) add('LOOK', 'tiny text', tiny[0].el, `${tiny.length} pieces under 12px`);
  for (const el of h1.concat([...document.querySelectorAll('h2')].filter(shown))) {
    const s = style(el), size = px(s.fontSize);
    if (size >= 32 && el.getClientRects().length && px(s.lineHeight) / size > 1.3) add('LOOK', 'loose heading', el, 'large type wants line-height 1.0 to 1.2');
    if (size >= 40 && s.letterSpacing === 'normal') add('LOOK', 'loose heading', el, 'tighten letter-spacing by 0.01 to 0.03em');
  }
  for (const el of html.filter(e => e.matches('p, li') && e.textContent.trim().length > 90)) {
    if (el.getBoundingClientRect().width / px(style(el).fontSize) > 40) { add('LOOK', 'long lines', el, 'cap prose near 68ch'); break; }
  }
  for (const el of html.filter(e => e.matches('p') && e.textContent.trim().split(/\s+/).length > 45).slice(0, 2)) add('LOOK', 'wall of text', el, 'show it, cut it, or fold it behind "More"');
  const buttons = html.filter(el => el.matches('button, a, [role=button]') && fold(el) && !el.closest('dialog:not([open])'));
  const light = c => c.slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((t, v, i) => t + v * [.2126, .7152, .0722][i], .05);
  const ground = el => { for (let e = el.parentElement; e; e = e.parentElement) { const c = rgba(style(e).backgroundColor); if (c[3] > .6) return c; } return [255, 255, 255, 1]; };
  const lift = el => { const b = ground(el), c = rgba(style(el).backgroundColor), a = light(c.map((v, i) => i < 3 ? v * c[3] + b[i] * (1 - c[3]) : 1)), g = light(b); return Math.max(a, g) / Math.min(a, g); };
  const loud = buttons.filter(el => vivid(rgba(style(el).backgroundColor)) && el.getBoundingClientRect().width > 60 && lift(el) > 2);
  if (loud.length > 1 && new Set(loud.map(el => style(el).backgroundColor)).size < loud.length + 1 && loud.filter(el => style(el).backgroundColor === style(loud[0]).backgroundColor).length > 1) add('LOOK', 'competing primaries', loud[1], `${loud.length} filled accent buttons in the first view: keep one loud, quiet the rest`);
  const filled = buttons.filter(el => rgba(style(el).backgroundColor)[3] > .05 && el.getBoundingClientRect().width > 60 && !el.matches('[aria-pressed], [role=tab], [aria-current], :disabled'));
  if (filled.length > 1 && !loud.length && filled.every(el => lift(el) < 2.5)) add('LOOK', 'no main action', filled[0], `${filled.length} equally quiet buttons in the first view: fill the main one (.btn.primary; inside .band it turns the pop colour)`);
  if (!buttons.length && !controls.some(fold)) add('LOOK', 'no action', null, 'nothing to do in the first view');
  const edges = html.filter(el => { const s = style(el); return !el.matches('input[type=checkbox], input[type=radio]') && ['Top', 'Right', 'Bottom', 'Left'].some(k => px(s[`border${k}Width`]) > 0 && s[`border${k}Style`] !== 'none' && rgba(s[`border${k}Color`])[3] > .02); });
  if (edges.length) add('LOOK', 'borders', edges[0], `${edges.length} elements draw an edge: separate with space or a surface tier (house rule)`);
  const boxed = el => { const s = style(el), r = el.getBoundingClientRect(); return px(s.borderTopLeftRadius) > 3 && px(s.paddingLeft) >= 12 && r.width > 160 && r.height > 90 && !el.matches('button, a, input, label, summary') && (rgba(s.backgroundColor)[3] > .3 || s.boxShadow !== 'none'); };
  const boxes = html.filter(boxed), nested = boxes.find(el => boxes.some(o => o !== el && o.contains(el)));
  if (nested) add('LOOK', 'card inside a card', nested, 'group with space instead');
  for (const parent of new Set(boxes.map(b => b.parentElement))) {
    const kids = [...parent.children].filter(k => boxes.includes(k)), r = kids.map(k => k.getBoundingClientRect());
    if (kids.length >= 3 && kids.every(k => k.querySelector('h2, h3, h4, strong') && k.querySelector('p') && !k.querySelector('button, input, select, canvas')) && r.slice(0, 3).every(b => Math.abs(b.width - r[0].width) < 3 && Math.abs(b.top - r[0].top) < 3)) { add('LOOK', 'equal card row', parent, 'the most generic layout there is: rank them, draw them, or make them one picture'); break; }
  }
  const radii = count(html.filter(el => px(style(el).borderTopLeftRadius) > 0 && (rgba(style(el).backgroundColor)[3] > .05)).map(el => { const r = px(style(el).borderTopLeftRadius), b = el.getBoundingClientRect(); return r >= Math.min(b.width, b.height) / 2 - 1 ? 'pill' : Math.round(r); }));
  if (radii.size > 5) add('LOOK', 'too many corner sizes', null, `${[...radii.keys()].join(', ')}: keep three plus pill`);
  const gaps = count(html.flatMap(el => { const s = style(el); return [s.rowGap, s.columnGap, s.paddingTop, s.paddingLeft, s.marginTop, s.marginBottom].map(px).filter(v => v >= 6 && v <= 128 && Number.isInteger(v)); }));
  const total = [...gaps.values()].reduce((a, b) => a + b, 0), off = [...gaps].filter(([v]) => v % 2 || (v > 20 && v % 4)), stray = off.reduce((a, [, n]) => a + n, 0);
  if (total > 20 && stray / total > .15) add('LOOK', 'uneven spacing', null, `${Math.round(stray / total * 100)}% of gaps are off the 4px scale (${off.slice(0, 6).map(([v]) => v).join(', ')}px)`);
  const sideways = plain.filter(t => /vertical|sideways/.test(style(t.el).writingMode) || (t.data.length > 3 && t.seen[0]?.height > t.seen[0]?.width * 2 && t.seen[0].height > t.size * 2.5));
  if (sideways.length > 1) add('LOOK', 'sideways text', sideways[0].el, `${sideways.length} labels are turned on their side: put the name above, beside or below its shape`);
  const short = html.filter(el => style(el).textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 2);
  if (short.length > 1) add('LOOK', 'shortened names', short[0], `${short.length} names end in "...": give them room, two lines, or a place outside the shape`);
  const caps = html.filter(el => style(el).textTransform === 'uppercase' && el.textContent.trim().length > 3 && !el.closest('button') && [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim()));
  if (caps.length > 2) add('LOOK', 'small caps labels', caps[0], `${caps.length} uppercase labels: a generator habit; most can go`);
  if (html.some(el => /text/.test(style(el).webkitBackgroundClip) && style(el).backgroundImage !== 'none')) add('LOOK', 'gradient text', null, 'use weight or size for emphasis');
  const glyph = controls.concat(html.filter(el => el.matches('h1, h2, h3, li, td, dt'))).find(el => /\p{Extended_Pictographic}/u.test(el.textContent)); if (glyph) add('LOOK', 'emoji as icon', glyph, 'use one icon set, or draw it');
  const glass = html.filter(el => /blur/.test(style(el).backdropFilter)).length; if (glass > 2) add('LOOK', 'glass everywhere', null, `${glass} blurred panels`);
  const words = document.body.innerText;
  const fake = words.match(/lorem ipsum|john doe|jane doe|acme|your company|feature (one|two|three)|item \d\b|foo bar|example\.com/i); if (fake) add('LOOK', 'placeholder copy', null, `"${fake[0]}": use real names and numbers`);
  const vague = buttons.find(el => /^(submit|ok|okay|click here|learn more|get started|read more|go)$/i.test(el.textContent.trim())); if (vague) add('LOOK', 'vague label', vague, 'say what happens: "Book 2 places"');
  // Timelines, plans and boards are often drawn with placed elements rather than svg; they count as pictures too.
  const stages = html.filter(el => [...el.children].filter(c => style(c).position === 'absolute' && c.getBoundingClientRect().width > 4).length >= 3);
  const inView = el => { const r = el.getBoundingClientRect(); return Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)) / innerWidth / innerHeight; };
  const drawn = stages.length > 0 || all.some(el => el.matches('svg, canvas, img, video, picture, model-viewer') && el.getBoundingClientRect().width * el.getBoundingClientRect().height > innerWidth * innerHeight * .04) || html.some(el => /url\(/.test(style(el).backgroundImage) && el.getBoundingClientRect().height > 160);
  if (!drawn && words.split(/\s+/).length > 60) add('LOOK', 'nothing to look at', null, 'no drawing, chart or picture of any size: what could be seen instead of read?');
  // A first view where nothing dominates reads as a template, however tidy it is.
  const share = Math.max(stages.filter(el => !stages.some(o => o !== el && o.contains(el))).reduce((sum, el) => sum + inView(el), 0), ...all.filter(el => el.matches('svg, canvas, img, video, picture') || /url\(/.test(style(el).backgroundImage)).map(inView));
  const tasks = controls.filter(el => el.matches('button, input:not([type=hidden]), select, textarea') && !el.matches('.skip') && !el.closest('nav'));
  if (phone && share > .5 && tasks.length && !tasks.some(el => !el.disabled && fold(el))) add('LOOK', 'task below the fold', null, `the picture covers ${Math.round(share * 100)}% of the phone's first view and the first enabled task control is below it: keep the picture to half and leave the reason, main action and start of what comes next in view`);
  const disabledPrimary = buttons.find(el => el.matches('.btn.primary, button[type=submit]') && el.disabled);
  if (disabledPrimary) add('LOOK', 'disabled primary action', disabledPrimary, 'preselect the best or next available option so the main action works on load instead of greeting users with a dead button');
  const tallH1 = h1.find(el => {
    if (!fold(el)) return false;
    const s = style(el), size = px(s.fontSize), r = el.getBoundingClientRect();
    const lines = el.getClientRects().length ? Math.round(r.height / (px(s.lineHeight) || size * 1.1)) : 1;
    return size >= 56 && (lines >= 3 || r.height > innerHeight * .28);
  });
  if (tallH1) add('LOOK', 'oversized headline', tallH1, `${Math.round(px(style(tallH1).fontSize))}px headline takes ${Math.round(tallH1.getBoundingClientRect().height / innerHeight * 100)}% of the first view: state the live verdict in 1–2 short lines and bring the choices into view`);
  if (!phone && share < .2 && biggest < 44) add('LOOK', 'timid first view', null, `the largest picture covers ${Math.round(share * 100)}% of it and the largest type is ${Math.round(biggest)}px: give the signature at least a third, or make the verdict clearly larger than body copy`);
  const first = plain.filter(t => t.seen[0]?.top < innerHeight && t.seen[0].top >= 0).reduce((n, t) => n + t.data.split(/\s+/).length, 0);
  if (first > (phone ? 90 : 170)) add('LOOK', 'crowded first view', null, `${first} words before scrolling`);
  if (html.some(el => /\ball\b/.test(style(el).transitionProperty) && px(style(el).transitionDuration) > 0)) add('LOOK', 'transition: all', html.find(el => /\ball\b/.test(style(el).transitionProperty) && px(style(el).transitionDuration) > 0), 'name the properties');
  const numbers = html.find(el => el.matches('td') && /\d/.test(el.textContent) && !/tabular/.test(style(el).fontVariantNumeric)); if (numbers) add('LOOK', 'jumping digits', numbers, 'font-variant-numeric: tabular-nums in tables');

  // Text samples for the pixel contrast check
  const typed = html.filter(el => el.matches('input, textarea, select') && !/checkbox|radio|range|color|file|hidden/.test(el.type) && (el.value || el.placeholder)).map(el => {
    const s = style(el), b = el.getBoundingClientRect(), hint = !el.value && el.placeholder, r = clip(el, { left: b.left + px(s.paddingLeft), right: b.right - px(s.paddingRight), top: b.top + b.height * .3, bottom: b.bottom - b.height * .3, height: b.height * .4 });
    return { el, rects: [r], seen: r.width > 2 && r.height > 2 ? [r] : [], size: px(s.fontSize), hint: !!hint, ink: hint ? getComputedStyle(el, '::placeholder') : s };
  });
  const samples = texts.concat(typed).filter(t => t.seen.length && !t.el.closest('[aria-hidden="true"], :disabled, [aria-disabled="true"]') && !fixed.some(f => !f.contains(t.el) && t.rects.some(r => { const b = f.getBoundingClientRect(); return r.bottom > b.top && r.top < b.bottom && r.right > b.left && r.left < b.right; }))).map(t => {
    const s = t.ink || style(t.el), colour = rgba(t.el instanceof SVGElement ? s.fill : s.webkitTextFillColor || s.color);
    let opacity = t.hint ? parseFloat(t.ink.opacity) : 1; for (let e = t.el; e; e = e.parentElement) opacity *= parseFloat(style(e).opacity);
    const large = t.size >= 24 || (t.size >= 18.66 && Number(s.fontWeight) >= 700);
    return { where: name(t.el), colour, alpha: colour[3] * opacity, need: large ? 3 : 4.5, rects: t.seen.slice(0, 4).map(r => [r.left + scrollX, r.top + scrollY, r.width, r.height]) };
  });
  if (modal) return { found: [...found.filter(f => f.level === 'FAIL'), { level: 'LOOK', rule: 'opens on a dialog', where: name(modal), detail: 'people meet a question before the product: show the page first and ask when the answer is needed' }], samples };
  return { found, samples };
}

/* Runs in a blank page: reads the background pixels really behind each piece of text. */
async function contrast({ image, samples }) {
  const img = new Image(); img.src = image; await img.decode();
  const canvas = Object.assign(document.createElement('canvas'), { width: img.width, height: img.height }), pen = canvas.getContext('2d', { willReadFrequently: true });
  pen.drawImage(img, 0, 0);
  const lum = c => { const [r, g, b] = c.map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
  return samples.flatMap(({ where, colour, alpha, need, rects }) => {
    const ratios = [];
    for (const [x, y, w, h] of rects) {
      const left = Math.max(0, Math.floor(x)), top = Math.max(0, Math.floor(y)), width = Math.min(img.width - left, Math.ceil(w)), height = Math.min(img.height - top, Math.ceil(h));
      if (width < 2 || height < 2) continue;
      const data = pen.getImageData(left, top, width, height).data, step = Math.max(1, Math.floor(width * height / 400));
      for (let i = 0; i < width * height; i += step) {
        const back = [data[i * 4], data[i * 4 + 1], data[i * 4 + 2]], front = back.map((v, k) => v * (1 - alpha) + colour[k] * alpha), a = lum(front), b = lum(back);
        ratios.push((Math.max(a, b) + .05) / (Math.min(a, b) + .05));
      }
    }
    ratios.sort((a, b) => a - b);
    const low = ratios[Math.floor(ratios.length * .1)];
    return low < need - .05 ? [{ level: 'FAIL', rule: 'contrast', where, detail: `${low.toFixed(1)}:1 on what is really behind it, needs ${need}:1` }] : [];
  });
}

async function run() {
  const args = process.argv.slice(2), option = flag => { const i = args.indexOf(flag); return i < 0 ? null : args.splice(i, 2)[1]; }, has = flag => { const i = args.indexOf(flag); return i >= 0 && !!args.splice(i, 1); };
  const out = option('--out') || '.agent/look', storageState = option('--state') || undefined, click = has('--click'), shots = !has('--no-shots'), target = args[0];
  const clock = option('--clock'), frozen = clock ? new Date(clock) : null;
  if (clock && Number.isNaN(frozen.getTime())) { console.error('look: --clock needs an ISO date such as 2026-01-02T03:04:05Z'); return 2; }
  if (!target || args.length > 1) { console.error('usage: look.mjs <file.html | url> [--out dir] [--state storage.json] [--clock ISO-date] [--click] [--no-shots]'); return 2; }
  const file = existsSync(target), url = file ? pathToFileURL(realpathSync(target)).href : target;
  mkdirSync(out, { recursive: true });
  const browser = await launch(loadPlaywright()), findings = [], pictures = {};
  const note = (view, list) => list.forEach(f => findings.push({ ...f, view }));
  const lab = await browser.newPage();
  // Remembers who listens, so "nothing happened" can be told apart from "nobody is home".
  const listen = () => {
    // The dialog that really blocks the page. A closed drawer often stays in the DOM, transparent or parked off screen.
    window.lookModal = () => [...document.querySelectorAll('dialog:modal, [aria-modal="true"]')].filter(e => {
      const r = e.getBoundingClientRect(), w = Math.min(r.right, innerWidth) - Math.max(r.left, 0), h = Math.min(r.bottom, innerHeight) - Math.max(r.top, 0);
      return e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && w > 40 && h > 40;
    }).pop();
    const heard = window.lookHeard = { targets: new WeakSet(), routes: false }, add = EventTarget.prototype.addEventListener;
    EventTarget.prototype.addEventListener = function (type, ...rest) {
      if (/^(click|pointer|mouse|touch)/.test(type)) heard.targets.add(this);
      if (/^(hashchange|popstate)$/.test(type)) heard.routes = true;
      return add.call(this, type, ...rest);
    };
  };
  const open = async (size, colorScheme = 'light', reducedMotion = 'no-preference') => {
    const context = await browser.newContext({ viewport: size, colorScheme, reducedMotion, storageState, bypassCSP: true, hasTouch: size.width < 600, isMobile: size.width < 600 }), page = await context.newPage();
    if (frozen) await page.clock.setFixedTime(frozen);
    await page.addInitScript(listen);
    page.on('dialog', d => d.dismiss().catch(() => {}));
    // Escape, else its first button: the page behind an opening dialog is inspected too.
    page.past = async () => {
      const open = () => page.evaluate(() => !!window.lookModal());
      if (!(await open())) return false;
      await page.keyboard.press('Escape'); await page.waitForTimeout(400);
      if (await open()) { await page.evaluate(() => window.lookModal().querySelector('button')?.click()); await page.waitForTimeout(400); }
      return !(await open());
    };
    page.go = async (settle = 700) => { await page.goto(url, { waitUntil: 'load' }); await page.waitForTimeout(settle); };
    return page;
  };
  try {
    const photograph = async (view, size, scheme) => {
      const page = await open(size, scheme), label = `${view} ${scheme}`, noise = new Set();
      page.on('pageerror', e => noise.add('script error: ' + e.message.split('\n')[0]));
      page.on('console', m => m.type() === 'error' && noise.add('console: ' + m.text().slice(0, 140)));
      page.on('requestfailed', r => noise.add('request failed: ' + r.url().slice(0, 100)));
      await page.go();
      if (shots) {
        pictures[label] = await page.screenshot({ path: join(out, `${view}-${scheme}.png`) });
        if (scheme === 'light') await page.screenshot({ path: join(out, `${view}-full.png`), fullPage: true });
      }
      let { found, samples } = await page.evaluate(inspect, view === 'phone');
      if (scheme === 'light') note(view, found);
      if (await page.past()) { ({ found, samples } = await page.evaluate(inspect, view === 'phone')); if (scheme === 'light') note(view, found); }
      await page.addStyleTag({ content: '*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;transition:none!important}::placeholder{color:transparent!important}svg text{fill:transparent!important}' });
      const image = 'data:image/png;base64,' + (await page.screenshot({ fullPage: true, animations: 'disabled', scale: 'css' })).toString('base64');
      note(label, await lab.evaluate(contrast, { image, samples }));
      if (scheme === 'light') note(view, [...noise].map(detail => ({ level: 'FAIL', rule: 'broken', where: '', detail })));
      await page.context().close();
    };

    const reflow = async () => {
    const narrow = await open({ width: 320, height: 640 }); await narrow.go();
    const width = await narrow.evaluate(() => document.documentElement.scrollWidth);
    if (width > 321) note('320px', [{ level: 'FAIL', rule: 'sideways scroll', where: '', detail: `${width}px wide in a 320px window (also what 400% zoom shows)` }]);
    await narrow.context().close();
    };

    const stillness = async () => {
    const calm = await open(VIEWS.desktop, 'light', 'reduce'); await calm.go();
    const moving = await calm.evaluate(() => document.getAnimations().filter(a => a.playState === 'running' && a.effect?.getComputedTiming().iterations === Infinity).map(a => a.animationName || 'script animation'));
    if (moving.length) note('reduced motion', [{ level: 'FAIL', rule: 'motion ignored', where: '', detail: `${[...new Set(moving)].join(', ')} still loops under prefers-reduced-motion` }]);
    await calm.context().close();
    };

    // Keyboard and pointer: does every stop show itself, does every control answer?
    const handle = async () => {
    const use = await open(VIEWS.desktop); await use.go();
    if (shots) { await use.addStyleTag({ content: 'html{filter:blur(9px) grayscale(1)}' }); pictures.squint = await use.screenshot({ path: join(out, 'squint.png') }); await use.go(); }
    await use.past();
    const look = () => {
      const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
      const rgba = c => { pen.clearRect(0, 0, 1, 1); pen.fillStyle = c; pen.fillRect(0, 0, 1, 1); return pen.getImageData(0, 0, 1, 1).data; };
      const light = c => [...c].slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], .05);
      const ring = (el, s) => {
        if (s.outlineStyle === 'none' || parseFloat(s.outlineWidth) < 1) return false;
        if (s.outlineStyle === 'auto') return true;
        let around = [255, 255, 255];
        for (let e = parseFloat(s.outlineOffset) < 0 ? el : el.parentElement; e; e = e.parentElement) { const q = getComputedStyle(e); if (q.backgroundImage !== 'none') return true; const c = rgba(q.backgroundColor); if (c[3] > 150) { around = c; break; } }
        const line = rgba(s.outlineColor), a = light(line), b = light(around);
        return line[3] > 80 && Math.max(a, b) / Math.min(a, b) >= 1.6;
      };
      const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e), l = e.closest('label'), t = l ? getComputedStyle(l) : s; const text = (e.getAttribute('aria-label') || e.textContent || e.id || e.name || '').trim().replace(/\s+/g, ' ').slice(0, 36); return { key: [...document.querySelectorAll('*')].indexOf(e), text: e.tagName.toLowerCase() + ` "${text}"`, ring: ring(e, s) || (l && ring(l, t)), face: s.boxShadow + s.backgroundColor + s.borderColor + t.boxShadow + t.backgroundColor }; };
    const lost = new Set(), visited = new Set();
    for (let i = 0; i < 40; i++) {
      await use.keyboard.press('Tab'); await use.waitForTimeout(i < 6 ? 60 : 20);
      const now = await use.evaluate(look);
      if (!now || visited.has(now.key)) break;
      visited.add(now.key);
      if (!now.ring) { const rest = await use.evaluate(([key]) => { const e = document.querySelectorAll('*')[key]; e.blur(); const s = getComputedStyle(e), l = e.closest('label'), t = l ? getComputedStyle(l) : s, face = s.boxShadow + s.backgroundColor + s.borderColor + t.boxShadow + t.backgroundColor; e.focus({ focusVisible: true }); return face; }, [now.key]); if (rest === now.face) lost.add(now.text); }
    }
    note('keyboard', [...lost].map(where => ({ level: 'FAIL', rule: 'invisible focus', where, detail: 'nothing changes on Tab: add :focus-visible { outline: 2px solid; outline-offset: 2px }' })));

    const picks = await use.evaluate(() => { const modal = window.lookModal(); return [...document.querySelectorAll('button, [role=button], [role=tab], [role=switch], summary, input[type=submit]')].map((e, i) => { e.dataset.lookId = i; const s = e.closest('[aria-pressed="true"], [aria-selected="true"], [aria-current], [aria-checked="true"]'); return { i, ok: (!modal || modal.contains(e)) && e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && !e.disabled && e.getAttribute('aria-disabled') !== 'true' && !s, text: (e.getAttribute('aria-label') || e.textContent || e.value || '').trim().replace(/\s+/g, ' ').slice(0, 36) }; }).filter(e => e.ok).slice(0, 30); });
    const numb = [];
    for (const { i, text } of picks.slice(0, 14)) {
      const el = use.locator(`[data-look-id="${i}"]`), face = () => el.evaluate(e => [e.parentElement, e, ...e.querySelectorAll('*')].slice(0, 12).map(n => { const s = getComputedStyle(n); return s.backgroundColor + s.color + s.boxShadow + s.transform + s.translate + s.scale + s.filter + s.opacity + s.textDecorationLine; }).join());
      try { await use.mouse.move(0, 0); await use.waitForTimeout(260); const before = await face(); await el.hover({ timeout: 800 }); await use.waitForTimeout(180); if (await face() === before) numb.push(text); } catch { /* covered or gone: the click pass reports it */ }
    }
    if (numb.length) note('pointer', [{ level: 'LOOK', rule: 'no hover answer', where: `"${numb[0]}"`, detail: `${numb.length} controls do not react to the pointer` }]);
    await use.context().close();
    const press = async use => { for (let pick; (pick = picks.shift());) {
      const { i, text } = pick;
      await use.go(350); await use.past();
      await use.evaluate(n => {
        const e = document.querySelectorAll('button, [role=button], [role=tab], [role=switch], summary, input[type=submit]')[n]; if (!e) return; e.dataset.lookId = n;
        window.lookHits = 0; const hit = () => { window.lookHits++; };
        window.lookStart = [location.href, scrollY, document.activeElement];
        setTimeout(() => { new MutationObserver(hit).observe(document, { subtree: true, childList: true, characterData: true, attributes: true }); }, 0);
        document.addEventListener('invalid', hit, true); document.addEventListener('toggle', hit, true); addEventListener('beforeunload', hit);
      }, i);
      const el = use.locator(`[data-look-id="${i}"]`);
      if (!(await el.count())) continue; // this load drew fewer controls than the first one
      const heard = await el.evaluate(e => { if (e.onclick || e.closest('[onclick], summary, input') || (e.form && e.type !== 'button')) return true; for (let n = e; n; n = n.parentNode) if (window.lookHeard?.targets.has(n)) return true; return false; }); // not window: Playwright itself listens there
      let elsewhere = false; const left = () => { elsewhere = true; }; use.on('download', left); use.on('popup', left);
      try {
        await el.hover({ timeout: 1200 }); await use.waitForTimeout(260);
        const picture = () => use.screenshot({ type: 'jpeg', quality: 60, animations: 'disabled' }), before = heard && await picture();
        await use.evaluate(() => { window.lookHits = 0; window.lookStart[1] = scrollY; }); // scrolling, hovering and photographing are ours, not an answer
        const navigated = use.waitForEvent('framenavigated', { timeout: 420 }).then(() => true, () => false);
        await el.click({ timeout: 1200 });
        if (await navigated) continue;
        const alive = await use.evaluate(() => window.lookHits > 0 || location.href !== window.lookStart[0] || Math.abs(scrollY - window.lookStart[1]) > 4);
        if (alive || elsewhere || (heard && !before.equals(await picture()))) continue; // canvas and style changes only show in pixels
        note('pointer', [heard ? { level: 'LOOK', rule: 'silent control', where: `"${text}"`, detail: 'it listens, but this click changed nothing you can see: already in that state, or missing feedback?' }
          : { level: 'FAIL', rule: 'dead control', where: `"${text}"`, detail: 'clicking it changes nothing: make it work, disable it with a reason, or remove it' }]);
      } catch (error) {
        if (/intercepts pointer/.test(error.message)) note('pointer', [{ level: 'FAIL', rule: 'covered control', where: `"${text}"`, detail: 'something lies on top of it' }]);
      } finally { use.off('download', left); use.off('popup', left); }
    } await use.context().close(); };
    if (file || click) await Promise.all([1, 2, 3, 4].map(async () => press(await open(VIEWS.desktop))));
    };

    await Promise.all([
      ...Object.entries(VIEWS).flatMap(([view, size]) => ['light', 'dark'].map(scheme => photograph(view, size, scheme))),
      reflow(), stillness(), handle(),
    ]);
    if (shots) {
      const src = k => 'data:image/png;base64,' + pictures[k].toString('base64');
      await lab.setViewportSize({ width: 1500, height: 1000 });
      await lab.setContent(`<body style="margin:0;padding:16px;background:#777;display:grid;grid-template-columns:repeat(2,1fr);gap:16px"><img src="${src('desktop light')}" style="width:100%"><img src="${src('desktop dark')}" style="width:100%"><div style="display:flex;gap:16px"><img src="${src('phone light')}" style="width:calc(50% - 8px)"><img src="${src('phone dark')}" style="width:calc(50% - 8px)"></div><img src="${src('squint')}" style="width:100%">`);
      await lab.waitForTimeout(200); await lab.screenshot({ path: join(out, 'sheet.png'), fullPage: true });
    }
  } finally { await browser.close(); }

  const merged = new Map();
  for (const f of findings) { const key = [f.rule, f.where, f.rule === 'contrast' ? '' : f.detail].join('|'); if (merged.has(key)) merged.get(key).views.add(f.view); else merged.set(key, { ...f, views: new Set([f.view]) }); }
  const list = [...merged.values()].map(({ view, views, ...f }) => ({ ...f, views: [...views] }));
  writeFileSync(join(out, 'report.json'), JSON.stringify({ target, findings: list }, null, 2) + '\n');
  const fails = list.filter(f => f.level === 'FAIL').length;
  for (const level of ['FAIL', 'LOOK']) for (const rule of new Set(list.filter(f => f.level === level).map(f => f.rule))) {
    const same = list.filter(f => f.level === level && f.rule === rule);
    same.slice(0, 5).forEach(f => console.log(`${level}  ${rule}: ${f.where ? f.where + ': ' : ''}${f.detail}  [${f.views.join(', ')}]`));
    if (same.length > 5) console.log(`      and ${same.length - 5} more "${rule}" in ${join(out, 'report.json')}`);
  }
  console.log(`\n${fails} FAIL, ${list.length - fails} LOOK. No FAIL means not broken; it does not mean good.`);
  if (shots) console.log(`Now open ${join(out, 'sheet.png')} (light, dark, phone, squint), then ${view('desktop')} and ${view('phone')}, and judge with your eyes:
  1. Squint image: is the first thing you see the thing the user came for?
  2. Cover the name: could this be any other product? Then the signature is too weak.
  3. What is the ugliest square inch? Fix that next.`);
  function view(v) { return join(out, `${v}-full.png`); }
  return fails ? 1 : 0;
}

run().then(code => process.exit(code), error => { console.error('look: ' + error.message); process.exit(2); });
