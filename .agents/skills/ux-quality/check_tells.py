#!/usr/bin/env python3
"""Check a design tokens JSON file for documented AI-default fonts and colours.

Standard library only. Warns (exit 0) by default; pass --strict to fail (exit 1)
unless each flagged value is explicitly listed in the token file's `allow_tells`.

Usage:
    python3 .agents/skills/ux-quality/check_tells.py docs/design/tokens.json [--strict] [--json]
"""

import argparse
import json
import re
import sys
from pathlib import Path

TELLS_PATH = Path(__file__).with_name("known-tells.json")
HEX_RE = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
FONT_SEGMENTS = ("font", "type", "family")


def norm_hex(value: str) -> str:
    h = value.strip().lower().lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    return "#" + h[:6]


def is_font(path: str) -> bool:
    return any(seg in path.lower() for seg in FONT_SEGMENTS)


def flatten_strings(obj, prefix: str = "") -> dict[str, str]:
    """Every string by its dotted path. A font written as a list is one stack."""
    out: dict[str, str] = {}
    if isinstance(obj, dict):
        # A token object ({"value": ...} or {"$value": ...}) is named after itself.
        for wrapper in ("value", "$value"):
            if wrapper in obj:
                return flatten_strings(obj[wrapper], prefix)
        for k, v in obj.items():
            if k.startswith("$") or k.startswith("_") or k in ("pairs", "allow_tells"):
                continue
            out.update(flatten_strings(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        if obj and is_font(prefix) and all(isinstance(item, str) for item in obj):
            out[prefix] = ", ".join(obj)
        else:
            for index, item in enumerate(obj):
                out.update(flatten_strings(item, f"{prefix}.{index}"))
    elif isinstance(obj, str):
        out[prefix] = obj
    return out


def scan_tokens(tokens: dict, tells: dict) -> list[dict]:
    allowed = {str(x).strip().lower() for x in tokens.get("allow_tells", []) if isinstance(x, str)}
    tell_fonts = {k.lower(): (k, v) for k, v in tells.get("fonts", {}).items()}
    tell_colors = {norm_hex(k): (k, v) for k, v in tells.get("colors", {}).items()}
    findings: list[dict] = []

    for path, raw in flatten_strings(tokens).items():
        val = raw.strip()
        if HEX_RE.fullmatch(val):
            h = norm_hex(val)
            if h in tell_colors and h not in allowed:
                name, reason = tell_colors[h]
                findings.append({"kind": "color", "token": path, "value": name, "reason": reason})
            continue
        if is_font(path):
            # Only the first family is the choice; the rest are fallbacks.
            key = val.split(",")[0].strip().strip("\"'").lower()
            if key in tell_fonts and key not in allowed:
                name, reason = tell_fonts[key]
                findings.append({"kind": "font", "token": path, "value": name, "reason": reason})
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check design tokens for AI-default font/color tells.")
    parser.add_argument("tokens", help="Path to tokens.json")
    parser.add_argument("--tells", default=str(TELLS_PATH), help="Path to known-tells.json")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when unallowed tells are found")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    tokens = json.loads(Path(args.tokens).read_text(encoding="utf-8"))
    tells = json.loads(Path(args.tells).read_text(encoding="utf-8"))
    findings = scan_tokens(tokens, tells)

    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings)}, indent=2))
    elif findings:
        for f in findings:
            print(f"WARN [{f['kind']}] {f['token']} = {f['value']}: {f['reason']}")
    else:
        print("OK: no unallowed AI-default tells found.")

    return 1 if (args.strict and findings) else 0


if __name__ == "__main__":
    sys.exit(main())
