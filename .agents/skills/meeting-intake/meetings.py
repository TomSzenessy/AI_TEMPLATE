#!/usr/bin/env python3
"""Validate `Meetings/` frontmatter and regenerate `Meetings/README.md` index.

Standard library only.

Usage:
    python3 .agents/skills/meeting-intake/meetings.py check [Meetings]
    python3 .agents/skills/meeting-intake/meetings.py index [Meetings]
"""

import argparse
import re
import sys
from pathlib import Path

FILENAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(\d{2})(\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
INDEX_START = "<!-- meetings:index:start -->"
INDEX_END = "<!-- meetings:index:end -->"
REQUIRED_SCALARS = ("title", "date", "start", "end", "timezone", "summary")
REQUIRED_LISTS = ("attendees", "tags", "decisions", "action_items")
NONEMPTY_LISTS = ("attendees", "tags")
MAX_SUMMARY_CHARS = 400
BLOCK_MARKERS = (">", ">-", ">+", "|", "|-", "|+")


def parse_frontmatter(text: str) -> tuple[dict, list[str]]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ["missing opening --- frontmatter fence"]
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, ["missing closing --- frontmatter fence"]

    data: dict[str, object] = {}
    errors: list[str] = []
    i = 1
    while i < end_idx:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if ":" not in line:
            errors.append(f"line {i + 1}: expected key: value")
            i += 1
            continue
        key, raw = line.split(":", 1)
        key, raw = key.strip(), raw.strip()
        if raw in BLOCK_MARKERS:
            block: list[str] = []
            i += 1
            while i < end_idx and (lines[i].startswith("  ") or not lines[i].strip()):
                if lines[i].strip():
                    block.append(lines[i].strip())
                i += 1
            data[key] = " ".join(block)
            continue
        if raw.startswith("[") and raw.endswith("]"):
            inner = raw[1:-1].strip()
            items = [p.strip().strip("\"'") for p in inner.split(",") if p.strip()] if inner else []
            data[key] = items
            i += 1
            continue
        if raw == "":
            items = []
            i += 1
            while i < end_idx and lines[i].lstrip().startswith("- "):
                items.append(lines[i].lstrip()[2:].strip().strip("\"'"))
                i += 1
            data[key] = items
            continue
        data[key] = raw.strip("\"'")
        i += 1
    return data, errors


def validate_file(path: Path) -> tuple[dict | None, list[str]]:
    match = FILENAME_RE.match(path.name)
    if not match:
        return None, [f"{path.name}: filename must match YYYY-MM-DD-HHMM-short-slug.md"]
    fdate, fhh, fmm = match.groups()
    data, errors = parse_frontmatter(path.read_text(encoding="utf-8"))
    for key in REQUIRED_SCALARS:
        val = data.get(key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{path.name}: missing required scalar `{key}`")
    for key in REQUIRED_LISTS:
        val = data.get(key)
        if not isinstance(val, list):
            errors.append(f"{path.name}: missing required list `{key}`")
        elif key in NONEMPTY_LISTS and not val:
            errors.append(f"{path.name}: `{key}` must not be empty")
    if isinstance(data.get("summary"), str) and len(data["summary"]) > MAX_SUMMARY_CHARS:
        errors.append(f"{path.name}: summary exceeds {MAX_SUMMARY_CHARS} chars")
    date = data.get("date")
    if isinstance(date, str):
        if not DATE_RE.match(date):
            errors.append(f"{path.name}: date must be YYYY-MM-DD")
        elif date != fdate:
            errors.append(f"{path.name}: filename date {fdate} != frontmatter date {date}")
    start, end = data.get("start"), data.get("end")
    if isinstance(start, str) and isinstance(end, str):
        if not TIME_RE.match(start) or not TIME_RE.match(end):
            errors.append(f"{path.name}: start/end must be HH:MM")
        else:
            if start != f"{fhh}:{fmm}":
                errors.append(f"{path.name}: filename time {fhh}:{fmm} != start {start}")
            if end <= start:
                errors.append(f"{path.name}: end ({end}) must be after start ({start})")
    return (data if not errors else None), errors


def meeting_files(directory: Path) -> tuple[list[Path], list[str]]:
    if not directory.is_dir():
        return [], [f"{directory}: no such folder"]
    files: list[Path] = []
    errors: list[str] = []
    for entry in sorted(directory.iterdir()):
        if entry.is_dir() or entry.name == "README.md" or entry.name.startswith("_"):
            continue
        if entry.suffix != ".md":
            errors.append(f"{entry.name}: only .md files are allowed in {directory.name}/")
            continue
        files.append(entry)
    return files, errors


def check_dir(directory: Path) -> tuple[list[tuple[Path, dict]], list[str]]:
    files, errors = meeting_files(directory)
    valid: list[tuple[Path, dict]] = []
    for f in files:
        meta, errs = validate_file(f)
        errors.extend(errs)
        if meta is not None:
            valid.append((f, meta))
    return valid, errors


def render_index(entries: list[tuple[Path, dict]]) -> str:
    rows = [
        "| Date | Time | Meeting | Tags | Summary |",
        "|------|------|---------|------|---------|",
    ]
    ordered = sorted(entries, key=lambda pair: (str(pair[1]["date"]), str(pair[1]["start"]), pair[0].name), reverse=True)
    for path, meta in ordered:
        esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ").strip()
        time_cell = f"{esc(meta['start'])}-{esc(meta['end'])} {esc(meta['timezone'])}"
        tags = ", ".join(esc(t) for t in meta["tags"])
        rows.append(f"| {esc(meta['date'])} | {time_cell} | [{esc(meta['title'])}]({path.name}) | {tags} | {esc(meta['summary'])} |")
    return "\n".join(rows)


def update_index(directory: Path, entries: list[tuple[Path, dict]]) -> Path:
    """Replace the table between the markers, or add it at the end. Other text stays."""
    readme = directory / "README.md"
    table = f"{INDEX_START}\n{render_index(entries)}\n{INDEX_END}"
    text = readme.read_text(encoding="utf-8") if readme.exists() else "# Meetings\n"
    if INDEX_START not in text and INDEX_END not in text:
        text = f"{text.rstrip()}\n\n## Index\n\n{table}\n"
    else:
        before, start, rest = text.partition(INDEX_START)
        _, end, after = rest.partition(INDEX_END)
        if not (start and end) or text.count(INDEX_START) != 1 or text.count(INDEX_END) != 1:
            raise ValueError(f"{readme}: needs one {INDEX_START} followed by one {INDEX_END}")
        text = f"{before}{table}{after}"
    readme.write_text(text, encoding="utf-8")
    return readme


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate meeting transcripts and regenerate Meetings/README.md.")
    parser.add_argument("cmd", choices=("check", "index"))
    parser.add_argument("dir", nargs="?", default="Meetings")
    args = parser.parse_args(argv)

    directory = Path(args.dir)
    entries, errors = check_dir(directory)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    if args.cmd == "index":
        try:
            out = update_index(directory, entries)
        except ValueError as err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print(f"Updated {out} ({len(entries)} meetings).")
    else:
        print(f"OK: {len(entries)} meeting file(s) valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
