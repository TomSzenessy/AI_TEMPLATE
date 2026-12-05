import json
import tempfile
import unittest
from pathlib import Path
import importlib.util

MOD_PATH = Path(__file__).resolve().parents[1] / "check_tells.py"
SPEC = importlib.util.spec_from_file_location("ux_check_tells", MOD_PATH)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MOD)


class CheckTellsTests(unittest.TestCase):
    def test_flags_default_ai_font_and_color(self) -> None:
        tells = json.loads((MOD_PATH.parent / "known-tells.json").read_text(encoding="utf-8"))
        tokens = {
            "color": {"bg": "#09090b", "accent": "#d97757", "surface": "#18222f"},
            "font": {"display": "'Space Grotesk', sans-serif", "body": "'IBM Plex Sans', sans-serif"},
        }
        findings = MOD.scan_tokens(tokens, tells)
        found = {(f["kind"], f["value"]) for f in findings}
        self.assertEqual(found, {("color", "#09090b"), ("color", "#d97757"), ("font", "Space Grotesk")})

    def test_allow_tells_suppresses_conscious_choices(self) -> None:
        tells = json.loads((MOD_PATH.parent / "known-tells.json").read_text(encoding="utf-8"))
        tokens = {
            "allow_tells": ["Inter", "#09090b"],
            "color": {"bg": "#09090b"},
            "font": {"body": "Inter, system-ui"},
        }
        self.assertEqual(MOD.scan_tokens(tokens, tells), [])

    def test_flags_the_chosen_font_and_not_its_fallbacks(self) -> None:
        tells = json.loads((MOD_PATH.parent / "known-tells.json").read_text(encoding="utf-8"))
        tokens = {"font": {"sans": "system-ui, Segoe UI, Roboto, Arial, sans-serif"}}
        self.assertEqual(MOD.scan_tokens(tokens, tells), [])

    def test_reads_fonts_written_as_lists_and_token_objects(self) -> None:
        tells = json.loads((MOD_PATH.parent / "known-tells.json").read_text(encoding="utf-8"))
        tokens = {
            "font": {"plain": ["Inter", "sans-serif"], "wrapped": {"$value": ["Geist", "sans-serif"]}},
            "typography": {"h1": {"$value": {"fontFamily": "Syne"}}},
            "color": {"ramp": ["#ffffff", "#09090b"]},
        }
        found = sorted(f["value"] for f in MOD.scan_tokens(tokens, tells))
        self.assertEqual(found, ["#09090b", "Geist", "Inter", "Syne"])

    def test_the_bundled_default_tokens_pass(self) -> None:
        defaults = MOD_PATH.parents[1] / "design-tokens" / "tokens.json"
        self.assertEqual(MOD.main([str(defaults), "--strict", "--json"]), 0)

    def test_strict_cli_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "tokens.json"
            p.write_text(json.dumps({"color": {"bg": "#f4f1ea"}}), encoding="utf-8")
            self.assertEqual(MOD.main([str(p), "--json"]), 0)
            self.assertEqual(MOD.main([str(p), "--strict", "--json"]), 1)


if __name__ == "__main__":
    unittest.main()
