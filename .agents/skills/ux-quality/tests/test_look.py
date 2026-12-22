"""look.mjs against a page with seeded defects and a clean one. Needs node, Playwright and a browser;
skipped where they are missing (the kit's own CI installs none of them)."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LOOK = Path(__file__).resolve().parents[1] / "look.mjs"
NODE = shutil.which("node")
needs_node = unittest.skipUnless(NODE, "look.mjs is a node script and the kit itself only requires Python")
HEAD = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Tide</title><style>'
CLEAN = HEAD + """
body{margin:0;padding:32px;font:16px/1.5 sans-serif;color:#111;background:#fff}
h1{font-size:48px;line-height:1.1;letter-spacing:-.02em;margin:0 0 24px}
button{min-height:48px;padding:12px 24px;border:0;background:#0f5f59;color:#fff;font:inherit}
button:hover{background:#0a4642}button:focus-visible{outline:2px solid #0f5f59;outline-offset:2px}
</style></head><body><h1>Low tide at 10:42</h1><p id="p">Six places left.</p>
<button type="button" onclick="p.textContent='Booked'">Book 2 places</button></body></html>"""
# Correct pages that once produced false alarms: scrolled lists, canvas buttons, hash routes, a stray %, a strict CSP.
ODD = CLEAN.replace("<title>", """<meta http-equiv="Content-Security-Policy" content="style-src 'unsafe-inline'"><title>""").replace("</body>", """
<div style="height:120px;overflow-y:auto"><ul>""" + "".join(f"<li>Walk number {n}</li>" for n in range(30)) + """</ul></div><p>Under the list</p>
<div style="display:flex;overflow-x:auto;width:240px">""" + "".join(f'<b style="flex:0 0 200px">Beach {n}</b>' for n in range(6)) + """</div><p>Under the strip</p>
<canvas id="c" width="200" height="60" aria-label="Tide"></canvas>
<button type="button" onclick="c.getContext('2d').fillRect(0,0,99,60)">Paint the tide</button>
<button type="button" id="fit">Fit</button><script>fit.addEventListener('click', () => {})</script>
<p><label style="padding:12px;display:inline-flex"><input type="checkbox" role="switch"> Alerts</label> <a href="#/orders">Orders</a> <a id="50%off" href="#50%off">Half price</a></p></body>""")
BROKEN = HEAD + """
body{margin:0;font:16px/1.5 sans-serif;color:#111}.pale{color:#bbb}.wide{width:900px}
button{font:inherit;padding:0;border:0;background:none}button:focus{outline:none}.up{writing-mode:vertical-rl}.cut{width:30px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.ghost:focus{outline:2px solid #fff}input::placeholder{color:#ccc}
.pic{position:relative}.pic i{position:absolute;inset:0;background:linear-gradient(#fff,#eee)}.pic b{position:relative;color:#fff}
.clip{overflow:hidden;margin:0 40px}.clip b{margin-left:-24px}
.spin{width:20px;height:20px;background:red;animation:s 1s linear infinite}@keyframes s{to{rotate:1turn}}
</style></head><body><h1>Title</h1><p class="pale">Pale words</p><div class="wide">Wide</div>
<div class="pic"><i></i><b>Over a picture</b></div><div class="spin"></div><div class="clip"><b>Sliced away</b></div>
<p class="up">Croissant</p><p class="up">Baguette</p><p class="cut">Sandwich loaf</p><p class="cut">Cinnamon bun</p><div data-slot>left over</div>
<button type="button" style="margin-top:1200px">Nothing</button><button type="button"><svg width="10" height="10"></svg></button>
<button type="button" class="ghost" onclick="this.remove()">White ring</button><input placeholder="Email"><a href="#nowhere">Lost</a><img src="missing.png"></body></html>"""


def inspect(page: str) -> tuple[int, list[dict], str]:
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "page.html"
        file.write_text(page, encoding="utf-8")
        result = subprocess.run([NODE, str(LOOK), str(file), "--out", folder, "--no-shots"],
                                capture_output=True, text=True, timeout=120, check=False)
        report = Path(folder) / "report.json"
        findings = json.loads(report.read_text(encoding="utf-8"))["findings"] if report.exists() else []
        return result.returncode, findings, result.stderr


@needs_node
class LookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.code, cls.findings, error = inspect(CLEAN)
        if cls.code == 2 and ("Playwright not found" in error or "No browser" in error):
            raise unittest.SkipTest("needs Playwright and a browser on this machine")

    def test_clean_page_has_no_failures(self) -> None:
        self.assertEqual((self.code, [f for f in self.findings if f["level"] == "FAIL"]), (0, []))

    def test_every_seeded_defect_is_found(self) -> None:
        code, findings, _ = inspect(BROKEN)
        rules = {f["rule"] for f in findings if f["level"] == "FAIL"}
        self.assertEqual(code, 1)
        self.assertLessEqual({"contrast", "sideways scroll", "invisible focus", "motion ignored", "empty slot", "dead control",
                              "no name", "text at the edge", "dead link", "image without alt", "small target", "input under 16px", "cut-off text"}, rules)
        self.assertLessEqual({"sideways text", "shortened names"}, {f["rule"] for f in findings if f["level"] == "LOOK"})
        pale = {f["where"] for f in findings if f["rule"] == "contrast"}
        self.assertTrue(any("Over a picture" in where for where in pale), "text over a gradient must be measured from pixels")
        self.assertTrue(any(where.startswith("input") for where in pale), "a pale placeholder is text too")
        self.assertIn('button "White ring"', {f["where"] for f in findings if f["rule"] == "invisible focus"})

    def test_an_opening_dialog_is_reported_and_the_page_behind_it_still_inspected(self) -> None:
        page = CLEAN.replace("</body>", """<p style="color:#ccc">Behind the dialog</p><dialog id="d"><p>Who are you?</p>
<button type="button" onclick="d.close()">Ana</button></dialog><script>d.showModal()</script></body>""")
        found = {(f["rule"], f["where"]) for f in inspect(page)[1]}
        self.assertIn("opens on a dialog", {rule for rule, _ in found})
        self.assertIn(("contrast", 'p "Behind the dialog"'), found)

    def test_a_closed_drawer_does_not_hide_the_page_from_the_inspector(self) -> None:
        for closed in ("transform:translateX(100%)", "opacity:0"):
            drawer = f'<p style="color:#ccc">Pale words</p><div role="dialog" aria-modal="true" style="position:fixed;inset:0 0 0 auto;width:300px;{closed}">Menu</div></body>'
            with self.subTest(closed=closed):
                self.assertIn("contrast", {f["rule"] for f in inspect(CLEAN.replace("</body>", drawer))[1] if f["level"] == "FAIL"})

    def test_correct_but_unusual_pages_do_not_fail(self) -> None:
        code, findings, error = inspect(ODD)
        self.assertEqual((code, [f for f in findings if f["level"] == "FAIL"]), (0, []), error)
        self.assertIn('"Fit"', {f["where"] for f in findings if f["rule"] == "silent control"})


DRAW = """
const fs = require('fs'), assert = require('assert');
const source = fs.readFileSync(process.argv[1], 'utf8');
assert(!/<\\/script/i.test(source), 'pasting the file inline must not end the script tag');
(0, eval)(source);
const { curve, edge, blob, scatter, polar, arc, scale, box, random } = Draw;
assert.deepStrictEqual(edge(100, 50, 10, 'a'), edge(100, 50, 10, 'a'));
assert.notDeepStrictEqual(edge(100, 50, 10, 'a'), edge(100, 50, 10, 'b'));
assert(edge(100, 50, 10, 'a').every(([, y]) => y >= 40 && y <= 60));
const ys = curve([[0, 0], [30, 9], [60, 9], [90, 3]]).match(/-?[\\d.]+/g).map(Number).filter((_, i) => i % 2);
assert(Math.min(...ys) >= 0 && Math.max(...ys) <= 9, 'a data curve must not overshoot');
assert(curve([[0, 1], [9, 2]], 40).endsWith('V40H0Z'));
assert(blob(0, 0, 10, 1).endsWith('Z') && !/NaN/.test(blob(0, 0, 10, 1) + arc(0, 0, 9, 0, 1) + Object.values(box(0, 0, 0, 1, 1, 1)).join()));
const dots = scatter(30, 200, 200, 12, 3);
assert(dots.length === 30 && dots.every((p, i) => dots.every((q, j) => i === j || Math.hypot(p[0] - q[0], p[1] - q[1]) >= 12)));
assert.deepStrictEqual(polar(0, 0, 10, 0).map(Math.round), [0, -10]);
assert.strictEqual(scale(15, [0, 10], [0, 1]), 1);
assert(random(1)() < 1);
"""


@needs_node
class MainActionTests(unittest.TestCase):
    def test_two_equally_quiet_buttons_are_reported_and_a_filled_one_is_not(self) -> None:
        quiet = CLEAN.replace("background:#0f5f59", "background:#ddd").replace("color:#fff", "color:#111").replace(
            "button:hover{background:#0a4642}", "button:hover{background:#ccc}")
        more = '<button type="button" onclick="p.textContent=\'Asked\'">Ask a guide</button></body>'
        code, findings, error = inspect(quiet.replace("</body>", more))
        if code == 2 and ("Playwright not found" in error or "No browser" in error):
            self.skipTest("needs Playwright and a browser on this machine")
        self.assertIn("no main action", {f["rule"] for f in findings})
        self.assertNotIn("no main action", {f["rule"] for f in inspect(CLEAN.replace("</body>", more))[1]})


@needs_node
class DrawTests(unittest.TestCase):
    def test_helpers_are_repeatable_honest_and_safe_to_inline(self) -> None:
        result = subprocess.run([NODE, "-e", DRAW, str(LOOK.with_name("draw.js"))], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)


@needs_node
class SyntaxTests(unittest.TestCase):
    def test_script_parses(self) -> None:
        self.assertEqual(subprocess.run([NODE, "--check", str(LOOK)], capture_output=True, check=False).returncode, 0)


if __name__ == "__main__":
    unittest.main()
