#!/usr/bin/env python3
"""Deal three design directions that a model would not have picked by habit. Standard library only.

    python3 deal.py --name "Tile Works" --kind tool \\
        --things "wall, tile, grout, chipped corner, spacer cross, wet saw, chalk line, glaze run, thumb test, offcut box" \\
        --colours "terracotta #b5532c, cobalt glaze #1f4fa3, copper green #2f8f6b, saw orange #ff7a1a, chalk blue #5b8fd6"

The first ideas are the ones every similar product already uses. So you list things
and colours from the product's own world, this script discards the first few, and deals
the rest: a thing, a composition, a type voice, a place for the colour and a surface treatment per
direction.
Same input, same deal; --round 2 deals again.
"""

import argparse
import colorsys
import hashlib
import random
import re
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOKENS = ".agents/skills/design-tokens"
SKILL = ".agents/skills/ux-quality"
SKIP_THINGS, SKIP_COLOURS = 3, 1
COMPOSITIONS = {
    "site": ("poster", "story", "ledger", "split", "instrument", "timeline"),
    "app": ("instrument", "stack", "timeline", "split", "ledger", "canvas"),
    "tool": ("timeline", "canvas", "split", "instrument", "ledger"),
}
FEEL = {  # knobs that suit each kind; theme.py owns what they mean
    "site": {"scale": ("calm", "strong", "strong"), "density": ("regular", "airy", "regular"),
             "ground": ("neutral", "tinted", "drenched")},
    "app": {"scale": ("calm", "strong", "strong"), "density": ("regular", "regular", "airy"),
            "ground": ("neutral", "tinted", "drenched")},
    "tool": {"scale": ("calm", "strong", "strong"), "density": ("compact", "regular", "regular"),
             "ground": ("neutral", "tinted", "drenched")},
}
VOICES = ("grotesque", "humanist", "geometric", "editorial", "bookish", "slab", "condensed", "rounded")
# The first direction for each kind comes from a disjoint group, so a site, an app and a tool never start on the same
# typeface; the other two directions still deal distinct voices from the rest of the pool (#178).
KIND_VOICES = {"site": ("editorial", "bookish", "slab"), "app": ("rounded", "geometric", "grotesque"),
               "tool": ("humanist", "condensed")}
SHAPES, DEPTHS, MOTIONS = ("sharp", "soft", "round"), ("flat", "soft", "lifted"), ("crisp", "smooth", "springy")
STAGES = {  # where the colour lives in the first view; without this every page ends up on one dark band
    "night": 'the first view is one deep field: class="band", one bright pop on it',
    "flood": 'the first view is filled with the accent itself, bright, ink or white on it: class="flood"',
    "paper": "no coloured field at all: the bare page, very large type, the drawing in ink and accent",
}
READS = {
    "poster": "the first screen is one picture with the type set into it",
    "story": "one picture stays and changes while short steps scroll past",
    "ledger": "large typographic rows that open in place",
    "split": "the subject stays in view while the other side changes it",
    "instrument": "one live object fills the screen, controls touch it",
    "timeline": "the time axis is the page",
    "canvas": "a surface you move around, tools float on it",
    "stack": "one thing at a time, answered, then the next",
}


def items(value):
    seen, out = set(), []
    for part in re.split(r"[,;\n]", value):
        part = " ".join(part.split())
        if part and part.lower() not in seen:
            seen.add(part.lower())
            out.append(part)
    return out


def parse_colours(value):
    out = []
    for item in items(value):
        found = re.fullmatch(r"(.*?)\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})", item)
        if not found:
            raise ValueError(f"colour {item!r} needs a name and a hex value, for example 'kelp #4b5d16'")
        out.append((found[1] or found[2], found[2]))
    return out


def rgb(colour):
    value = colour[1].lstrip("#")
    return [int(c * 2, 16) for c in value] if len(value) == 3 else [int(value[i:i + 2], 16) for i in (0, 2, 4)]


def pop_for(accent, vivid):
    """The brightest colour from the same world that is clearly another hue, or None."""
    def hue(colour):
        return colorsys.rgb_to_hsv(*(c / 255 for c in rgb(colour)))[0] * 360

    def apart(colour):
        gap = abs(hue(colour) - hue(accent)) % 360
        return min(gap, 360 - gap)

    others = [colour for colour in vivid if apart(colour) >= 35]
    return max(others, key=lambda c: min(apart(c), 90) * (max(rgb(c)) - min(rgb(c))), default=None)


def strong(colour):
    """An accent has to be findable: greys, blacks and whites are grounds, not accents."""
    return max(rgb(colour)) - min(rgb(colour)) >= 48


def deal(name, kind, things, colours, brand=None, round_=1):
    """Three directions that share nothing except the product."""
    if len(things) < 10:
        raise ValueError(f"list at least 10 things from the product's world ({len(things)} given); the first {SKIP_THINGS} are discarded")
    vivid = [colour for colour in colours if strong(colour)]
    if not brand and len(vivid) < 4:
        raise ValueError(f"list at least 4 real colours from that world, or pass --brand ({len(vivid)} given with enough "
                         "colour to be an accent; whites, blacks and greys do not count)")
    seed = hashlib.sha256(repr((name, kind, things, colours, round_)).encode()).digest()
    rng = random.Random(seed)

    def three(options):
        options = list(options)
        rng.shuffle(options)
        return options[:3]

    objects = three(things[SKIP_THINGS:])
    accents = [("brand", brand)] * 3 if brand else three(vivid[SKIP_COLOURS:])
    first_voice = rng.choice(KIND_VOICES[kind])
    other_voices = [voice for voice in VOICES if voice != first_voice]
    rng.shuffle(other_voices)
    columns = {"composition": three(COMPOSITIONS[kind]), "voice": [first_voice, *other_voices[:2]], "shape": three(SHAPES),
               "depth": three(DEPTHS), "motion": three(MOTIONS), "stage": three(STAGES), **{k: three(v) for k, v in FEEL[kind].items()}}
    return [{"thing": objects[i], "colour": accents[i], "pop": pop_for(accents[i], vivid), **{k: v[i] for k, v in columns.items()}} for i in range(3)]


def render(name, directions, out):
    lines = [f"Three directions for {name}. Finish each sentence before choosing.", ""]
    for letter, d in zip("ABC", directions):
        folder = f"{out}/{letter.lower()}"
        knobs = " ".join(f"--{k} {d[k]}" for k in ("ground", "voice", "shape", "scale", "density", "depth", "motion"))
        if d["pop"]:
            knobs = f"--pop \"{d['pop'][1]}\" {knobs}"
        lines += [
            f"{letter}. {d['thing'].upper()}, {d['composition']}: {READS[d['composition']]}.",
            f"   \"[real data] is shown as [part of: {d['thing']}]; it changes when [the user does what].\"",
            f"   accent {d['colour'][0]} {d['colour'][1]}" + (f", pop {d['pop'][0]} {d['pop'][1]}" if d["pop"] else "") + f", {d['voice']} type, {d['ground']} ground, {d['shape']} corners",
            f"   {d['stage']}: {STAGES[d['stage']]}",
            f"   python3 {TOKENS}/theme.py new --out {shlex.quote(folder)} --accent \"{d['colour'][1]}\" {knobs} --fonts",
            f"   cp {TOKENS}/components.css {shlex.quote(folder)}/ && cp {SKILL}/compositions/{d['composition']}.html {shlex.quote(folder)}/index.html && cp {SKILL}/draw.js {shlex.quote(folder)}/",
            "",
        ]
    return "\n".join(lines + [
        "Choose with four questions, in this order:",
        "  1. Does the main task get faster or clearer because of it? If it is only decoration, drop it.",
        "  2. Could a competitor use it unchanged? Then it is not yours yet; make it more specific.",
        "  3. Would someone describe it to a friend in one sentence?",
        "  4. Does it still work at 390 px, with one item, with a hundred, and with no data?",
        "Every item, list, conflict and action named in the brief stays visible, labeled and working — never drop or bury one behind a hero or click.",
        "You may swap one row between directions. If none survives, name odder things and run --round 2.",
    ])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--kind", required=True, choices=sorted(COMPOSITIONS), help="site: persuade or inform; app: personal task; tool: work all day")
    ap.add_argument("--things", required=True, help="10+ objects, gestures, sounds, marks or measurements from the product's world, comma separated, in the order they came to mind")
    ap.add_argument("--colours", "--colors", default="", help="4+ colours that really occur there, as 'name #hex', comma separated")
    ap.add_argument("--brand", help="existing brand hex; used for every direction")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--out", default=".agent/mockups", help="folder the printed commands write to")
    a = ap.parse_args(argv)
    try:
        directions = deal(a.name, a.kind, items(a.things), parse_colours(a.colours), a.brand, a.round)
    except ValueError as error:
        ap.error(str(error))
    print(render(a.name, directions, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
