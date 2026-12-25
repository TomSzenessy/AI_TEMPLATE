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
        for values, table in ((deal.VOICES, set(theme.VOICES) - {"system"}), (deal.SHAPES, theme.SHAPES),
                              (deal.DEPTHS, theme.DEPTH), (deal.MOTIONS, theme.MOTION)):
            self.assertEqual(set(values), set(table))
        self.assertNotIn("system", deal.VOICES, "the generic house typeface is not dealt as a product direction")
        used = {name for names in deal.COMPOSITIONS.values() for name in names}
        self.assertEqual(used, {path.stem for path in (SKILL / "compositions").glob("*.html")})
        self.assertEqual(used, set(deal.READS))

    def test_distinct_products_get_distinct_dealt_voices_and_palettes(self) -> None:
        briefs = (
            ("Seed Library", "site",
             "seed packet, wooden drawer, germination tray, soil block, trowel, label stake, watering can, drying rack, ledger card, paper envelope, sprout, root ball",
             "kraft #b58b5a, leaf #3f7a35, ochre #c8912c, ink #1e2a24, clay #9a4f34"),
            ("Beekeeping", "app",
             "smoker, hive frame, queen cage, wax foundation, hood veil, honey supers, propolis, bee brush, pollen basket, hive tool, landing board, swarm cluster",
             "honey #d99a1e, wax #e8c56a, propolis #7a4a1f, leaf #4f7d38, smoke #6f7a80"),
            ("Vet Ward Board", "tool",
             "cage tag, IV line, surgery board, round chart, syringe, monitoring clip, treatment tray, scanner, ward door, clipboard, colored collar, recovery pen",
             "scrub #2f7d7a, alert #c94a38, iodine #9c5a20, glove #2f6fb0, slate #3d4a55"),
        )
        self.assertEqual(set(deal.KIND_VOICES), set(deal.COMPOSITIONS))
        self.assertEqual(set().union(*map(set, deal.KIND_VOICES.values())), set(deal.VOICES))
        for kind_a in deal.KIND_VOICES:
            for kind_b in deal.KIND_VOICES:
                if kind_a < kind_b:
                    self.assertTrue(set(deal.KIND_VOICES[kind_a]).isdisjoint(deal.KIND_VOICES[kind_b]), (kind_a, kind_b))
        deals = [deal.deal(name, kind, deal.items(things), deal.parse_colours(colours)) for name, kind, things, colours in briefs]
        first = [directions[0] for directions in deals]
        self.assertEqual(len({d["voice"] for d in first}), 3, "site, app and tool deals must not converge on one typeface")
        self.assertEqual(len({d["colour"] for d in first}), 3, "deals must not converge on one accent palette")
        self.assertEqual(len({d["stage"] for d in first}), 3, "deals must not converge on one colour strategy")
        self.assertEqual(len({d["composition"] for d in first}), 3, "deals must not converge on one layout")
        self.assertGreaterEqual(len({d["voice"] for directions in deals for d in directions}), 4)
        self.assertFalse({d["voice"] for directions in deals for d in directions} & {"system"})

    def test_compositions_use_only_known_variables(self) -> None:
        defined = set(re.findall(r"(--[a-z0-9-]+):", theme.css(theme.build("#0f766e"))))
        for path in (SKILL / "compositions").glob("*.html"):
            text = path.read_text(encoding="utf-8")
            own = set(re.findall(r"(--[a-z0-9-]+):", text)) | set(re.findall(r"setProperty\('(--[a-z0-9-]+)'", text))
            with self.subTest(path=path.name):
                self.assertEqual(set(re.findall(r"var\((--[a-z0-9-]+)", text)) - defined - own, set())


if __name__ == "__main__":
    unittest.main()
