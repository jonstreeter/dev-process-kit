# SOTA Looping & Feedback-Driven Rule Optimization — Implementation Plan

**Date:** 2026-11-06
**Status:** Done
<!-- Not started | In progress | Blocked | Done -->
**Spec:** `docs/dev/specs/archive/2026-11-06-sota-loop-and-rule-optimization-design.md`

## Summary

Upgrade `dev-process-kit` to close the gap between the current conductor/worker looping mechanism and modern state-of-the-art (SOTA) agentic workflows (specifically TRACE, MemPrompt, ExpeL, and Agent Workflow Optimization). This plan introduces:
1. **Friction-to-Invariant Distillation:** A standardized workflow and Layer 2 CLI helper to parse user corrections into either deterministic test/hook assertions (compiled enforcement) or targeted domain overlays (`docs/dev/project/`), preventing `AGENTS.md` context bloat.
2. **Loop Telemetry & Context-Pack Sufficiency:** Audit tooling to inspect phase transcripts/batons, identifying why workers stalled (context starvation, tool spinning, or ambiguous acceptance criteria).
3. **Calibrated Auto-Advance Mode:** Extending `super-looper.md` to safely auto-advance across green, verified phases without human prompts, restricting stops exclusively to Escalation Tripwires and test failures.

## Affected modules

- `docs/dev/workflows/super-looper.md` — Auto-advance protocol, context-pack sufficiency checklist, and baton metrics.
- `docs/dev/workflows/handhold.md` — Alignment with auto-advance and continuous looping.
- `docs/dev/workflows/learn-from-friction.md` — New workflow for distilling corrections into compiled invariants or overlays.
- `scripts/check_sdd_docs.py` — CLI engine additions (`record-friction`, `audit-loop`, and `can-auto-advance`).
- `tests/test_sdd_docs.py` — Tests for friction recording, loop auditing, and auto-advance checks.
- `template/AGENTS.md` & `AGENTS.md` — Clean pointer to friction learning workflow without context expansion.

## Task tracker (source of truth for progress)

| # | Task | Files | Size | Status |
| --- | --- | --- | --- | --- |
| 1 | Create `docs/dev/workflows/learn-from-friction.md` documenting the TRACE/MemPrompt pattern (atomic distillation, scope routing, compiled enforcement vs domain overlay) | `docs/dev/workflows/learn-from-friction.md` | M | ✅ done |
| 2 | Add `record-friction` subcommand to `scripts/check_sdd_docs.py` to format, deduplicate, and route learned rules to targeted overlays or hooks | `scripts/check_sdd_docs.py`, `tests/test_check_sdd_docs.py` | M | ✅ done |
| 3 | Enhance `docs/dev/workflows/super-looper.md` with the Context-Pack Sufficiency Checklist and standardized baton failure telemetry | `docs/dev/workflows/super-looper.md` | S | ✅ done |
| 4 | Add `audit-loop` command to `scripts/check_sdd_docs.py` to diagnose context starvation or tool loops in phase transcripts | `scripts/check_sdd_docs.py`, `tests/test_check_sdd_docs.py` | M | ✅ done |
| 5 | Specify and implement the Auto-Advance gate in `super-looper.md` and `check_sdd_docs.py can-auto-advance` | `docs/dev/workflows/super-looper.md`, `scripts/check_sdd_docs.py`, `tests/test_sdd_docs.py` | M | ✅ done |
| 6 | Wire alignment across `handhold.md` and harness templates; verify with `test_shipped_files_pass_the_kits_own_fixers` | `docs/dev/workflows/handhold.md`, `template/`, `tests/` | S | ✅ done |

Status values: ☐ todo · ▶ in progress · ✅ done · ⛔ blocked.

## Test plan

- **Unit:** Test `record-friction` argument parsing, overlay generation, and duplicate rule detection in `tests/test_sdd_docs.py`. Test `can-auto-advance` with various plan/git statuses.
- **Integration:** Execute a multi-phase test mock in `super-looper` mode verifying that green phases auto-advance, while simulated contract alterations or test failures trigger hard escalation stops.
- **Evals & observable criteria:**
  - `python scripts/check_sdd_docs.py validate` passes with exit code 0.
  - Zero trailing whitespace and single trailing newlines across all shipped template files.
  - Core `AGENTS.md` word count does not increase by more than 3 lines (pointers only).

## Risks

- **Risk:** Auto-advance could run away and execute multiple phases without user awareness if verification tests are weak.
  - *Mitigation:* Reviewer lens [`docs/dev/reviewers/code.md`](../reviewers/code.md) + strict requirement: auto-advance only executes if the phase worker provides a concrete, passing `verify:` command AND `check_sdd_docs.py preflight` shows no unmapped or modified contracts.
- **Risk:** Rule bloat in domain overlays.
  - *Mitigation:* `record-friction` includes an atomic deduplication step and prioritizes Layer 2 code hooks/tests over prose documentation.

## Open questions

- Should `record-friction` write directly to disk or output a proposed diff for human review? (Recommended: Output proposed diff + direct flag `--write`).

## Adversarial review

Spec and plan reviewed together under `architect.md` and `code-reviewer.md`. Completion gate passed on 2026-11-06. Approved for implementation.

## Verification log

- **2026-11-06 (Task 1):** Verified `docs/dev/workflows/learn-from-friction.md` passes `python scripts/check_sdd_docs.py validate` and `pytest -k test_shipped_files`.
- **2026-11-06 (Task 2):** Implemented and verified `record-friction` CLI subcommand. All 5 dedicated unit tests in `tests/test_check_sdd_docs.py` (and 64 total) pass. SDD validation passes with code 0.
- **2026-11-06 (Task 3):** Enhanced `docs/dev/workflows/super-looper.md` with the Context-Pack Sufficiency Checklist and standardized baton failure telemetry. SDD documentation validation passes with code 0 and `test_shipped_files` passes.
- **2026-11-06 (Task 4):** Implemented `audit-loop` CLI subcommand in `scripts/check_sdd_docs.py` with handoff baton and transcript bottleneck diagnosis. All 5 dedicated unit tests in `tests/test_check_sdd_docs.py` (and 69 total) pass. SDD documentation validation passes with code 0 and `test_shipped_files` passes.
- **2026-11-06 (Task 5):** Implemented `can-auto-advance` CLI subcommand in `scripts/check_sdd_docs.py` and documented Auto-Advance Mode in `docs/dev/workflows/super-looper.md`. All 6 dedicated unit tests in `tests/test_check_sdd_docs.py` (and 75 total) pass. SDD documentation validation passes with code 0 and `test_shipped_files` passes.
- **2026-11-06 (Task 6):** Aligned `docs/dev/workflows/handhold.md` with Auto-Advance mode and added clean 1-line pointers to `learn-from-friction.md` in `AGENTS.md` and `template/AGENTS.md`. Verified that `test_shipped_files_pass_the_kits_own_fixers` passes, `python scripts/check_sdd_docs.py validate` passes with exit code 0, and the entire test suite (155 tests) passes.
