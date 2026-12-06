"""Tests for declarative project guardrails, diff bar-lowering scan, and outcome metrics."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures import template_only  # noqa: E402 - test adds fixtures/ to sys.path first
from kit import gitsync, guardrails, risk  # noqa: E402 - test adds tools/ to sys.path first


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


class GuardrailsTests(unittest.TestCase):
    def _write(self, root: Path, rel: str, content: str) -> None:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def test_ban_rules_enforce_paths_and_allow_exemptions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"

[[guardrails.ban]]
id = "no-use-effect"
pattern = '\\buseEffect\\s*\\('
paths = ["src/**"]
allow = ["src/framework/**"]
message = "Derive state during render or use a framework hook in src/framework/."
""")
            self._write(root, "src/app/Page.tsx", "export function Page() { useEffect(() => {}, []); }\n")
            self._write(root, "src/framework/hook.ts", "export const ok = () => useEffect(() => {});\n")
            files = ["project.toml", "src/app/Page.tsx", "src/framework/hook.ts"]
            findings = guardrails.ban_findings(root, files=files)
            self.assertEqual(len(findings), 1, findings)
            self.assertIn("src/app/Page.tsx:1 [no-use-effect]:", findings[0])

    def test_invalid_ban_regex_is_a_finding_not_a_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"

[[guardrails.ban]]
id = "broken"
pattern = "[unclosed"
message = "fix it"
""")
            findings = guardrails.ban_findings(root, files=["project.toml"])
            self.assertEqual(len(findings), 1)
            self.assertIn("invalid regex", findings[0])

    def test_bar_lowering_flags_only_new_unexplained_shortcuts_in_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init", "-b", "main")
            _git(root, "config", "user.email", "t@example.com")
            _git(root, "config", "user.name", "Tester")
            self._write(root, "project.toml", 'schema = 1\nname = "demo"\nkind = "app"\n[repository]\ndefault_branch = "main"\n')
            self._write(root, "app.py", "x = 1  # noqa\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "init")
            _git(root, "checkout", "-b", "feat/test")
            # Legacy noqa on line 1 stays untouched; add one unexplained noqa, one justified noqa, one skipped test
            self._write(root, "app.py",
                        "x = 1  # noqa\n"
                        "y = 2  # noqa: E501\n"
                        "z = 3  # noqa: BLE001 - intentional fallback\n"
                        "@unittest.skip('later')\n"
                        "def test_x(): pass\n")
            findings = guardrails.bar_lowering_findings(root, base="main")
            self.assertEqual(len(findings), 2, findings)
            self.assertTrue(any("app.py:2" in f and "noqa" in f for f in findings), findings)
            self.assertTrue(any("app.py:4" in f and "skipped test" in f for f in findings), findings)

    def test_revert_rate_flags_elevated_reverts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init", "-b", "main")
            _git(root, "config", "user.email", "t@example.com")
            _git(root, "config", "user.name", "Tester")
            for idx in range(10):
                self._write(root, "a.txt", f"{idx}\n")
                _git(root, "add", "a.txt")
                msg = f'Revert "bad change {idx}"' if idx < 3 else f"feat: good {idx}"
                _git(root, "commit", "-m", msg)
            findings = guardrails.revert_rate_findings(root)
            self.assertEqual(len(findings), 1)
            self.assertIn("30.0%", findings[0])

    def test_adr_ratio_warns_only_for_large_product_surfaces(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"

[[surfaces]]
id = "api"
path = "src"
kind = "code"
status = "active"
owner = "team"
quality_oracle = "tests"
verification = [["true"]]
""")
            self._write(root, "src/big.py", "\n".join(f"x_{i} = {i}" for i in range(60)) + "\n")
            files = ["project.toml", "src/big.py"]
            # Warn threshold lowered to 50 for fast test
            findings = guardrails.adr_ratio_findings(root, files=files, warn_ratio=50)
            self.assertEqual(len(findings), 1)
            self.assertIn("0 ADRs", findings[0])
            self._write(root, "docs/adr/0001-arch.md", "# Decision\n")
            self._write(root, "docs/adr/0002-db.md", "# Decision 2\n")
            self.assertEqual(guardrails.adr_ratio_findings(root, files=files + ["docs/adr/0001-arch.md", "docs/adr/0002-db.md"], warn_ratio=50), [])

    def test_add_ban_and_boundary_scaffold_and_scan_existing_weeds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", 'schema = 1\nname = "demo"\nkind = "app"\n')
            self._write(root, "src/ui/page.ts", "import { db } from '../server/db';\nsetTimeout(() => {}, 10);\n")
            self._write(root, "src/server/db.ts", "export const db = 1;\n")
            ban_out = "\n".join(guardrails.add_ban(root, "no-timeout", r"\bsetTimeout\s*\(", "Use scheduler.\nNo ad-hoc timers.", paths=["src/**"]))
            self.assertIn("Existing occurrences to clean up (1)", ban_out)
            self.assertIn("src/ui/page.ts:2", ban_out)
            bound_out = "\n".join(guardrails.add_boundary(root, ["src/ui/**"], ["src/server/**"], "Call API contract."))
            self.assertIn("Existing boundary violations to fix (1)", bound_out)
            self.assertIn("src/ui/page.ts:1", bound_out)

    def test_strict_bar_runs_even_without_ban_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init", "-b", "main")
            _git(root, "config", "user.email", "t@example.com")
            _git(root, "config", "user.name", "Tester")
            self._write(root, "project.toml", 'schema = 1\nname = "demo"\nkind = "app"\n[repository]\ndefault_branch = "main"\n[guardrails]\nstrict_bar = true\n')
            self._write(root, "app.py", "x = 1\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "init")
            _git(root, "checkout", "-b", "feat/strict")
            self._write(root, "app.py", "x = 1\ny = 2  # noqa\n")
            findings = guardrails.ban_findings(root, files=["project.toml", "app.py"])
            self.assertEqual(len(findings), 1, findings)
            self.assertIn("noqa", findings[0])

    def test_unused_capabilities_and_autonomy_and_rebase_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init", "-b", "main")
            _git(root, "config", "user.email", "t@example.com")
            _git(root, "config", "user.name", "Tester")
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"
[repository]
default_branch = "main"
[autonomy]
autonomous = ["bug fixes", "tests"]
owner_gated = ["payments"]
""")
            self._write(root, "shared.py", "x = 1\n")
            self._write(root, ".agents/skills/ghost-skill/SKILL.md", "# Ghost\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "init")
            # Unused skill flagged
            unused = guardrails.unused_capability_findings(root, files=["project.toml", ".agents/skills/ghost-skill/SKILL.md"])
            self.assertEqual(len(unused), 1)
            self.assertIn("ghost-skill", unused[0])
            # Autonomy parsed cleanly
            auto, gated = risk.autonomy_rules({"autonomy": {"autonomous": ["tests"], "owner_gated": ["payments"]}})
            self.assertEqual((auto, gated), (["tests"], ["payments"]))
            # Rebase check detects overlap when main also touched shared.py
            _git(root, "checkout", "-b", "feat/work")
            self._write(root, "shared.py", "x = 2\n")
            _git(root, "commit", "-am", "feat edit")
            _git(root, "checkout", "main")
            self._write(root, "shared.py", "x = 3\n")
            _git(root, "commit", "-am", "main edit")
            _git(root, "checkout", "feat/work")
            code, msg = gitsync.rebase_check(root, apply=False)
            self.assertEqual(code, 0)
            self.assertIn("Overlap on 1 path(s)", msg)
            self.assertIn("shared.py", msg)

    def _repo(self, root: Path, project: str) -> None:
        _git(root, "init", "-b", "main")
        _git(root, "config", "user.email", "t@example.com")
        _git(root, "config", "user.name", "Tester")
        self._write(root, "project.toml", project)
        self._write(root, "shared.py", "x = 1\n")
        _git(root, "add", ".")
        _git(root, "commit", "-m", "init")

    _MIN = 'schema = 1\nname = "demo"\nkind = "app"\n[repository]\ndefault_branch = "main"\n'

    def test_rebase_apply_rebases_cleanly_refuses_dirty_and_aborts_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._repo(root, self._MIN)
            _git(root, "checkout", "-b", "feat/work")
            self._write(root, "feature.py", "y = 1\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "feature")
            _git(root, "checkout", "main")
            self._write(root, "other.py", "z = 1\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "main moves")
            _git(root, "checkout", "feat/work")
            code, msg = gitsync.rebase_check(root, apply=False)
            self.assertEqual(code, 0)
            self.assertIn("1 behind", msg)
            self.assertIn("No file overlap", msg)
            self.assertIn("APPLY=1", msg)
            self._write(root, "dirty.txt", "x\n")
            code, msg = gitsync.rebase_check(root, apply=True)
            self.assertEqual(code, 1)
            self.assertIn("dirty tree", msg)
            (root / "dirty.txt").unlink()
            code, msg = gitsync.rebase_check(root, apply=True)
            self.assertEqual(code, 0, msg)
            self.assertIn("Rebased cleanly", msg)
            self.assertTrue((root / "other.py").exists())

    def test_rebase_apply_aborts_on_conflict_and_leaves_the_branch_intact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._repo(root, self._MIN)
            _git(root, "checkout", "-b", "feat/work")
            self._write(root, "shared.py", "x = 2\n")
            _git(root, "commit", "-am", "ours")
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout
            _git(root, "checkout", "main")
            self._write(root, "shared.py", "x = 3\n")
            _git(root, "commit", "-am", "theirs")
            _git(root, "checkout", "feat/work")
            code, msg = gitsync.rebase_check(root, apply=True)
            self.assertEqual(code, 1)
            self.assertIn("conflicted and was aborted", msg)
            now = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout
            self.assertEqual(now, head)
            self.assertFalse((root / ".git" / "rebase-merge").exists())

    def test_add_ban_writes_valid_toml_and_rejects_what_toml_cannot_hold(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", self._MIN)
            report = guardrails.add_ban(root, "no-foo", 'foo\\d+ "x"', 'Use "bar" instead')
            self.assertIn("0 (clean)", report[-1])
            before = (root / "project.toml").read_text(encoding="utf-8")
            with self.assertRaises(guardrails.RepoctlError) as ctx:
                guardrails.add_ban(root, "bad-ctl", "x", "has a control char \x7f")
            self.assertIn("invalid TOML", str(ctx.exception))
            self.assertEqual((root / "project.toml").read_text(encoding="utf-8"), before)
            with self.assertRaises(guardrails.RepoctlError) as ctx:
                guardrails.add_ban(root, "", "", "msg")
            self.assertIn("ID and PATTERN", str(ctx.exception))

    def test_add_boundary_reports_only_violations_the_new_rule_introduces(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", self._MIN)
            self._write(root, "pkg/a.py", "from pkg import b\n")
            self._write(root, "pkg/b.py", "x = 1\n")
            first = guardrails.add_boundary(root, ["pkg/a.py"], ["pkg/b.py"], "same reason")
            self.assertIn("violations to fix (1)", first[1])
            # A second rule with an identical reason must not re-claim the first rule's violation.
            self._write(root, "pkg/c.py", "x = 1\n")
            second = guardrails.add_boundary(root, ["pkg/a.py"], ["pkg/c.py"], "same reason")
            self.assertIn("0 (clean)", second[-1])

    @template_only
    def test_template_branch_has_no_bar_lowering_shortcuts(self) -> None:
        self.assertEqual(guardrails.bar_lowering_findings(ROOT), [])


if __name__ == "__main__":
    unittest.main()
