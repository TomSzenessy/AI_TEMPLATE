"""Tests for multi-language dependency graph and architectural boundary rules."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from kit import depgraph  # noqa: E402


class DepgraphTests(unittest.TestCase):
    def _write(self, root: Path, rel: str, content: str) -> None:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def test_python_and_js_layer_boundary_enforced_with_allow_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"

[[architecture.rules]]
from = "src/ui/**"
forbid = "src/server/**"
allow = ["src/ui/bridge/**"]
reason = "UI must not import server internals; call src/shared/api instead."
""")
            self._write(root, "src/server/db.ts", "export const db = 1;\n")
            self._write(root, "src/ui/page.tsx", "import { db } from '../server/db';\n")
            self._write(root, "src/ui/bridge/rpc.ts", "import { db } from '../../server/db';\n")
            self._write(root, "src/ui/commented.ts", "// import { db } from '../server/db';\n")
            files = ["project.toml", "src/server/db.ts", "src/ui/page.tsx", "src/ui/bridge/rpc.ts", "src/ui/commented.ts"]
            findings = depgraph.boundary_findings(root, files=files)
            self.assertEqual(len(findings), 1, findings)
            self.assertIn("src/ui/page.tsx:1 imports src/server/db.ts", findings[0])
            self.assertIn("src/shared/api", findings[0])

    def test_python_cycle_and_lazy_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"

[architecture]
acyclic = ["pkg"]
acyclic_exempt_lazy = ["pkg/dispatch.py"]
""")
            self._write(root, "pkg/__init__.py", "")
            self._write(root, "pkg/a.py", "from . import b\n")
            self._write(root, "pkg/b.py", "from . import a\n")
            self._write(root, "pkg/dispatch.py", "def run():\n    from . import leaf\n")
            self._write(root, "pkg/leaf.py", "from . import dispatch\n")
            files = ["project.toml", "pkg/__init__.py", "pkg/a.py", "pkg/b.py", "pkg/dispatch.py", "pkg/leaf.py"]
            findings = depgraph.boundary_findings(root, files=files)
            self.assertEqual(len(findings), 1, findings)
            self.assertIn("import cycle in pkg:", findings[0])
            self.assertIn("a.py -> b.py -> a.py", findings[0])

    def test_go_and_rust_imports_and_blast_radius_and_mermaid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", 'schema = 1\nname = "demo"\nkind = "app"\n')
            self._write(root, "internal/core/core.go", "package core\n")
            self._write(root, "cmd/app/main.go", 'package main\nimport (\n  "example.com/demo/internal/core"\n)\n')
            self._write(root, "src/lib.rs", "mod auth;\n")
            self._write(root, "src/auth.rs", "use crate::store::Db;\n")
            self._write(root, "src/store.rs", "pub struct Db;\n")
            files = ["project.toml", "internal/core/core.go", "cmd/app/main.go", "src/lib.rs", "src/auth.rs", "src/store.rs"]
            graph = depgraph.build_graph(root, files=files)
            self.assertEqual(graph["cmd/app/main.go"], [(3, "internal/core/core.go")])
            self.assertEqual(graph["src/lib.rs"], [(1, "src/auth.rs")])
            self.assertEqual(graph["src/auth.rs"], [(1, "src/store.rs")])

            blast = depgraph.render_graph(root, target="src/store.rs")
            self.assertIn("imported by (1): src/auth.rs:1", blast)
            mermaid = depgraph.render_graph(root, fmt="mermaid")
            self.assertIn("flowchart LR", mermaid)
            self.assertIn("src/auth.rs", mermaid)

    def test_malformed_architecture_reports_named_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "project.toml", """
schema = 1
name = "demo"
kind = "app"

[[architecture.rules]]
from = "src/a/**"
""")
            findings = depgraph.boundary_findings(root, files=["project.toml"])
            self.assertEqual(len(findings), 1)
            self.assertIn("requires 'from', 'forbid', and a non-empty 'reason'", findings[0])


if __name__ == "__main__":
    unittest.main()
