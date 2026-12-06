"""Multi-language dependency graph and architectural boundary enforcement.

Reads `project.toml [architecture]` to enforce two deterministic invariants in
`make check` with zero third-party dependencies:

1. `[[architecture.rules]]`: forbid imports from one layer/directory glob into
   another, with optional `allow` bridge paths and a `reason` message that tells
   the author or agent how to fix the root cause instead of patching around it.
2. `acyclic`: forbid circular imports inside declared source trees (with optional
   `acyclic_exempt_lazy` files whose function-local lazy dispatch imports are
   excluded from cycle checks).

Also powers `make graph` for fast blast-radius lookups (`TARGET=path`) and
Mermaid dependency diagrams (`FORMAT=mermaid`).
"""

from __future__ import annotations

import ast
import os
import posixpath
import re
from pathlib import Path

from .core import load_project, read_text_file, repository_files
from .gitinfo import path_matches

PY_EXT = (".py",)
JS_EXT = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts")
GO_EXT = (".go",)
RS_EXT = (".rs",)
SOURCE_EXT = PY_EXT + JS_EXT + GO_EXT + RS_EXT

JS_IMPORT = re.compile(
    r"""(?m)(?:^|(?<=;))[ \t]*(?:import|export)(?:(?:\s+(?:type\s+)?|\s*(?=[{*'"]))(?:(?:(?!\b(?:import|export)\b)[\w*{}\s,$])+?\s*from\s*)?)['"]([^'"]+)['"]"""
    r"""|\b(?:require|import)\s*\(\s*['"]([^'"]+)['"]\s*\)""",
    re.DOTALL,
)
GO_IMPORT_SINGLE = re.compile(r'^\s*import\s+(?:[A-Za-z_.]+\s+)?"([^"]+)"')
GO_IMPORT_ITEM = re.compile(r'^\s*(?:[A-Za-z_.]+\s+)?"([^"]+)"')
RS_USE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+(crate|super)::([A-Za-z0-9_:]+)")
RS_MOD = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z0-9_]+)\s*;")


def _strip_js_comments_file(text: str) -> str:
    """Remove // and /* */ comments across a JS/TS file while preserving line numbers."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_block = False
    quote = ""
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_block:
            if ch == "*" and nxt == "/":
                in_block = False
                i += 2
            else:
                if ch == "\n":
                    out.append("\n")
                i += 1
            continue
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
        elif ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            in_block = True
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _resolve_python_target(rel_path: str, module: str | None, level: int, names: list[str], file_set: set[str]) -> list[str]:
    """Resolve a Python import statement to matching repository file(s).

    When `from pkg import sub` imports a child submodule of a package that also
    has `pkg/__init__.py`, resolve `pkg/sub.py` first so boundary and cycle
    rules see the actual target module rather than stopping at `__init__.py`.
    """
    hits: list[str] = []
    parts = rel_path.split("/")
    pkg_dir = parts[:-1]

    def lookup(mod_parts: list[str]) -> str | None:
        if not mod_parts:
            return None
        base = "/".join(mod_parts)
        for candidate in (f"{base}.py", f"{base}/__init__.py"):
            if candidate in file_set and candidate != rel_path:
                return candidate
        return None

    def resolve_from(mod_parts: list[str]) -> list[str]:
        found_children: list[str] = []
        unresolved_name = False
        for name in names:
            if name == "*":
                unresolved_name = True
                continue
            child = lookup(mod_parts + [name])
            if child:
                found_children.append(child)
            else:
                unresolved_name = True
        parent = lookup(mod_parts)
        if found_children:
            if unresolved_name and parent and parent not in found_children:
                found_children.append(parent)
            return found_children
        return [parent] if parent else []

    if level > 0:
        up = level - 1
        if up > len(pkg_dir):
            return []
        anchor = pkg_dir[: len(pkg_dir) - up] if up else list(pkg_dir)
        if module:
            return resolve_from(anchor + module.split("."))
        for name in names:
            if name != "*":
                found = lookup(anchor + [name])
                if found:
                    hits.append(found)
        return hits

    if not module:
        return []
    mod_parts = module.split(".")
    prefixes: list[list[str]] = [[]]
    if pkg_dir:
        prefixes.append([pkg_dir[0]])
        if len(pkg_dir) >= 2:
            prefixes.append(pkg_dir[:2])
    for prefix in prefixes:
        resolved = resolve_from(prefix + mod_parts) if names else (
            [p] if (p := lookup(prefix + mod_parts)) else []
        )
        if resolved:
            return resolved
    return hits


def _python_imports(root: Path, rel_path: str, file_set: set[str], top_level_only: bool = False) -> list[tuple[int, str]]:
    text = read_text_file(root, rel_path)
    if not text:
        return []
    try:
        tree = ast.parse(text, filename=rel_path)
    except SyntaxError:
        return []
    nodes = tree.body if top_level_only else list(ast.walk(tree))
    edges: list[tuple[int, str]] = []
    for node in nodes:
        if isinstance(node, ast.ImportFrom):
            names = [alias.name for alias in node.names]
            for target in _resolve_python_target(rel_path, node.module, node.level, names, file_set):
                edges.append((getattr(node, "lineno", 1), target))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                for target in _resolve_python_target(rel_path, alias.name, 0, [], file_set):
                    edges.append((getattr(node, "lineno", 1), target))
    return edges


def _resolve_js_spec(rel_path: str, spec: str, file_set: set[str]) -> str | None:
    spec = spec.split("?", 1)[0].split("#", 1)[0].strip()
    if not spec:
        return None
    candidates: list[str] = []
    if spec.startswith("."):
        base_dir = posixpath.dirname(rel_path)
        joined = posixpath.normpath(posixpath.join(base_dir, spec))
        candidates.append(joined)
    elif spec.startswith("@/"):
        stripped = spec[2:]
        candidates.extend([f"src/{stripped}", stripped])
    elif spec.startswith("~/"):
        stripped = spec[2:]
        candidates.extend([f"src/{stripped}", stripped])
    else:
        candidates.append(spec)

    for base in candidates:
        if base in file_set and base != rel_path:
            return base
        # TypeScript ESM often imports `./foo.js` for `./foo.ts`
        stem = re.sub(r"\.(?:[cm]?js|jsx)$", "", base)
        for prefix in (base, stem):
            for ext in JS_EXT:
                candidate = f"{prefix}{ext}"
                if candidate in file_set and candidate != rel_path:
                    return candidate
            for ext in (".ts", ".tsx", ".js", ".jsx", ".mts", ".mjs"):
                candidate = f"{prefix}/index{ext}"
                if candidate in file_set and candidate != rel_path:
                    return candidate
    return None


def _js_imports(root: Path, rel_path: str, file_set: set[str]) -> list[tuple[int, str]]:
    text = read_text_file(root, rel_path)
    if not text:
        return []
    cleaned = _strip_js_comments_file(text)
    edges: list[tuple[int, str]] = []
    for match in JS_IMPORT.finditer(cleaned):
        spec = match.group(1) or match.group(2) or ""
        target = _resolve_js_spec(rel_path, spec, file_set)
        if target:
            lineno = cleaned.count("\n", 0, match.start()) + 1
            edges.append((lineno, target))
    return edges


def _go_imports(root: Path, rel_path: str, dir_index: dict[str, str]) -> list[tuple[int, str]]:
    text = read_text_file(root, rel_path)
    if not text:
        return []
    edges: list[tuple[int, str]] = []
    in_block = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.split("//", 1)[0].strip()
        if re.match(r"^import\s*\(", stripped):
            in_block = True
            continue
        if in_block:
            if stripped.startswith(")"):
                in_block = False
                continue
            match = GO_IMPORT_ITEM.match(stripped)
        else:
            match = GO_IMPORT_SINGLE.match(stripped)
        if not match:
            continue
        pkg = match.group(1)
        parts = pkg.split("/")
        for start in range(len(parts)):
            suffix = "/".join(parts[start:])
            target = dir_index.get(suffix)
            if target and posixpath.dirname(target) != posixpath.dirname(rel_path):
                edges.append((lineno, target))
                break
    return edges


def _rust_imports(root: Path, rel_path: str, file_set: set[str]) -> list[tuple[int, str]]:
    text = read_text_file(root, rel_path)
    if not text:
        return []
    edges: list[tuple[int, str]] = []
    base_dir = posixpath.dirname(rel_path)
    crate_root = "src" if any(f.startswith("src/") for f in file_set) else (rel_path.split("/")[0] if "/" in rel_path else "")

    def lookup(dir_path: str, segments: list[str]) -> str | None:
        for length in range(len(segments), 0, -1):
            sub = "/".join(segments[:length])
            prefix = f"{dir_path}/{sub}" if dir_path else sub
            for candidate in (f"{prefix}.rs", f"{prefix}/mod.rs"):
                norm = posixpath.normpath(candidate)
                if norm in file_set and norm != rel_path:
                    return norm
        return None

    for lineno, line in enumerate(text.splitlines(), start=1):
        code = line.split("//", 1)[0]
        m_use = RS_USE.match(code)
        if m_use:
            anchor = crate_root if m_use.group(1) == "crate" else posixpath.dirname(base_dir)
            segs = [s for s in m_use.group(2).split("::") if s and s != "*"]
            target = lookup(anchor, segs)
            if target:
                edges.append((lineno, target))
            continue
        m_mod = RS_MOD.match(code)
        if m_mod:
            target = lookup(base_dir, [m_mod.group(1)])
            if target:
                edges.append((lineno, target))
    return edges


def build_graph(
    root: Path,
    files: list[str] | None = None,
    lazy_exempt: set[str] | tuple[str, ...] = (),
) -> dict[str, list[tuple[int, str]]]:
    """Return {source_file: [(line_no, target_file), ...]} for every supported source file."""
    all_files = files if files is not None else repository_files(root)
    file_set = set(all_files)
    exempt = set(lazy_exempt)
    go_dirs: dict[str, str] = {}
    for path in sorted(all_files):
        if path.endswith(".go") and not path.endswith("_test.go"):
            go_dirs.setdefault(posixpath.dirname(path), path)

    graph: dict[str, list[tuple[int, str]]] = {}
    for path in sorted(all_files):
        if not path.endswith(SOURCE_EXT):
            continue
        if path.endswith(PY_EXT):
            edges = _python_imports(root, path, file_set, top_level_only=path in exempt)
        elif path.endswith(JS_EXT):
            edges = _js_imports(root, path, file_set)
        elif path.endswith(GO_EXT):
            edges = _go_imports(root, path, go_dirs)
        elif path.endswith(RS_EXT):
            edges = _rust_imports(root, path, file_set)
        else:
            edges = []
        # Deduplicate while preserving first-seen line order
        seen: set[str] = set()
        unique: list[tuple[int, str]] = []
        for lineno, target in edges:
            if target not in seen:
                seen.add(target)
                unique.append((lineno, target))
        graph[path] = unique
    return graph


def find_cycles(graph: dict[str, list[tuple[int, str]]], scope: set[str]) -> list[list[str]]:
    """Find deterministic directed cycles restricted to files inside `scope`."""
    state: dict[str, int] = {}  # 1 = visiting, 2 = done
    stack: list[str] = []
    cycles: list[list[str]] = []
    seen_canonical: set[tuple[str, ...]] = set()

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for _, target in graph.get(node, ()):
            if target not in scope:
                continue
            if state.get(target) == 1:
                cycle = stack[stack.index(target):] + [target]
                ring = cycle[:-1]
                low = ring.index(min(ring))
                canonical = tuple(ring[low:] + ring[:low])
                if canonical not in seen_canonical:
                    seen_canonical.add(canonical)
                    cycles.append(cycle)
            elif target not in state:
                visit(target)
        stack.pop()
        state[node] = 2

    for node in sorted(scope):
        if node not in state:
            visit(node)
    return cycles


def _as_str_list(value: object) -> list[str] | None:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return list(value)
    return None


def boundary_findings(root: Path, project: dict[str, object] | None = None, files: list[str] | None = None) -> list[str]:
    """Validate `[architecture]` and enforce layer rules and acyclicity."""
    manifest = project if project is not None else load_project(root)
    arch = manifest.get("architecture")
    if arch is None or arch == {}:
        return []
    if not isinstance(arch, dict):
        return ["project.toml [architecture] must be a table (acyclic, rules)"]

    errors: list[str] = []
    acyclic = arch.get("acyclic", [])
    if not isinstance(acyclic, list) or not all(isinstance(item, str) and item.strip() for item in acyclic):
        errors.append("project.toml [architecture].acyclic must be an array of directory paths")
        acyclic = []
    lazy_raw = arch.get("acyclic_exempt_lazy", [])
    if not isinstance(lazy_raw, list) or not all(isinstance(item, str) for item in lazy_raw):
        errors.append("project.toml [architecture].acyclic_exempt_lazy must be an array of file paths")
        lazy_raw = []
    rules_raw = arch.get("rules", [])
    if not isinstance(rules_raw, list):
        errors.append("project.toml [[architecture.rules]] must be an array of tables")
        rules_raw = []

    parsed_rules: list[tuple[list[str], list[str], list[str], str]] = []
    for index, entry in enumerate(rules_raw, start=1):
        if not isinstance(entry, dict):
            errors.append(f"project.toml [[architecture.rules]] entry {index} must be a table")
            continue
        src = _as_str_list(entry.get("from"))
        forbid = _as_str_list(entry.get("forbid"))
        allow = _as_str_list(entry.get("allow", []))
        reason = entry.get("reason")
        if not src or not forbid or not isinstance(reason, str) or not reason.strip():
            errors.append(
                f"project.toml [[architecture.rules]] entry {index} requires 'from', 'forbid', and a non-empty 'reason'"
            )
            continue
        if allow is None:
            errors.append(f"project.toml [[architecture.rules]] entry {index} 'allow' must be a string or array of globs")
            continue
        parsed_rules.append((src, forbid, allow, reason.strip()))

    if not acyclic and not parsed_rules:
        return errors

    all_files = files if files is not None else repository_files(root)
    # Full graph for boundary rules (including function-local imports so nothing hides behind lazy import)
    full_graph = build_graph(root, all_files) if parsed_rules else {}
    for source, edges in sorted(full_graph.items()):
        for src_globs, forbid_globs, allow_globs, reason in parsed_rules:
            if not any(path_matches(source, pat) for pat in src_globs):
                continue
            if any(path_matches(source, pat) for pat in allow_globs):
                continue
            for lineno, target in edges:
                if any(path_matches(target, pat) for pat in forbid_globs):
                    errors.append(f"{source}:{lineno} imports {target} (forbidden boundary): {reason}")

    if acyclic:
        cycle_graph = build_graph(root, all_files, lazy_exempt=set(lazy_raw)) if lazy_raw else (
            full_graph or build_graph(root, all_files)
        )
        for prefix in acyclic:
            norm = prefix.strip().rstrip("/")
            scope = {
                path for path in cycle_graph
                if path == norm or path.startswith(norm + "/")
            }
            for cycle in find_cycles(cycle_graph, scope):
                short = [os.path.relpath(item, norm) if item.startswith(norm + "/") else item for item in cycle]
                errors.append(
                    f"import cycle in {norm}: {' -> '.join(short)} "
                    "(break the cycle by moving shared primitives to a leaf module)"
                )
    return errors


def _group_area(path: str) -> str:
    parts = path.split("/")
    return "/".join(parts[:2]) if len(parts) > 2 else (parts[0] if len(parts) > 1 else path)


def render_graph(root: Path, target: str = "", fmt: str = "text") -> str:
    """Render the dependency graph, a blast-radius view for `target`, or a Mermaid diagram."""
    manifest = load_project(root)
    arch = manifest.get("architecture") if isinstance(manifest.get("architecture"), dict) else {}
    lazy = arch.get("acyclic_exempt_lazy", []) if isinstance(arch, dict) else []
    lazy_set = {item for item in lazy if isinstance(item, str)} if isinstance(lazy, list) else set()
    files = repository_files(root)
    graph = build_graph(root, files, lazy_exempt=lazy_set)
    issues = boundary_findings(root, manifest, files)

    if target:
        norm = target.strip().rstrip("/")
        matched = sorted(path for path in graph if path == norm or path.startswith(norm + "/"))
        if not matched:
            return f"No source files matched {target!r} (supported: {', '.join(SOURCE_EXT)})."
        incoming: dict[str, list[tuple[str, int]]] = {}
        for src, edges in graph.items():
            for lineno, dst in edges:
                incoming.setdefault(dst, []).append((src, lineno))
        lines = [f"Dependency view for {norm} ({len(matched)} file(s))"]
        for path in matched:
            out = [f"{dst} (L{ln})" for ln, dst in graph.get(path, ())]
            inc = [f"{src}:{ln}" for src, ln in sorted(incoming.get(path, ()))]
            lines.append(f"\n{path}")
            lines.append(f"  imports ({len(out)}): {', '.join(out) if out else 'none'}")
            lines.append(f"  imported by ({len(inc)}): {', '.join(inc) if inc else 'none'}")
        return "\n".join(lines)

    if fmt == "mermaid":
        collapse = len(graph) > 35
        edges_set: set[tuple[str, str]] = set()
        for src, targets in graph.items():
            left = _group_area(src) if collapse else src
            for _, dst in targets:
                right = _group_area(dst) if collapse else dst
                if left != right:
                    edges_set.add((left, right))
        lines = ["flowchart LR"]
        ids: dict[str, str] = {}
        for idx, node in enumerate(sorted({n for pair in edges_set for n in pair}), start=1):
            ids[node] = f"n{idx}"
            lines.append(f'  n{idx}["{node}"]')
        for left, right in sorted(edges_set):
            lines.append(f"  {ids[left]} --> {ids[right]}")
        return "\n".join(lines)

    non_empty = [(src, edges) for src, edges in sorted(graph.items()) if edges]
    lines = [
        f"Dependency graph: {len(graph)} source file(s), {sum(len(e) for _, e in non_empty)} internal edge(s), "
        f"{len(issues)} boundary/cycle finding(s)"
    ]
    for src, edges in non_empty[:80]:
        targets = ", ".join(dst for _, dst in edges)
        lines.append(f"  {src} -> {targets}")
    if len(non_empty) > 80:
        lines.append(f"  ... (+{len(non_empty) - 80} more files; pass TARGET=<dir> or FORMAT=mermaid)")
    if issues:
        lines.append("\nViolations:")
        lines.extend(f"- {item}" for item in issues)
    return "\n".join(lines)
