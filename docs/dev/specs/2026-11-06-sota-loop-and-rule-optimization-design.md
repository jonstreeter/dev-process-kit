# SOTA Looping & Feedback-Driven Rule Optimization — Design Spec

**Date:** 2026-11-06
**Status:** Approved for implementation
<!-- Draft | In Review | Approved for implementation | Shipped | Superseded -->
**Owner:** Antigravity / dev-process-kit
**Plan:** `docs/dev/plans/2026-11-06-sota-loop-and-rule-optimization.md`
**Scope:** Defines the mechanism for (1) feedback-driven distillation of user corrections into compiled invariants and domain overlays, (2) conductor loop telemetry to detect context starvation and bottlenecks, and (3) an auto-advance mode for `super-looper.md` to safely reduce human-in-the-loop pauses. Does not modify harness-specific binary runtimes or external agent vendor APIs.

---

## Motivation

Modern state-of-the-art agent research (TRACE, MemPrompt, ExpeL, and Agent Workflow Optimization) reveals that:
1. Passive instruction appending to global prompt files (`AGENTS.md`) causes rule bloat, attention degradation, and compliance failure (>50% violation rates).
2. Autonomous multi-phase looping mechanisms (`super-looper.md`) frequently stall due to context starvation in worker context packs, false-positive escalation tripwires, or excessive human confirmation gates on verified green phases.

This feature equips `dev-process-kit` with Layer 2 CLI tooling and workflow specifications to close these gaps cleanly without violating the three-layer contract.

## Design tenets

1. **Deterministic Enforcement over Prompt Advice:** Wherever a user correction can be validated via AST, regex, exit code, or pytest, compile it into an assertion or hook rather than prose.
2. **Context Budget Protection:** Global instructions (`AGENTS.md`) must not grow. Learned prose rules route exclusively to targeted `docs/dev/project/` overlays or `contracts.json` mappings.
3. **Fail-Closed Escalation:** Auto-advance across phases only when acceptance criteria, MSW audit, and preflight pass without contract breaches. Any tripwire trigger halts immediately for human confirmation.
4. **Harness Neutrality:** All inspection and rule routing logic lives in Python 3.9+ stdlib Layer 2 CLI (`scripts/check_sdd_docs.py`), accessible identically from any agent harness.

## Data flow

```
[User Correction / Phase Friction]
               │
               ▼
   check_sdd_docs.py record-friction
               │
      ┌────────┴────────┐
      ▼                 ▼
[Deterministic]     [Prose/Policy]
      │                 │
      ▼                 ▼
Compiled Assertion   Targeted Overlay (`docs/dev/project/`)
(pytest / hook)      mapped in `contracts.json`
```

```
[Super Looper: Phase Worker finishes]
               │
               ▼
       `PHASE RESULT: PASS`
               │
               ▼
   check_sdd_docs.py can-auto-advance
               │
      ┌────────┴────────┐
      ▼                 ▼
[Tripwire / Error]   [Green & Clean]
      │                 │
      ▼                 ▼
Stop & prompt user   Conductor spawns Phase N+1 worker
```

## Interface contracts

- **CLI Engine (`scripts/check_sdd_docs.py`):**
  - `record-friction --trigger <condition> --rule <text> [--compile-hook <path>] [--overlay <path>] [--write]`: Validates, deduplicates, and formats a distilled rule.
  - `audit-loop <handoff-or-transcript>`: Inspects phase execution metrics, detects broad directory scans, and flags missing contract authorities.
  - `can-auto-advance --plan <path> --phase <N>`: Evaluates whether the last commit, baton, and preflight status meet all criteria for automated phase progression. Returns exit code 0 (advance) or 1 (halt with reason).

- **Super Looper Baton Contract:**
  `PHASE RESULT` block in worker handoffs extended with optional telemetry fields:
  ```markdown
  PHASE RESULT: PASS
  Tasks: [1]
  Verify: pytest tests/test_feature.py -q
  MSW Audit: Verified deleted mock expectations
  Escalation Tripwires: NONE
  ```

## Edge cases & failure modes

- **Contradictory Rules:** `record-friction` scans existing overlays and flags direct semantic conflicts before appending.
- **Unverified Phase:** If the phase worker failed to run or provide a `Verify:` command, `can-auto-advance` refuses to auto-advance.
- **Contract Boundary Crossings:** Any edit touching an authority in `contracts.json` that was not declared in the plan immediately disables auto-advance and prompts the user.

## Observable success criteria / evals

- **Golden cases:**
  - `python scripts/check_sdd_docs.py can-auto-advance` returns 0 on clean verified commit; returns non-zero when uncommitted diff or failed verify check exists.
  - `python scripts/check_sdd_docs.py record-friction` creates or updates valid Markdown overlays with zero trailing whitespace.
- **Invariants:**
  - `scripts/check_sdd_docs.py validate` passes on the repository.
  - `AGENTS.md` remains strictly within its role as a thin router.

## Adversarial review

- **Lenses:** `docs/dev/reviewers/architect.md` (Three-layer architecture preservation) and `docs/dev/reviewers/code-reviewer.md` (CLI test coverage and edge cases).
- **Findings & Resolutions:**
  - Auto-advance must never bypass human review on Tier 3 durable contract changes: Enforced via `contracts.json` boundary check in `can-auto-advance`.
  - Global `AGENTS.md` context budget: Kept strictly unchanged except for a 1-line pointer.
- **Review Gate:** Passed on 2026-11-06. Approved for implementation.

## Out of scope

- Direct neural weight fine-tuning (CAFT/LoRA).
- Harness-specific binary hooks (all logic remains standard Python).
