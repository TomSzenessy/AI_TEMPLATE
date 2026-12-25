---
name: design-tokens
description: >-
  Builds design tokens — colour roles, type scale, spacing, radius, shadows
  and every component with its states — for a reference product you studied
  or for your own original product, with original assets instead of logos,
  icons, illustrations or licensed fonts. Includes a WCAG contrast checker.
  Use when the user says "design tokens", "match the design system", "WCAG
  contrast", or "make it look like X".
---

# design-tokens

Two modes. **Reference mode** (matching a product you studied): reads
`reference/recon.md` and the screenshots in `reference/screens/`, both from
product-recon. **Original mode** (your own product, no reference): reads the
confirmed goal, users and accepted design from `VISION.md` and
`docs/design.md` (product-kickoff writes both) and skips only the reference
comparisons, marking them not applicable. Both modes write `tokens.json`
(template: tokens.json in this folder), `tokens.css`, the theme mapping, and
`components.md` — reference mode under `reference/design/`, original mode
under `docs/design/`. Original mode never invents a competitor: if the brief
is missing, ask the owner the few blocking questions rather than fabricate
one.

```bash
D=docs/design                 # original mode; reference mode uses reference/design
T=.agents/skills/design-tokens
python3 $T/theme.py new --out $D --accent "#0f766e" --ground tinted --voice grotesque --fonts   # or explicit --house
python3 $T/theme.py css $D/tokens.json       # after editing the JSON; --tailwind for @theme
python3 $T/contrast.py $D/tokens.json        # the gate, exits 1 on a failure
python3 .agents/skills/ux-quality/check_tells.py $D/tokens.json   # default AI fonts and colours (warns)
```

`theme.py` solves every text colour against every ground it can sit on, in both
schemes, so start there instead of picking hex values by hand. Its choices are
`--ground neutral|tinted|drenched`, `--pop` (a second hue; the darker of the two becomes the band), `--voice`, `--shape`, `--scale`,
`--density`, `--depth` and `--motion` (`theme.py new -h`); omitted knobs derive
from the accent (and `pop`), so products do not share one house typeface or
ground. `--fonts` self-hosts the voice's open fonts, pinned by hash. For a new
product, `ux-quality`'s `deal.py` proposes three sets.

## The rules

What you rebuild is the **system**: the roles, the scale, the patterns, the
way a form or a modal behaves. Those functional patterns are widespread and
users expect them; they are not owned by any one product, though a specific
expression of them can be.
What you never take:

- **Logos, icons, illustrations, photos, sounds.** Use an open icon set
  (Lucide, Phosphor, Heroicons, Tabler, all MIT or similar) and make or
  commission your own illustrations. Do not trace theirs.
- **Licensed fonts.** If the reference product uses a paid or proprietary
  font, pick an open one with the same job, for example IBM Plex, Manrope,
  Source Sans 3 or Source Serif.
- **Their copy.** Every label and empty state gets written fresh.
- **Their brand colour.** Record it as a role (`accent`), use a neutral
  placeholder now, and brand-sweep gives you your own. A signature colour
  plus a distinctive layout may be protected as trade dress in some
  jurisdictions; change both before launch and get legal advice if you are
  unsure.

## Step 1: measure, do not guess

Reference mode — from the screenshots (zoom in, use a colour picker on the
user's machine). Original mode — from the confirmed design brief
(`docs/design.md`): the chosen direction, mood words and any colours the owner
already picked, passed to `theme.py`. When the brief is silent, a utility takes
`--house` (Apple neutrals, system blue) and a branded product goes through
`ux-quality` step 2. Depth comes from tiers and shadow either way.

- **Colour roles**, not colours: bg, surface tiers (surface, surface-2,
  surface-3, surface-hover), text, text-muted, accent, accent-hover, accent-text, accent-soft,
  on-accent, danger, success, warning (each with a `-soft` tint), focus, a
  full-bleed `band` with band-raised, band-hover, on-band, on-band-muted and on-band status colours, one bright `pop` for it (on-pop, pop-hover), a `chart` set for graphs and legends, and a `dark`
  group with the same roles. Original mode has no `border` role: separate with
  tiers, shadow and gap. Reference mode adds `border` or `border-input` only
  when the reference product really has them. Count the greys the app uses.
- **Type scale**: sizes, line heights, weights, tracking. Snap to a scale (12,
  14, 16, 20, 28, 40, 60 is common). Note the font category, not the font file.
- **Spacing**: measure gaps between elements. It is almost always a 4 or 8
  base. Write the scale.
- **Radius, shadow, motion**: two or three of each.
- **Layout**: max content width, grid, breakpoints, sidebar width, header
  height.

## Step 2: write the tokens

Fill the mode's `tokens.json` (`reference/design/` or `docs/design/`). Keep the
role names. brand-sweep only changes values. `theme.py css` writes the mode's
`tokens.css` with Tailwind v4 variable names (`--color-*`, `--text-*`), so
components use `bg-surface text-text-muted` or `var(--color-surface)`, never
raw hex.

Add a `pairs` list for every text and background combination the app uses
(including `["focus", "bg", "ui"]` for the focus ring), then:

```bash
python3 .agents/skills/design-tokens/contrast.py reference/design/tokens.json   # or docs/design/
```

AA is the floor (the checker owns the thresholds). Hex may be bare or `#`,
3, 4, 6 or 8 digits (alpha ignored: composite a transparent pair against the
actual resolved background before the opaque check). Dark roles are checked
as `dark-text` on `dark-bg` and so on. Tier steps (about 1.1:1) group things
and are not checked as boundaries; `chart` marks need direct labels, not 3:1.
It exits 1 on a failure;
zero failures is a checked floor, not WCAG certification. Fix it in the tokens,
not per component.

## Step 3: component specs

For every component in product-recon's list (reference mode) or in the
accepted design brief (original mode), one block in the mode's
`components.md`:

```
Button
  variants  primary, secondary, ghost, danger
  sizes     sm 32px, md 40px, lg 48px
  states    default, hover, active, focus-visible (2px ring, accent), disabled, loading
  tokens    bg accent, text on-accent, radius md, font sm/600
  a11y      real <button>, visible focus, loading keeps the label for screen readers
  used on   S02, S07, S09
```

Every state the reference recon saw or the confirmed original brief requires,
plus the ones it should have: focus, disabled, loading, error, empty.
Keyboard and screen reader behaviour is part of the spec.

## Step 4: build the primitives

Build the components in code once, in isolation (a `/design` route or
Storybook), before any screen. `components.css` here is a working plain-CSS set
(button, field, option, segments, switch, tabs, sheet, toast, skeleton, notice,
table, meter) with every state on these tokens: use it as is for static pages
and mockups, or as the state checklist for the stack's own library. Use an accessible base if the stack has one
(Radix, shadcn/ui, React Aria). Screenshot the page. That is the design
system check.

## Output

`tokens.json`, `tokens.css`, the theme mapping, `components.md`, the
primitives built, and a contrast report with zero AA failures. Then the
project's issue-backed build loop (AGENTS.md) builds screens against the
primitives.
