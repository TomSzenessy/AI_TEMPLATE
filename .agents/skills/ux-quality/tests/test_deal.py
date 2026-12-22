import importlib.util
import re
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TOKENS = SKILL.parent / "design-tokens"


def load(path):
    spec = importlib.util.spec_from_file_location("ux_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(path.parent))
    return module


deal, theme = load(SKILL / "deal.py"), load(TOKENS / "theme.py")
THINGS = [f"thing {n}" for n in range(12)]
COLOURS = [("chalk", "#f4f4f2"), ("sea", "#0f6f7a"), ("kelp", "#4b5d16"), ("rust", "#a03c12"), ("hi-vis", "#f2e205")]
VIVID = COLOURS[1:]


class DealTests(unittest.TestCase):
    def test_directions_share_nothing_and_skip_the_obvious(self) -> None:
        for kind in deal.COMPOSITIONS:
            for round_ in range(1, 6):
                dealt = deal.deal("Low Water", kind, THINGS, COLOURS, round_=round_)
                self.assertEqual(len(dealt), 3)
                for key in ("thing", "colour", "composition", "voice", "shape", "depth", "motion", "stage"):
                    self.assertEqual(len({str(d[key]) for d in dealt}), 3, key)
                self.assertTrue({d["thing"] for d in dealt}.isdisjoint(THINGS[: deal.SKIP_THINGS]))
                self.assertTrue({d["colour"] for d in dealt}.isdisjoint([COLOURS[0], VIVID[0]]))

    def test_same_input_same_deal_and_a_new_round_differs(self) -> None:
        args = ("Low Water", "site", THINGS, COLOURS)
        self.assertEqual(deal.deal(*args), deal.deal(*args))
        self.assertNotEqual(deal.deal(*args), deal.deal(*args, round_=2))

    def test_the_pop_is_clearly_another_hue_and_reaches_the_printed_command(self) -> None:
        world = [("sea", "#0f6f7a"), ("teal", "#127a70"), ("rust", "#a03c12"), ("buoy", "#ff7a1a")]
        self.assertEqual(deal.pop_for(world[0], world), world[3])
        self.assertIsNone(deal.pop_for(world[0], world[:2]))
        dealt = deal.deal("Low Water", "site", THINGS, COLOURS)
        self.assertIn(f'--pop "{dealt[0]["pop"][1]}"', deal.render("Low Water", dealt, "x"))

    def test_short_lists_are_refused_with_the_reason(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least 10 things"):
            deal.deal("x", "app", THINGS[:9], COLOURS)
        with self.assertRaisesRegex(ValueError, "at least 4 real colours"):
            deal.deal("x", "app", THINGS, COLOURS[:3])
        with self.assertRaisesRegex(ValueError, "needs a name and a hex"):
            deal.parse_colours("kelp")
        self.assertEqual({d["colour"][1] for d in deal.deal("x", "app", THINGS, [], brand="#0f766e")}, {"#0f766e"})

    def test_every_dealt_choice_exists(self) -> None:
        choices = {"ground": theme.GROUNDS, "scale": theme.RATIOS, "density": theme.DENSITY}
        for feel in deal.FEEL.values():
            for knob, values in feel.items():
                self.assertLessEqual(set(values), set(choices[knob]))
        for values, table in ((deal.VOICES, theme.VOICES), (deal.SHAPES, theme.SHAPES),
                              (deal.DEPTHS, theme.DEPTH), (deal.MOTIONS, theme.MOTION)):
            self.assertEqual(set(values), set(table))
        used = {name for names in deal.COMPOSITIONS.values() for name in names}
        self.assertEqual(used, {path.stem for path in (SKILL / "compositions").glob("*.html")})
        self.assertEqual(used, set(deal.READS))

    def test_compositions_use_only_known_variables(self) -> None:
        defined = set(re.findall(r"(--[a-z0-9-]+):", theme.css(theme.build("#0f766e"))))
        for path in (SKILL / "compositions").glob("*.html"):
            text = path.read_text(encoding="utf-8")
            own = set(re.findall(r"(--[a-z0-9-]+):", text)) | set(re.findall(r"setProperty\('(--[a-z0-9-]+)'", text))
            with self.subTest(path=path.name):
                self.assertEqual(set(re.findall(r"var\((--[a-z0-9-]+)", text)) - defined - own, set())


if __name__ == "__main__":
    unittest.main()
