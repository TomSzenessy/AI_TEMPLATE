#!/usr/bin/env python3
"""Turn a few design choices into complete light and dark tokens. Standard library only.

    python3 theme.py new --out docs/design --accent "#0f766e" --pop "#ffb224" --ground tinted --voice editorial \\
        --shape soft --scale dramatic --density regular --depth soft --motion smooth --fonts
    python3 theme.py new --out docs/design --house               # the template: Apple neutrals, system blue
    python3 theme.py css docs/design/tokens.json [--tailwind]    # rewrite tokens.css after an edit

--fonts downloads the voice's open-licensed files into <out>/fonts (pinned and
hash-checked, see fonts.py); without it the fallback fonts show.
`new` writes tokens.json (same roles and `pairs` as this folder's template) and
tokens.css. Colours are built in OKLCH and every text role is solved against
each background it may sit on, so the contrast gate passes by construction.
Choosing the accent is your job; making it readable is this script's job.
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonts  # noqa: E402 - as above
from contrast import check, colours, is_hex, norm_hex, parse_hex, ratio  # noqa: E402 - the path line above must run first when loaded as a module

AA, UI = 4.6, 3.1  # a little above the gate, so rounding never fails it
HERE = Path(__file__).resolve().parent

# Neutral ground: how much of the accent hue the page itself carries (light chroma, dark chroma).
GROUNDS = {"neutral": (0.002, 0.004), "tinted": (0.012, 0.015), "drenched": (0.04, 0.03)}
SHAPES = {"sharp": (2, 3, 4), "soft": (8, 14, 20), "round": (14, 22, 32)}
RATIOS = {"calm": 1.2, "strong": 1.28, "dramatic": 1.4}
DENSITY = {"compact": (14, 36), "regular": (16, 44), "airy": (17, 52)}  # body px, control height
DEPTH = {"flat": (0.0, 0.05), "soft": (0.05, 0.12), "lifted": (0.09, 0.2)}
MOTION = {
    "crisp": ("90ms", "150ms", "220ms", "cubic-bezier(.2,0,0,1)", "cubic-bezier(.2,0,0,1)"),
    "smooth": ("120ms", "200ms", "300ms", "cubic-bezier(.2,.8,.2,1)", "cubic-bezier(.22,1,.36,1)"),
    "springy": ("120ms", "220ms", "340ms", "cubic-bezier(.2,.8,.2,1)", "cubic-bezier(.34,1.35,.64,1)"),
}
SYSTEM = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
SERIF = "'Iowan Old Style', 'Palatino Linotype', Palatino, 'Source Serif Pro', Georgia, serif"
# voice: display stack, text stack, display weight, tracking multiplier. The first family is an
# open-licensed webfont to self-host; the rest is what shows until (or if never) you do.
VOICES = {
    "system": (SYSTEM, SYSTEM, 700, 1.0),
    "grotesque": (f"'Hanken Grotesk', 'Helvetica Neue', {SYSTEM}", f"'Hanken Grotesk', 'Helvetica Neue', {SYSTEM}", 650, 1.2),
    "humanist": (f"'Source Sans 3', Optima, Candara, 'Gill Sans', {SYSTEM}", f"'Source Sans 3', Optima, Candara, {SYSTEM}", 700, 0.8),
    "geometric": (f"Figtree, Avenir, 'Century Gothic', {SYSTEM}", f"Figtree, Avenir, {SYSTEM}", 700, 1.0),
    "editorial": (f"Newsreader, {SERIF}", f"'Source Sans 3', Seravek, {SYSTEM}", 500, 0.8),
    "bookish": (f"Literata, {SERIF}", f"Literata, {SERIF}", 600, 0.6),
    "slab": ("'Zilla Slab', Rockwell, 'Roboto Slab', 'Bitstream Charter', serif", f"'Source Sans 3', Seravek, {SYSTEM}", 600, 0.7),
    "condensed": ("'Barlow Condensed', 'Avenir Next Condensed', 'Arial Narrow', Impact, sans-serif", f"Barlow, 'Avenir Next', {SYSTEM}", 700, 0.0),
    "rounded": (f"Nunito, ui-rounded, 'Arial Rounded MT Bold', {SYSTEM}", f"Nunito, ui-rounded, {SYSTEM}", 800, 0.8),
}
# Chart marks: hue, chroma, light-scheme lightness (yellow stays yellow, brown stays brown).
CHART = {"blue": (255, .17, .62), "green": (150, .16, .68), "orange": (58, .16, .74), "purple": (305, .18, .62),
         "teal": (195, .11, .66), "pink": (0, .19, .66), "indigo": (278, .18, .55), "yellow": (92, .16, .84),
         "mint": (170, .12, .76), "red": (25, .20, .62), "cyan": (225, .13, .70), "brown": (60, .07, .56), "gray": (0, 0, .65)}
STATUS = {"danger": (27, .19), "success": (150, .14), "warning": (62, .13)}  # hue, chroma


def _to_oklab(value):
    r, g, b = ((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
               for c in (x / 255 for x in parse_hex(value)))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def to_oklch(value):
    lightness, a, b = _to_oklab(value)
    return lightness, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def oklch(lightness, chroma, hue):
    """#rrggbb for an OKLCH colour, lowering chroma until it fits sRGB."""
    while True:
        a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
        l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
        rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
               -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
               -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if chroma <= 0.001 or all(-0.0005 <= c <= 1.0005 for c in rgb):
            break
        chroma *= 0.96
    out = []
    for c in rgb:
        c = min(1.0, max(0.0, c))
        c = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        out.append(round(c * 255))
    return "#%02x%02x%02x" % tuple(out)


def solve(start, chroma, hue, grounds, need, step):
    """The first lightness from `start`, moving by `step`, that reads at `need` on every ground."""
    lightness = start
    while 0 <= lightness <= 1:
        colour = oklch(lightness, chroma, hue)
        if all(ratio(colour, ground) >= need for ground in grounds):
            return colour
        lightness += step
    return "#000000" if step < 0 else "#ffffff"


def scheme(accent, ground, dark, pop=None):
    """Every colour role for one scheme."""
    base_l, base_c, hue = to_oklch(accent)
    grey = base_c < 0.03  # a neutral accent (ink, graphite) stays neutral
    tint = 0.0 if grey else GROUNDS[ground][dark]
    if dark:
        tiers = [oklch(l, tint, hue) for l in (0.17, 0.225, 0.275, 0.33, 0.37)]
        text = oklch(0.96, min(tint, 0.01), hue)
    else:
        page = {"neutral": 0.97, "tinted": 0.962, "drenched": 0.925}[ground]
        lift = {"neutral": 1.0, "tinted": 0.995, "drenched": 0.972}[ground]
        tiers = [oklch(page, tint, hue), oklch(lift, tint * 0.25, hue),
                 oklch(page - 0.012, tint, hue), oklch(page - 0.05, tint * 1.15, hue),
                 oklch(page - 0.085, tint * 1.2, hue)]
        text = oklch(0.22, 0.0 if grey else 0.02, hue)
    toward = 0.004 if dark else -0.004
    colour = {"bg": tiers[0], "surface": tiers[1], "surface-2": tiers[2], "surface-3": tiers[3], "surface-hover": tiers[4],
              "text": text}
    muted_start = 0.70 if dark else 0.52
    colour["text-muted"] = solve(muted_start, min(max(tint, 0.0 if grey else 0.012), 0.04), hue, tiers, AA, toward)

    # The fill keeps the chosen colour whenever white or ink already reads on it.
    ink = oklch(0.2, 0.0 if grey else 0.03, hue)
    fill_l = base_l
    if dark and base_l < 0.5:
        fill_l = 0.56 if not grey else 0.9  # a very dark brand colour would vanish on a dark page
    fill = norm_hex(accent) if fill_l == base_l else oklch(fill_l, base_c, hue)
    on = max(("#ffffff", ink), key=lambda c: ratio(c, fill))
    if ratio("#ffffff", fill) >= 3.6:  # white looks right on mid tones; darken the fill slightly for it
        on = "#ffffff"
    while ratio(on, fill) < AA:
        fill_l += -0.004 if on == "#ffffff" else 0.004
        fill = oklch(fill_l, base_c, hue)
    colour["accent"], colour["on-accent"] = fill, on
    colour["accent-hover"] = oklch(min(0.98, max(0.1, fill_l + (-0.05 if on == "#ffffff" else 0.05))), base_c, hue)
    colour["accent-soft"] = oklch(0.32 if dark else 0.93, min(base_c * 0.35, 0.05), hue)
    colour["accent-text"] = solve(0.72 if dark else min(base_l, 0.6), base_c, hue, [*tiers, colour["accent-soft"]], AA, toward)
    for name, (h, c) in STATUS.items():
        soft = oklch(0.31 if dark else 0.94, 0.045, h)
        colour[name + "-soft"] = soft
        colour[name] = solve(0.72 if dark else 0.58, c, h, [*tiers, soft], AA, toward)
    colour["focus"] = solve(0.72 if dark else min(base_l, 0.62), base_c, hue, tiers, UI, toward)
    # A committed full-bleed band (hero, footer, active session) with one bright thing on it, the pop: the main
    # action and the mark that matters. The darker colour makes the band and the lighter one pops, whichever is
    # the accent, because a light yellow or orange pressed into a dark band turns to mud.
    deep, bright = accent, pop
    if pop and to_oklch(pop)[0] < base_l:
        deep, bright = pop, accent
    _, deep_c, deep_h = to_oklch(deep)
    band_c = min(deep_c, 0.05 if 65 <= deep_h <= 125 else 0.1)  # olive only in a whisper
    paper = 0.0 if deep_c < 0.03 else 0.012
    colour["band"] = oklch(0.27 if dark else 0.31, band_c, deep_h)
    colour["band-raised"] = oklch(0.37 if dark else 0.41, band_c, deep_h)  # controls and selected rows on it
    colour["band-hover"] = oklch(0.4 if dark else 0.44, band_c, deep_h)
    colour["on-band"] = oklch(0.97, paper, deep_h)
    band_tiers = [colour["band"], colour["band-raised"], colour["band-hover"]]
    colour["on-band-muted"] = solve(0.76, paper * 3, deep_h, band_tiers, AA, 0.004)
    for name, (h, c) in STATUS.items():
        colour["on-band-" + name] = solve(0.72, c, h, band_tiers, AA, 0.004)
    pop_l, pop_c, pop_h = to_oklch(bright) if bright else (0.84, base_c, hue)
    kept = norm_hex(bright) if bright else ""
    colour["pop"] = kept if kept and ratio(kept, colour["band"]) >= AA else solve(pop_l, pop_c, pop_h, [colour["band"]], AA, 0.004)
    colour["pop-hover"] = oklch(min(0.98, to_oklch(colour["pop"])[0] + 0.05), pop_c, pop_h)
    colour["on-pop"] = oklch(0.2, min(pop_c, 0.03), pop_h)
    colour["chart"] = {name: oklch(min(0.86, l + 0.07) if dark else l, c, h) for name, (h, c, l) in CHART.items()}
    return colour


def pairs():
    rows = []
    for role in ("text", "text-muted", "accent-text", "danger", "success", "warning"):
        rows += [[role, tier] for tier in ("bg", "surface", "surface-2", "surface-3", "surface-hover")]
    rows += [["focus", tier, "ui"] for tier in ("bg", "surface", "surface-2")]
    rows += [["on-accent", "accent"], ["on-accent", "accent-hover"]]
    rows += [[role, tier] for role in ("on-band", "on-band-muted", *("on-band-" + name for name in STATUS))
             for tier in ("band", "band-raised", "band-hover")]
    rows += [["pop", "band"], ["on-pop", "pop"], ["on-pop", "pop-hover"]]
    rows += [[role + "-text" if role == "accent" else role, role + "-soft"]
             for role in ("accent", "danger", "success", "warning")]
    return rows + [["dark-" + a, "dark-" + b, *rest] for a, b, *rest in rows]


def type_scale(body, step, weight, tracking):
    out = {"xs": {"size": max(12, body - 3), "line": 16, "weight": 500, "track": 0.01},
           "sm": {"size": max(13, body - 2), "line": 20, "weight": 400, "track": 0},
           "base": {"size": body, "line": round(body * 1.55 / 2) * 2, "weight": 400, "track": 0}}
    for power, name in enumerate(("lg", "xl", "2xl", "display"), start=1):
        size = round(body * step ** {1: 1, 2: 2.2, 3: 3.6, 4: 5.2}[power])
        leading = 1.35 if size < 24 else 1.2 if size < 40 else 1.08
        track = 0 if size < 20 else -0.01 if size < 28 else -0.02 if size < 48 else -0.025
        out[name] = {"size": size, "line": round(size * leading), "weight": weight, "track": round(track * tracking, 4)}
    return out


def derived(accent, pop=None):
    """Product-specific defaults when a caller gives only the accent (and maybe pop): no shared house typeface or ground."""
    seed = hashlib.sha256(norm_hex(accent).encode() + (norm_hex(pop).encode() if pop else b"")).digest()
    voices = [name for name in VOICES if name != "system"]

    def pick(keys, offset):
        keys = list(keys)
        return keys[int.from_bytes(seed[offset:offset + 4], "big") % len(keys)]

    return {"ground": pick(GROUNDS, 4), "voice": pick(voices, 0), "shape": pick(SHAPES, 8),
            "scale": pick(RATIOS, 12), "density": pick(DENSITY, 16), "depth": pick(DEPTH, 20), "motion": pick(MOTION, 24)}


def build(accent, ground=None, voice=None, shape=None, scale=None, density=None, depth=None, motion=None, pop=None):
    choices = derived(accent, pop)
    ground = ground or choices["ground"]
    voice = voice or choices["voice"]
    shape = shape or choices["shape"]
    scale = scale or choices["scale"]
    density = density or choices["density"]
    depth = depth or choices["depth"]
    motion = motion or choices["motion"]
    display, sans, weight, tracking = VOICES[voice]
    body, control = DENSITY[density]
    small, medium, large = SHAPES[shape]
    rest, lift = DEPTH[depth]
    shadow = "%d,%d,%d" % parse_hex(oklch(0.25, 0.03, to_oklch(accent)[2]))
    press, base, enter, ease, spring = MOTION[motion]
    light, dark = scheme(accent, ground, False, pop), scheme(accent, ground, True, pop)
    return {
        "_about": "Generated by design-tokens/theme.py; edit values, keep names, then run `theme.py css` and contrast.py.",
        "_choices": {"accent": norm_hex(accent), "ground": ground, "voice": voice, "shape": shape, "scale": scale,
                     "density": density, "depth": depth, "motion": motion, **({"pop": norm_hex(pop)} if pop else {})},
        "color": {**light, "dark": dark},
        "pairs": pairs(),
        "font": {"display": display, "sans": sans, "mono": "ui-monospace, 'SF Mono', 'Cascadia Code', Menlo, monospace"},
        "type": type_scale(body, RATIOS[scale], weight, tracking),
        "space": [0, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128],
        "control": control,
        "radius": {"sm": small, "md": medium, "lg": large, "pill": 999},
        "shadow": {
            "rest": f"0 1px 2px rgba({shadow},{rest}), 0 4px 16px rgba({shadow},{rest})" if rest else "none",
            "lift": f"0 2px 6px rgba({shadow},{lift / 2:.3f}), 0 20px 48px rgba({shadow},{lift})",
            "dark-rest": "0 1px 2px rgba(0,0,0,.4)" if rest else "none",
            "dark-lift": "0 2px 8px rgba(0,0,0,.4), 0 20px 48px rgba(0,0,0,.5)",
        },
        "motion": {"press": press, "base": base, "enter": enter, "ease": ease, "spring": spring},
    }


def css(tokens, tailwind=False):
    """tokens.css with Tailwind v4 variable names, so `@theme` can use the same file."""
    colour = {k: v for k, v in colours(tokens).items()}
    light = [f"--color-{k}: {v};" for k, v in colour.items() if not k.startswith("dark-")]
    dark = [f"--color-{k[5:]}: {v};" for k, v in colour.items() if k.startswith("dark-")]
    fonts = tokens["font"]
    rest = [f"--font-{k}: {v};" for k, v in fonts.items()]
    if "display" not in fonts:
        rest.append("--font-display: var(--font-sans);")
    for name, t in tokens["type"].items():
        size = f"{t['size'] / 16:g}rem"
        if t["size"] >= 30:  # fluid: shrink large type towards phones without a breakpoint
            low = max(26, t["size"] * 0.62)
            slope = (t["size"] - low) / (1280 - 390)
            size = f"clamp({low / 16:.3g}rem, {(low - slope * 390) / 16:.3g}rem + {slope * 100:.3g}vw, {size})"
        rest += [f"--text-{name}: {size};", f"--text-{name}--line-height: {t['line'] / t['size']:.3g};",
                 f"--text-{name}--letter-spacing: {t.get('track', 0)}em;",
                 f"--text-{name}--font-weight: {t['weight']};"]
    rest += [f"--space-{index}: {value}px;" for index, value in enumerate(tokens["space"])]
    rest.append(f"--control: {tokens.get('control', 44)}px;")
    rest += [f"--radius-{k}: {v}px;" for k, v in tokens["radius"].items()]
    shadows = tokens["shadow"]
    rest += [f"--shadow-{k}: {v};" for k, v in shadows.items() if not k.startswith("dark-")]
    dark += [f"--shadow-{k[5:]}: {v};" for k, v in shadows.items() if k.startswith("dark-")]
    motion = tokens["motion"]
    rest += [f"--time-{k}: {motion[k]};" for k in ("press", "base", "enter")]
    rest += [f"--ease-{'out' if k == 'ease' else k}: {motion[k]};" for k in ("ease", "spring")]

    def block(selector, lines, pad=""):
        return f"{pad}{selector} {{\n" + "".join(f"{pad}  {line}\n" for line in lines) + f"{pad}}}\n"

    root = "@theme static" if tailwind else ":root"
    return ("/* Generated from tokens.json by design-tokens/theme.py css; edit the JSON, not this file. */\n"
            + block(root, light + rest)
            + block(":root", ["color-scheme: light dark;"])
            + "@media (prefers-color-scheme: dark) {\n"
            + block(':root:not([data-theme="light"])', dark, "  ") + "}\n"
            + block(':root[data-theme="dark"]', ["color-scheme: dark;", *dark])
            + block(':root[data-theme="light"]', ["color-scheme: light;"]))


def failures(tokens):
    return [r for r in check(colours(tokens), tokens["pairs"]) if "error" in r or not r["aa"]]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="write tokens.json and tokens.css from choices")
    new.add_argument("--out", required=True, type=Path, help="folder, for example docs/design")
    source = new.add_mutually_exclusive_group(required=True)
    source.add_argument("--accent", help="hex colour taken from the product's own world")
    source.add_argument("--house", action="store_true", help="copy the template's Apple-neutral tokens")
    new.add_argument("--pop", help="second colour from the same world; the darker of the two makes the band, the lighter one pops on it")
    for flag, table in (("ground", GROUNDS), ("voice", VOICES), ("shape", SHAPES), ("scale", RATIOS),
                        ("density", DENSITY), ("depth", DEPTH), ("motion", MOTION)):
        new.add_argument("--" + flag, choices=sorted(table), default=None,
                         help="omitted: derived from the accent and pop so products do not share one house default")
    new.add_argument("--force", action="store_true", help="replace an existing tokens.json")
    again = sub.add_parser("css", help="regenerate tokens.css beside a tokens.json")
    again.add_argument("tokens", type=Path)
    for command in (new, again):
        command.add_argument("--fonts", action="store_true", help="download the voice's fonts and add their @font-face rules")
        command.add_argument("--tailwind", action="store_true", help="emit the variables in a Tailwind v4 @theme block")
    a = ap.parse_args(argv)
    if a.command == "new":
        if a.accent and not is_hex(a.accent):
            ap.error("--accent must be a hex colour such as #0f766e")
        if a.pop and not is_hex(a.pop):
            ap.error("--pop must be a hex colour such as #ff7a1a")
        target = a.out / "tokens.json"
        if target.exists() and not a.force:
            ap.error(f"{target} exists; edit it and run `theme.py css`, or pass --force")
        if a.house:
            tokens = json.loads((HERE / "tokens.json").read_text(encoding="utf-8"))
        else:
            tokens = build(a.accent, a.ground, a.voice, a.shape, a.scale, a.density, a.depth, a.motion, a.pop)
        a.out.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(tokens, indent=2) + "\n", encoding="utf-8")
    else:
        target = a.tokens
        try:
            tokens = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            ap.error(str(error))
    sheet = target.with_name("tokens.css")
    problems = fonts.fetch(target.parent, tokens) if a.fonts else []
    sheet.write_text(fonts.faces(target.parent, tokens) + css(tokens, a.tailwind), encoding="utf-8")
    bad = failures(tokens)
    print(f"{target} and {sheet.name} written; {len(tokens['pairs'])} contrast pairs, {len(bad)} failing.")
    for problem in problems:
        print("Font not loaded, the fallback shows:", problem)
    if fonts.chosen(tokens) and not (a.fonts or fonts.faces(target.parent, tokens)):
        print(f"Fallback fonts for now; add --fonts to self-host {' and '.join(fonts.chosen(tokens))}.")
    for row in bad:
        print("  FAIL", row["fg"], "on", row["bg"], row.get("ratio", row.get("error")))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
