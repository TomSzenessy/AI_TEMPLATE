"""The parallel test runner: discovery, fast-mode filtering, exit codes, and counting."""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import run_tests  # noqa: E402 - test adds tools/ to sys.path first


def _run(argv: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        code = run_tests.main(argv)
    return code, stream.getvalue()


class RunTestsTests(unittest.TestCase):
    def _suite(self, files: dict[str, str]):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tests = Path(tmp.name) / "tests"
        tests.mkdir()
        for name, body in files.items():
            (tests / name).write_text(body, encoding="utf-8")
        return mock.patch.multiple(run_tests, TESTS_DIR=tests, SKILLS_DIR=Path(tmp.name) / "none")

    def test_slow_modules_name_real_files(self) -> None:
        # A renamed or deleted heavy module would silently fall into the fast loop's skip list.
        missing = sorted(n for n in run_tests.SLOW_MODULES if not (run_tests.TESTS_DIR / n).is_file())
        self.assertEqual(missing, [], f"stale SLOW_MODULES entries: {missing}")

    def test_fast_mode_skips_slow_modules_and_full_mode_keeps_them(self) -> None:
        with self._suite({"test_a.py": "", "test_b.py": ""}), mock.patch.object(run_tests, "SLOW_MODULES", frozenset({"test_b.py"})):
            fast = [pattern for _, _, pattern in run_tests._discover_targets(fast=True)]
            full = [pattern for _, _, pattern in run_tests._discover_targets(fast=False)]
        self.assertEqual(fast, ["test_a.py"])
        self.assertEqual(sorted(full), ["test_a.py", "test_b.py"])

    def test_passing_suites_exit_zero_and_sum_counts(self) -> None:
        ok = "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): pass\n    def test_y(self): pass\n"
        with self._suite({"test_a.py": ok, "test_b.py": ok}):
            code, out = _run(["--jobs", "2"])
        self.assertEqual(code, 0, out)
        self.assertIn("OK (full): 4 tests across 2 suites", out)

    def test_a_failing_suite_exits_one_and_names_the_module(self) -> None:
        ok = "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): pass\n"
        bad = "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): self.fail('boom')\n"
        with self._suite({"test_ok.py": ok, "test_bad.py": bad}):
            code, out = _run(["--jobs", "2"])
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL  ", out)
        self.assertIn("test_bad.py", out)
        self.assertIn("boom", out)
        self.assertIn("1/2 suite(s) failed", out)

    def test_count_uses_the_last_ran_line_not_a_test_s_own_output(self) -> None:
        noisy = ("import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n"
                 "        print('Ran 99 tests in 0.1s')\n")
        with self._suite({"test_noisy.py": noisy}):
            code, out = _run(["--jobs", "1"])
        self.assertEqual(code, 0, out)
        self.assertIn("1 tests across 1 suites", out)


if __name__ == "__main__":
    unittest.main()
