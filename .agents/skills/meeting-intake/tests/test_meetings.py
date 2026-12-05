import importlib.util
import tempfile
import unittest
from pathlib import Path

MOD_PATH = Path(__file__).resolve().parents[1] / "meetings.py"
SPEC = importlib.util.spec_from_file_location("meeting_intake_meetings", MOD_PATH)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MOD)

VALID_NOTE = """---
title: Kickoff sync
date: 2026-11-30
start: "14:00"
end: "14:20"
timezone: Europe/Berlin
attendees: [Alex, Sam]
tags: [planning, scope]
summary: >
  Locked the Golden Demo Path and split backend and UI tracks.
decisions:
  - Build API contract first
action_items:
  - "Alex: file initial issues"
---

Raw notes here.
"""


class MeetingsTests(unittest.TestCase):
    def test_valid_meeting_checks_and_indexes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "Meetings"
            d.mkdir()
            (d / "2026-11-30-1400-kickoff-sync.md").write_text(VALID_NOTE, encoding="utf-8")
            self.assertEqual(MOD.main(["check", str(d)]), 0)
            self.assertEqual(MOD.main(["index", str(d)]), 0)
            readme = (d / "README.md").read_text(encoding="utf-8")
            self.assertIn("[Kickoff sync](2026-11-30-1400-kickoff-sync.md)", readme)
            self.assertIn("planning, scope", readme)

    def test_rejects_mismatched_filename_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "Meetings"
            d.mkdir()
            (d / "2026-11-29-1400-kickoff-sync.md").write_text(VALID_NOTE, encoding="utf-8")
            self.assertEqual(MOD.main(["check", str(d)]), 1)

    def _folder(self, tmp: str, note: str = VALID_NOTE) -> Path:
        d = Path(tmp) / "Meetings"
        d.mkdir()
        (d / "2026-11-30-1400-kickoff-sync.md").write_text(note, encoding="utf-8")
        return d

    def test_index_keeps_a_hand_written_readme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = self._folder(tmp)
            (d / "README.md").write_text("# Our meetings\n\nRead this first.\n", encoding="utf-8")
            self.assertEqual(MOD.main(["index", str(d)]), 0)
            self.assertEqual(MOD.main(["index", str(d)]), 0)
            readme = (d / "README.md").read_text(encoding="utf-8")
            self.assertTrue(readme.startswith("# Our meetings\n\nRead this first.\n"))
            self.assertEqual(readme.count(MOD.INDEX_START), 1)
            self.assertIn("[Kickoff sync]", readme)

    def test_broken_markers_leave_the_readme_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = self._folder(tmp)
            for broken in (MOD.INDEX_START, f"{MOD.INDEX_END}\n{MOD.INDEX_START}"):
                text = f"# Meetings\n\n{broken}\nkept\n"
                (d / "README.md").write_text(text, encoding="utf-8")
                self.assertEqual(MOD.main(["index", str(d)]), 1)
                self.assertEqual((d / "README.md").read_text(encoding="utf-8"), text)

    def test_a_missing_folder_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for command in ("check", "index"):
                self.assertEqual(MOD.main([command, str(Path(tmp) / "Meetngs")]), 1)
            self.assertFalse((Path(tmp) / "Meetngs").exists())

    def test_accepts_every_block_summary_style(self) -> None:
        for marker in MOD.BLOCK_MARKERS:
            with self.subTest(marker=marker), tempfile.TemporaryDirectory() as tmp:
                d = self._folder(tmp, VALID_NOTE.replace("summary: >", f"summary: {marker}"))
                self.assertEqual(MOD.main(["check", str(d)]), 0)


if __name__ == "__main__":
    unittest.main()
