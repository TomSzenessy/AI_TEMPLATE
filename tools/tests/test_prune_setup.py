"""Setup pruning (#169): the template never prunes itself; a cloned project does.

`core.self_prune` is a no-op while `[repository].is_template = true`, and the
audited `make prune-setup` final sweep refuses in the template, refuses until
setup verifies complete (identity, accepted vision/stack, no pending guided or
bootstrap state, clean tree, blocking kit checks), and otherwise removes
exactly the `[template].prune` paths. Every destructive case here runs in a
throwaway copy of this tree flipped to `is_template = false`; the real
template tree is only ever read (and, for the dry-run, listed).
"""

from __future__ import annotations

import contextlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(Path(__file__).resolve().parent))  # `fixtures`, however this file is invoked (#33)
from fixtures import git_in, template_only  # noqa: E402  shared builders (#43)

from kit.core import repository_files, self_prune  # noqa: E402
from kit.gitinfo import path_matches  # noqa: E402

SETUP_MODULES = [
    "tools/kit/guided.py", "tools/kit/bootstrap.py", "tools/kit/adopt.py",
    "tools/kit/semantic.py", "tools/kit/semantic_inventory.py", "tools/kit/semantic_transport.py",
    "tools/kit/trial.py", "tools/kit/evals.py",
]
SETUP_TESTS = [
    "tools/tests/test_semantic_code.py", "tools/tests/test_guided_init.py",
    "tools/tests/test_init_identity.py", "tools/tests/test_eval_checkout.py",
    "tools/tests/test_trial_friction.py", "tools/tests/test_trial_report.py",
    "tools/tests/test_headless_finish.py",
]
# Files a project runs daily: never matched by [template].prune, present forever.
SURVIVORS = [
    "tools/kit/scaffold.py", "tools/kit/commands.py", "tools/kit/checks.py", "tools/kit/derive.py",
    "tools/kit/kitlock.py", "tools/kit/registry.py", "tools/kit/checkrun.py", "tools/kit/core.py",
    "tools/kit/config.py", "tools/kit/session.py", "tools/kit/risk.py", "tools/kit/garden.py",
    "tools/kit/navigate.py", "tools/kit/docs.py", "tools/kit/hygiene.py",
]


def prune_patterns(root: Path) -> list[str]:
    template = tomllib.loads((root / "project.toml").read_text(encoding="utf-8")).get("template", {})
    return list(template.get("prune", [])) if isinstance(template, dict) else []


def matched_in(root: Path, tracked: list[str]) -> set[str]:
    patterns = prune_patterns(root)
    return {path for path in tracked if any(path_matches(path, pattern) for pattern in patterns)}


def run_prune_setup(root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(root / "tools" / "repoctl.py"), "--root", str(root), "prune-setup", *extra],
        capture_output=True, text=True, timeout=300)


def listed_paths(output: str, verb: str) -> set[str]:
    return set(re.findall(rf"(?m)^  {verb}: (\S+) \(\d+ lines\)$", output))


@template_only  # reads and (in copies) flips the template tree this suite ships with
class PruneSetupTests(unittest.TestCase):
    def flipped_copy(self) -> Path:
        """A throwaway copy of the template flipped to a cloned project (is_template = false).

        Tracked files only (working-tree content): a whole-tree copy would drag
        host-local state such as `.claude/worktrees/` into the kit checks."""
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, directory, True)
        root = directory / "project"
        for relative in git_in(ROOT, "ls-files", "-z").stdout.split("\0"):
            if not relative:
                continue
            source = ROOT / relative
            if source.is_file() and not source.is_symlink():
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, root / relative)
        for relative in SETUP_MODULES + SETUP_TESTS:  # present even before they are committed
            source = ROOT / relative
            if source.is_file() and not (root / relative).is_file():
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, root / relative)
        manifest = (root / "project.toml").read_text(encoding="utf-8")
        flipped, count = re.subn(r"(?m)^is_template = true$", "is_template = false", manifest, count=1)
        self.assertEqual(count, 1)
        (root / "project.toml").write_text(flipped, encoding="utf-8")
        readme = (root / "README.md").read_text(encoding="utf-8")
        marker = "<!-- repoctl:project-readme -->"
        self.assertIn(marker, readme)
        project = tomllib.loads(flipped)
        identity = f"> Project initialized: **{project['name']}** (`{project['kind']}`). Keep this identity,"
        (root / "README.md").write_text(readme.replace(marker, f"{marker}\n{identity}", 1), encoding="utf-8")
        return root

    def expected_set(self, root: Path) -> set[str]:
        # The same file list `prune-setup` resolves its globs against.
        return matched_in(root, repository_files(root))

    def assert_template_untouched(self) -> None:
        for relative in SETUP_MODULES + SETUP_TESTS + SURVIVORS:
            self.assertTrue((ROOT / relative).is_file(), relative)

    def test_self_prune_is_a_noop_in_the_template(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            removed = self_prune(ROOT, SETUP_MODULES + SETUP_TESTS + ["tools/kit/scaffold.py"])
        self.assertEqual(removed, [])
        self.assertIn("is_template = true", output.getvalue())
        self.assert_template_untouched()

    def test_prune_patterns_match_tracked_files_and_never_survivors(self) -> None:
        tracked = [p for p in git_in(ROOT, "ls-files", "-z").stdout.split("\0") if p]
        for pattern in prune_patterns(ROOT):
            self.assertTrue(any(path_matches(p, pattern) for p in tracked),
                            f"[template].prune pattern {pattern!r} matches no tracked file")
        for relative in SETUP_MODULES + SETUP_TESTS:
            self.assertIn(relative, tracked)
        for relative in SURVIVORS:
            self.assertNotIn(relative, matched_in(ROOT, tracked), relative)

    def test_dry_run_lists_exactly_the_prune_set(self) -> None:
        root = self.flipped_copy()
        expected = self.expected_set(root)
        result = run_prune_setup(root, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(listed_paths(result.stdout, "would remove"), expected)
        self.assertIn("dry-run: nothing removed", result.stdout)
        self.assertNotIn("tools/kit/scaffold.py", expected)
        for relative in expected:  # a dry-run deletes nothing, not even in the copy
            self.assertTrue((root / relative).is_file(), relative)
        self.assert_template_untouched()

    def test_prune_removes_set_help_survives_and_rerun_is_idempotent(self) -> None:
        root = self.flipped_copy()
        expected = self.expected_set(root)
        result = run_prune_setup(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(listed_paths(result.stdout, "removed"), expected)
        for relative in expected:
            self.assertFalse((root / relative).exists(), relative)
        for relative in SURVIVORS:
            self.assertTrue((root / relative).is_file(), relative)
        help_result = subprocess.run(
            [sys.executable, str(root / "tools" / "repoctl.py"), "--root", str(root), "help"],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("prune-setup", help_result.stdout)
        # A pruned dispatch answers in words, never with an ImportError traceback.
        eval_result = subprocess.run(
            [sys.executable, str(root / "tools" / "repoctl.py"), "--root", str(root), "eval"],
            capture_output=True, text=True, timeout=120)
        self.assertNotEqual(eval_result.returncode, 0)
        self.assertIn("was pruned after setup completed", eval_result.stderr)
        again = run_prune_setup(root)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("already pruned", again.stdout)
        self.assert_template_untouched()

    def test_refuses_when_vision_unaccepted(self) -> None:
        root = self.flipped_copy()
        manifest = (root / "project.toml").read_text(encoding="utf-8")
        pending, count = re.subn(r"(?ms)(\[vision\]\s*\n\s*status\s*=\s*)\"accepted\"", r'\1"pending"', manifest, count=1)
        self.assertEqual(count, 1)
        (root / "project.toml").write_text(pending, encoding="utf-8")
        result = run_prune_setup(root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("vision/stack not accepted", result.stderr)
        for relative in SETUP_MODULES:  # a refusal removes nothing
            self.assertTrue((root / relative).is_file(), relative)

    def test_refuses_in_the_template_itself(self) -> None:
        result = run_prune_setup(ROOT, "--dry-run")  # dry-run only: the real tree is never pruned
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("this checkout is the template itself", result.stdout)
        self.assert_template_untouched()


if __name__ == "__main__":
    unittest.main()
