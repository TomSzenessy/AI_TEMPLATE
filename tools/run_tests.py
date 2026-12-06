#!/usr/bin/env python3
"""Parallel standard-library unittest runner for kit and skill test suites.

Shards test modules across worker subprocesses so `make test` and `make
test-future` (which passes PYTHONPATH=tools/tests/clockshift) use available CPU
cores instead of running 50+ files serially. `--fast` skips the multi-second
temp-repo integration suites for a sub-10-second inner edit loop.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = ROOT / "tools" / "tests"
SKILLS_DIR = ROOT / ".agents" / "skills"

# Heavy temp-repo / integration modules (>10s) skipped by `make test-fast`.
SLOW_MODULES = frozenset({
    "test_check_crash.py",
    "test_check_override.py",
    "test_guided_init.py",
    "test_init_identity.py",
    "test_kit.py",
    "test_kit_capabilities.py",
    "test_kit_docs.py",
    "test_kit_lessons.py",
    "test_kit_lifecycle.py",
    "test_kit_product.py",
    "test_kit_update_ref.py",
    "test_localci.py",
    "test_plugin_isolation.py",
    "test_product_drive.py",
    "test_repoctl.py",
    "test_semantic_code.py",
    "test_single_enforcement.py",
    "test_stale_docs_dependabot.py",
    "test_stop_gate_scope.py",
    "test_stop_repository_checks.py",
    "test_stop_session_commits.py",
    "test_technical_recon.py",
})

RAN_RE = re.compile(r"Ran (\d+) tests? in")


def _discover_targets(fast: bool) -> list[tuple[str, Path, str]]:
    """Return (label, directory, pattern) tuples, largest/slowest modules first for load balance."""
    targets: list[tuple[str, Path, str]] = []
    files = sorted(TESTS_DIR.glob("test_*.py"))
    # Schedule slow modules first so workers don't sit idle waiting on one tail module.
    files.sort(key=lambda p: (0 if p.name in SLOW_MODULES else 1, -p.stat().st_size, p.name))
    for path in files:
        if fast and path.name in SLOW_MODULES:
            continue
        targets.append((f"tools/tests/{path.name}", TESTS_DIR, path.name))
    if SKILLS_DIR.is_dir():
        for suite in sorted(SKILLS_DIR.glob("*/tests")):
            if suite.is_dir():
                rel = suite.relative_to(ROOT).as_posix()
                targets.append((rel, suite, "test_*.py"))
    return targets


def _run_one(label: str, directory: Path, pattern: str) -> tuple[str, int, int, float, str]:
    start = time.monotonic()
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(directory), "-p", pattern]
    done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    elapsed = time.monotonic() - start
    combined = (done.stdout + "\n" + done.stderr).strip()
    matches = RAN_RE.findall(combined)  # the last one is this run's; earlier text may be a test's own output
    count = int(matches[-1]) if matches else 0
    return label, done.returncode, count, elapsed, combined


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run kit and skill test suites in parallel.")
    parser.add_argument("--fast", action="store_true", help="skip heavy temp-repo integration suites")
    parser.add_argument("--jobs", type=int, default=min(os.cpu_count() or 4, 8), help="parallel worker count")
    parser.add_argument("--timings", action="store_true", help="print slowest modules")
    args = parser.parse_args(argv)

    jobs = max(1, args.jobs)
    targets = _discover_targets(fast=args.fast)
    wall_start = time.monotonic()
    total_tests = 0
    failures: list[tuple[str, str]] = []
    timings: list[tuple[float, int, str]] = []

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_run_one, label, directory, pattern) for label, directory, pattern in targets]
        for future in as_completed(futures):
            label, code, count, elapsed, output = future.result()
            total_tests += count
            timings.append((elapsed, count, label))
            if code != 0:
                failures.append((label, output))
                print(f"FAIL  {label} ({count} tests, {elapsed:.1f}s)", flush=True)

    wall = time.monotonic() - wall_start
    if args.timings:
        print("Slowest suites:")
        for elapsed, count, label in sorted(timings, reverse=True)[:12]:
            print(f"  {elapsed:6.1f}s  {count:3d} tests  {label}")
    if failures:
        for label, output in sorted(failures):
            print(f"\n=== {label} ===\n{output}")
        print(f"\nFAILED: {len(failures)}/{len(targets)} suite(s) failed ({total_tests} tests in {wall:.1f}s, {jobs} workers)")
        return 1
    mode = "fast" if args.fast else "full"
    print(f"OK ({mode}): {total_tests} tests across {len(targets)} suites in {wall:.1f}s ({jobs} workers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
