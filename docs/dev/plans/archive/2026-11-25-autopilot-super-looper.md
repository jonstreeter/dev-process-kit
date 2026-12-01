# Autopilot Super Looper & Decision Ratification — Implementation Plan

**Date:** 2026-11-25
**Status:** Done
<!-- Not started | In progress | Blocked | Done -->
**Spec:** `docs/dev/specs/archive/2026-11-25-autopilot-super-looper-design.md`

## Summary

Implement `autopilot` mode across Layer 1 workflow docs, Layer 2 CLI validation (`scripts/check_sdd_docs.py`), and Layer 3 `AGENTS.md` shortcut lists so that an approved SDD plan can run unattended through all independent phases, log reversible Two-Way Door choices to an in-plan `## Decision Ledger`, park One-Way Doors cleanly and pivot sideways, run unattended browser/UI verification when needed, and stop at a Morning Brief `ratify` checkpoint before `verify`, `archive`, and `┃` `ship`.

## Affected modules

- `scripts/check_sdd_docs.py` — parse `Decisions:` baton field, allow `SOFT_HOLD` in `can_auto_advance`, add `## Decision Ledger` parser and `unratified-decisions` / `invalid-decision-status` checks in `validate_repository`, and surface pending/blocked decision counts in `status`.
- `tests/test_check_sdd_docs.py` — unit & integration tests covering Decision Ledger validation, `can_auto_advance` (`DONE`/`SOFT_HOLD`/`HARD_BLOCK` + `Decisions:`), and `status` decision counts.
- `docs/dev/workflows/phase-worker.md` — align `PHASE RESULT` schema with `super-looper.md` and `can-auto-advance`, add `mode: autopilot` 3-tier decision rules, Ratchet clean-park rule, and browser verification priority.
- `docs/dev/workflows/super-looper.md` — document `mode: autopilot`, 3-tier decision policy, sideways pivot eligibility rule, unattended browser verification priority, Morning Brief closeout, and `SOFT_HOLD` auto-advance parity.
- `docs/dev/workflows/handhold.md` — add `autopilot` shortcut, Track A step 6.5 (`ratify`), and `autopilot` -> Morning Brief handoff rules.
- `docs/dev/plans/_TEMPLATE.md` — add optional `## Decision Ledger` table section.
- `docs/dev/README.md` — update token-hygiene browser note to reflect `autopilot` UI verification fallback.
- `AGENTS.md` and `template/AGENTS.md` — add `autopilot` to the inline Handhold shortcut list.

## Task tracker (source of truth for progress)

Update status as you go. Keep task numbering stable.

| # | Task | Files | Size | Status |
| --- | --- | --- | --- | --- |
| 1 | Add `## Decision Ledger` parsing and ratification validation (`unratified-decisions`, `invalid-decision-status`) to `validate_repository`, plus pending/blocked counts in `status` | `scripts/check_sdd_docs.py`, `tests/test_check_sdd_docs.py` | M | ✅ done |
| 2 | Extend `_parse_baton_fields` (`Decisions:`) and update `can_auto_advance` to accept `SOFT_HOLD` alongside `PASS`/`DONE` while halting on `HARD_BLOCK`/`INCOMPLETE` | `scripts/check_sdd_docs.py`, `tests/test_check_sdd_docs.py` | S | ✅ done |
| 3 | Update `phase-worker.md` to unify the `PHASE RESULT` baton schema and add `mode: autopilot` 3-tier decision, Ratchet clean-park, and browser verification rules | `docs/dev/workflows/phase-worker.md` | M | ✅ done |
| 4 | Update `super-looper.md` with `mode: autopilot`, 3-tier decision policy, sideways pivot eligibility, unattended browser verification, and Morning Brief closeout | `docs/dev/workflows/super-looper.md` | M | ✅ done |
| 5 | Update `handhold.md`, `plans/_TEMPLATE.md`, `docs/dev/README.md`, `AGENTS.md`, and `template/AGENTS.md` with `autopilot`, Track A step 6.5 (`ratify`), and the Decision Ledger table | `docs/dev/workflows/handhold.md`, `docs/dev/plans/_TEMPLATE.md`, `docs/dev/README.md`, `AGENTS.md`, `template/AGENTS.md` | M | ✅ done |
| 6 | Full verification sweep: pytest, ruff, mypy, `check_sdd_docs.py validate`, and shipped-file fixer tests | `tests/test_check_sdd_docs.py`, `tests/test_bootstrap.py` | S | ✅ done |

Status values: ☐ todo · ▶ in progress · ✅ done · ⛔ blocked.

## Decision Ledger

Record reversible choices taken during `autopilot` runs (`PENDING`) and parked
One-Way Door blockers (`BLOCKED`). All rows must be `RATIFIED` or `REVISED`
before the plan can be marked `Done` or archived.

| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |

## Test plan

- **Unit (`tests/test_check_sdd_docs.py`):**
  - `_parse_decision_ledger` / `validate_repository`: active `In progress` plan with `PENDING`/`BLOCKED` rows passes; `Done` or archived plan with `PENDING` or `BLOCKED` row fails with `unratified-decisions`; `Done` archived plan with `RATIFIED`/`REVISED` rows passes; unrecognized status fails with `invalid-decision-status`; plan without `## Decision Ledger` passes.
  - `_parse_baton_fields` & `can_auto_advance`: `PHASE RESULT: DONE` and `PHASE RESULT: SOFT_HOLD` with `Decisions: D1` and `Escalation Tripwires: NONE` return `AUTO_ADVANCE: OK`; `HARD_BLOCK` and `INCOMPLETE` return `HALT`.
  - `status`: reports pending/blocked decision counts in text and `--json` output when present, omits when zero.
- **Integration (`tests/test_bootstrap.py`, `python -m pytest tests -q`):**
  - `test_shipped_files_pass_the_kits_own_fixers` passes on all edited `docs/dev/` and `template/` files.
  - `python scripts/check_sdd_docs.py validate` passes with exit code 0 (including instruction budget and harness checks).
  - `ruff check .` and `mypy` pass cleanly.
- **Evals & observable criteria:**
  - Verify `phase-worker.md` sample output parses cleanly through `_parse_baton_fields()` and satisfies `can_auto_advance()`.
- **Manual / browser:** N/A (CLI and markdown kit; no browser UI surface in `dev-process-kit` itself).

## Risks

- Sideways pivot after a `HARD_BLOCK` could run on dirty state or overlap blocked files — covered by `architect` lens (mitigated via Ratchet clean-park invariant and disjoint-`Files` pivot guard).
- Instruction budget regression from editing `AGENTS.md` / `template/AGENTS.md` — covered by `simplification-expert` lens (mitigated by adding only the single `autopilot` token and verifying via `validate`).
- Breaking existing downstream plans that lack `## Decision Ledger` — covered by `planner` lens (mitigated by making the section strictly opt-in).

## Open questions

None.

## Adversarial review

Reviewed together with `docs/dev/specs/2026-11-25-autopilot-super-looper-design.md` using `architect`, `planner`, and `simplification-expert` lenses inline:
- Resolved `architect` BLOCKER (dirty worktree/WIP commit on `HARD_BLOCK` breaking sideways pivot) via the Ratchet clean-park rule in Tasks 3–4.
- Resolved `architect` HIGH (sideways pivot into overlapping/dependent tasks) via explicit pivot-eligibility rules in Task 4.
- Resolved `planner` HIGH (backwards compatibility with existing plans and `_TEMPLATE.md`) via opt-in ledger parsing in Task 1.
- Resolved `simplification-expert` MEDIUM (no new `ratify` CLI subcommand) by keeping Layer 2 changes inside existing `validate`, `can-auto-advance`, and `status` entrypoints.
- **Final Spec + Plan Gate:** PASSED.

## Verification log

- 2026-11-25: `python scripts/check_sdd_docs.py validate` → PASS (spec + plan linked, adversarial review gate recorded).
- 2026-11-30 (Phase 1): `python -m pytest tests/test_check_sdd_docs.py -q --tb=short` → PASS (82 passed); `python scripts/check_sdd_docs.py validate` → PASS.
- 2026-11-30 (Phase 2): `python -m pytest tests/test_check_sdd_docs.py -q --tb=short` → PASS (84 passed); `python scripts/check_sdd_docs.py validate` → PASS.
- 2026-11-30 (Phase 3): `python -m pytest tests/test_bootstrap.py -k shipped_files_pass -q --tb=short` → PASS (1 passed); `python scripts/check_sdd_docs.py validate` → PASS.
- 2026-11-30 (Phase 4): `python -m pytest tests/test_bootstrap.py -k shipped_files_pass -q --tb=short` → PASS (1 passed); `python scripts/check_sdd_docs.py validate` → PASS.
- 2026-11-30 (Phase 5): `python -m pytest tests/test_bootstrap.py -q --tb=short` → PASS (27 passed); `python scripts/check_sdd_docs.py validate` → PASS.
- 2026-11-30 (Phase 6): `python -m pytest tests -q --tb=short` → PASS (165 passed, including `test_phase_worker_sample_baton_parses_and_passes_can_auto_advance` and `test_shipped_files_pass_the_kits_own_fixers`); `uvx ruff check .` → PASS; `uvx mypy` → PASS (6 source files); `python scripts/check_sdd_docs.py validate` → PASS.
