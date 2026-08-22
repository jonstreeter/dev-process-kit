# dev-process-kit

Portable spec-driven development (SDD) process for any new or existing repo: docs workflow, adversarial review lenses, contract registry, enforcement hooks, and CI gates — harness-agnostic (Claude Code, Codex, Kilo, Roo, Cursor, Aider, …).

Extracted from the MagicMirror project's `docs/dev` process.

## Quick start — new repo

```powershell
mkdir my-app && cd my-app && git init
git clone --depth 1 https://github.com/jonstreeter/dev-process-kit $env:TEMP\dpk
pwsh $env:TEMP\dpk\bootstrap.ps1 .
Remove-Item -Recurse -Force $env:TEMP\dpk
```

Or with one prompt to any coding agent:

> Clone https://github.com/jonstreeter/dev-process-kit into a temp dir, run its bootstrap.ps1 against this repo, fill in the AGENTS.md placeholders for this project, then read AGENTS.md and docs/dev/README.md and follow them from now on.

## What gets installed

| Path | Purpose |
| --- | --- |
| `docs/dev/README.md` | The SDD flow: spec → plan → build → verify → handoff |
| `docs/dev/{specs,plans}/_TEMPLATE.md` | Spec and plan templates (+ empty `archive/`) |
| `docs/dev/workflows/` | plan-feature, review-prd, verify workflows |
| `docs/dev/reviewers/` | architect, planner, simplification-expert, code-reviewer lenses |
| `docs/dev/contracts.example.json` | Shape of the path→authority contract registry |
| `scripts/check_sdd_docs.py` | Validates SDD artifacts + contract registry (`validate`, `preflight`, `impact`) |
| `scripts/sdd_contract_hook.py` | Claude Code PreToolUse hook: blocks mapped edits until authorities are read |
| `scripts/sdd_tripwire.py` | Claude Code PostToolUse hook: escalation reminder on irreversible surfaces |
| `tests/test_*.py` | Tests for the above |
| `AGENTS.md` | Agent instruction layer pointing at `docs/dev/` (fill placeholders) |
| `CLAUDE.md` | Defers to AGENTS.md |
| `.claude/settings.json` | Hook wiring (also blocks `git --no-verify`) |
| `.pre-commit-config.yaml` | SDD validation gate on commit |
| `.github/workflows/sdd.yml` | CI gate: validate + tests + PR contract-impact check |

## After bootstrap (required)

1. Fill the `{{PLACEHOLDER}}` sections in `AGENTS.md`; adapt `docs/dev/workflows/verify.md` commands to your stack.
2. Populate `GUARDED` in `scripts/sdd_tripwire.py` with this project's irreversible surfaces.
3. Register your first real contract: copy `contracts.example.json` → `contracts.json` (the registry is optional until you have durable specs).
4. `pip install pytest` then verify: `python scripts/check_sdd_docs.py validate && python -m pytest tests -q`.
5. If using pre-commit: `pre-commit install`.

## Updating an existing bootstrapped repo

Pull improvements by re-running bootstrap from a fresh clone with `-Force` (overwrites kit files only; never touches your specs/plans/code):

```powershell
pwsh $env:TEMP\dpk\bootstrap.ps1 <repo-path> -Force
```

## Maintenance model

Evolve the process here. MagicMirror holds its own copy; sync improvements between the two as needed. New projects always pull latest at bootstrap time.
