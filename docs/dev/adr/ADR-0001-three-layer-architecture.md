# ADR-0001: Three-layer harness-neutral architecture and portable CLI engine

**Date:** 2026-10-30
**Status:** Accepted
**Deciders:** Jon Streeter

> Only `Accepted` ADRs may be registered as a contract authority in
> `docs/dev/contracts.json`. The validator checks this.

---

## Context

AI coding harnesses (Claude Code, Codex, Cursor, Kilo Code, Roo Code, Aider)
each expose proprietary configuration and hook surfaces. When process rules or
validation logic are authored directly inside a single tool's directory, the
repository silently forks its development process across tools, and workstations
without external tools like `jq` or bash fail open.

## Decision

Split the kit into three strict layers:

1. **Layer 1 — Process (`docs/dev/**.md`)**: Prose workflows, review lenses, and
   escalation rules readable by any agent or human. Project-specific additions
   live in `docs/dev/project/**.md` overlays so pure kit files never drift.
2. **Layer 2 — Capability (`scripts/*.py`)**: Dependency-free Python 3.9+ CLI
   scripts (`check_sdd_docs.py`, `sdd_contract_hook.py`, `sdd_bypass_guard.py`,
   `sdd_subagent_guard.py`, `sdd_tripwire.py`) implementing validation,
   preflight receipts, status, accept-gate, and hook evaluation.
3. **Layer 3 — Adapters (`template/`, `.claude/`, `.cursor/`, `.kilocode/`,
   `.roo/`)**: Thin pointers to Layer 1 and hook shims that invoke Layer 2. An
   adapter may never contain a rule absent from Layer 1 or logic that belongs in
   Layer 2. `bootstrap.py` installs and updates downstream repositories while
   preserving user-customized files (`CUSTOMIZED`) and merging
   `.claude/settings.json`.

## Alternatives considered

1. **Per-harness native rules and shell hooks** — simpler to start for a single
   tool, but rules drift immediately across harnesses and shell/`jq` hooks fail
   open on Windows.
2. **Published Python package or remote pre-commit repo only** — avoids copying
   scripts into target repos, but prevents zero-install local CLI usage and
   harness hooks that require scripts on disk.

## Consequences

- Switching harnesses may change *when* a gate runs (pre-edit hook vs
  pre-commit vs CI), never *what* it checks.
- Pure kit files are hash-stamped in `.dev-process-kit.json` and checked for
  `kit-file-drift` by `check_sdd_docs.py validate`.
- Every shipped file must pass `end-of-file-fixer` and `trailing-whitespace`
  and run on stock Python 3.9+.

## What would change our mind

If all major coding harnesses converge on a single standardized hook and
skill-execution protocol in addition to `AGENTS.md`, Layer 3 shims can be
collapsed into that single standard.

## Rollback

Remove the Layer 3 adapter pointers or hooks; pre-commit and CI continue to run
the Layer 2 scripts directly.
