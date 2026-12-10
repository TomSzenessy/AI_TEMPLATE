"""Repository kit behind tools/repoctl.py. Standard library only.

Module map. The import graph is acyclic and tools/tests/test_import_graph.py
fails on any cycle, function-local imports included; only the lazy dispatch
imports inside commands.py (kept so `repoctl help` starts fast) are exempt.
Dependencies point toward the leaves (gitinfo, names, helptext import nothing
local):

- leaves and primitives: gitinfo, names, helptext, core, config, surfaces
- capability model: registry (the one loader), checkrun (the check context and
  the one blocking rule), commands and checks (the kit's declarations, gatechecks the gates' rules;
  docs/adr/0002-one-capability-model.md)
- governance: github, docs, skills, structure, issues, ci, cistatus, localci, wfmap, gitsync, kitreport, launch
- project setup: kitlock (what the kit ships and the lock that records it),
  bootstrap, adopt, kitupdate; `make prune-setup` (#169) is the audited final
  removal of setup-only modules once setup verifies complete, and each completed
  concern (guided, bootstrap, adopt, first semantic index) self-prunes its own
  module at the end of its successful run via `core.self_prune`, which never
  fires in the template itself (`is_template` guard: the template never prunes)
- guided intake: guided (shared questions, pure plan, consent-gated apply;
  docs/ADAPTATION.md)
- self-healing: docmeta, docsync, hygiene, reachability, coupling, depgraph, guardrails, signatures,
  adapters, derive, scaffold, navigate, risk, session, garden, capabilities,
  evals, trial, semantic, semantic_inventory, semantic_transport, upstream
- product driver: product, uireview (docs/building.md)
- change sets: prflow (docs/collaboration.md)

Each module owns one concern; tools/repoctl.py only builds its parser from the
@command declarations and dispatches.
"""
