import hashlib
import http.client
import io
import itertools
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from _load import load, ROOT

theme = load("theme")
fonts = theme.fonts
DEFINED = re.compile(r"(--[a-z0-9-]+):")
USED = re.compile(r"var\((--[a-z0-9-]+)")


def quiet(argv):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return theme.main(argv)


class Theme(unittest.TestCase):
    def test_every_accent_and_ground_passes_contrast_in_both_schemes(self):
        shades = ((.2, .01), (.35, .1), (.5, .15), (.62, .2), (.75, .17), (.88, .18), (.95, .02))
        for hue, (light, chroma), ground in itertools.product(range(0, 360, 40), shades, theme.GROUNDS):
            accent = theme.oklch(light, chroma, hue)
            with self.subTest(accent=accent, ground=ground):
                self.assertEqual(theme.failures(theme.build(accent, ground)), [])

    def test_every_pop_reads_on_every_band(self):
        for hue, other, light in itertools.product(range(0, 360, 60), range(0, 360, 60), (.25, .5, .75, .95)):
            tokens = theme.build(theme.oklch(.5, .15, hue), pop=theme.oklch(light, .15, other))
            with self.subTest(accent=hue, pop=other, light=light):
                self.assertEqual(theme.failures(tokens), [])
        for pair in (("#0f766e", "#ffb224"), ("#ffb224", "#0f766e")):  # the darker one is always the band
            colour = theme.build(pair[0], pop=pair[1])["color"]
            self.assertEqual((colour["accent"], colour["pop"]), (pair[0], "#ffb224"))
            self.assertLess(abs(theme.to_oklch(colour["band"])[2] - theme.to_oklch("#0f766e")[2]), 12)

    def test_the_declared_pairs_cover_what_the_components_really_combine(self):
        with open(os.path.join(ROOT, "tokens.json"), encoding="utf-8") as fh:
            template = json.load(fh)
        self.assertEqual(template["pairs"], theme.pairs())
        self.assertEqual(theme.failures(template), [])
        listed = {tuple(row[:2]) for row in theme.pairs()}
        for text in ("text", "text-muted", "accent-text", "danger", "success", "warning"):
            for ground in ("bg", "surface", "surface-2", "surface-3", "surface-hover"):
                self.assertIn((text, ground), listed)
        for text in ("on-band", "on-band-muted", "on-band-danger", "on-band-success", "on-band-warning"):
            for ground in ("band", "band-raised", "band-hover"):
                self.assertIn((text, ground), listed)
        self.assertLessEqual({("on-accent", "accent"), ("on-accent", "accent-hover"), ("on-pop", "pop"), ("on-pop", "pop-hover"),
                              ("pop", "band")}, listed)

    def test_hover_grounds_are_solved_tokens_not_mixes(self):
        with open(os.path.join(ROOT, "components.css"), encoding="utf-8") as fh:
            for line in fh:
                if ":hover" in line and "color-mix" in line:
                    self.assertIn("transparent", line)  # over a solved tier it stays between two solved tiers

    def test_accent_is_kept_when_text_already_reads_on_it(self):
        self.assertEqual(theme.build("#0f766e")["color"]["accent"], "#0f766e")
        self.assertEqual(theme.build("#ffcc00")["color"]["accent"], "#ffcc00")

    def test_oklch_round_trip(self):
        for value in ("#0f766e", "#e8590c", "#7f7f7f", "#1d4ed8"):
            self.assertEqual(theme.oklch(*theme.to_oklch(value)), value)

    def test_generated_tokens_have_the_template_roles(self):
        with open(os.path.join(ROOT, "tokens.json"), encoding="utf-8") as fh:
            template = json.load(fh)
        built = theme.build("#0f766e")
        for group in ("type", "radius", "shadow", "motion"):
            self.assertEqual(set(built[group]), set(template[group]), group)
        self.assertEqual(set(built["color"]), set(template["color"]))
        self.assertEqual(set(built["color"]["dark"]), set(template["color"]["dark"]))
        self.assertEqual(built["space"], template["space"])

    def test_component_sheet_uses_only_variables_the_tokens_define(self):
        with open(os.path.join(ROOT, "tokens.json"), encoding="utf-8") as fh:
            template = json.load(fh)
        with open(os.path.join(ROOT, "components.css"), encoding="utf-8") as fh:
            used = set(USED.findall(fh.read())) - {"--value"}  # set per meter
        for tokens in (template, theme.build("#0f766e")):
            self.assertEqual(used - set(DEFINED.findall(theme.css(tokens))), set())

    def test_cli_writes_refuses_to_overwrite_and_reports_broken_edits(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(quiet(["new", "--out", folder, "--accent", "#0f766e"]), 0)
            with self.assertRaises(SystemExit):
                quiet(["new", "--out", folder, "--house"])
            self.assertEqual(quiet(["new", "--out", folder, "--house", "--force"]), 0)
            path = os.path.join(folder, "tokens.json")
            with open(path, encoding="utf-8") as fh:
                tokens = json.load(fh)
            tokens["color"]["text"] = "#cccccc"
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(tokens, fh)
            self.assertEqual(quiet(["css", path]), 1)
            self.assertEqual(quiet(["css", path, "--tailwind"]), 1)
            with open(os.path.join(folder, "tokens.css"), encoding="utf-8") as fh:
                self.assertIn("@theme", fh.read())

    def test_every_voice_has_its_fonts_pinned(self):
        for voice in set(theme.VOICES) - {"system"}:
            tokens = theme.build("#0f766e", voice=voice)
            lead = {stack.split(",")[0].strip("' ") for key, stack in tokens["font"].items() if key != "mono"}
            self.assertEqual(set(fonts.chosen(tokens)), lead, voice)
        self.assertEqual(fonts.chosen(theme.build("#0f766e", voice="system")), [])

    def test_omitted_choices_vary_by_accent_instead_of_a_shared_house_default(self):
        accents = ("#0f766e", "#b5532c", "#1f4fa3", "#2f8f6b", "#ff7a1a", "#5b8fd6", "#8a4b1f", "#6f7c85",
                   "#c8912c", "#e8c56a", "#c94a38")
        built = [theme.build(accent) for accent in accents]
        voices = {tokens["_choices"]["voice"] for tokens in built}
        grounds = {tokens["_choices"]["ground"] for tokens in built}
        self.assertNotIn("system", voices, "a product with an accent must not silently fall back to the house typeface")
        self.assertGreater(len(voices), 2)
        self.assertEqual(grounds, set(theme.GROUNDS))
        for accent, tokens in zip(accents, built):
            self.assertEqual(tokens["_choices"]["voice"], theme.derived(accent)["voice"])
            self.assertEqual(tokens["_choices"]["ground"], theme.derived(accent)["ground"])
            self.assertEqual(theme.failures(tokens), [])

    def test_fonts_are_written_only_when_the_hash_matches(self):
        tokens = theme.build("#0f766e", voice="geometric")
        with tempfile.TemporaryDirectory() as folder:
            wrong = fonts.fetch(folder, tokens, lambda url, timeout: io.BytesIO(b"not the font"))
            self.assertIn("pinned hash", wrong[0])
            self.assertEqual((os.listdir(folder), fonts.faces(folder, tokens)), ([], ""))

            def cut_short(url, timeout):
                raise http.client.IncompleteRead(b"half")
            self.assertIn("IncompleteRead", fonts.fetch(folder, tokens, cut_short)[0])

            def offline(url, timeout):
                raise OSError("no network")
            self.assertIn("no network", fonts.fetch(folder, tokens, offline)[0])
            data = b"font bytes"
            table = {"Figtree": [("p@1", "figtree", "300 900", hashlib.sha256(data).hexdigest())]}
            with mock.patch.object(fonts, "FONTS", table):
                self.assertEqual(fonts.fetch(folder, tokens, lambda url, timeout: io.BytesIO(data)), [])
                self.assertIn("url(fonts/figtree.woff2)", fonts.faces(folder, tokens))

    def test_bad_accent_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(SystemExit):
            quiet(["new", "--out", folder, "--accent", "teal"])


if __name__ == "__main__":
    unittest.main()
