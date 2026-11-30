# Autopilot Super Looper & Decision Ratification — Design Spec

**Date:** 2026-11-25
**Status:** Approved for implementation
<!-- Draft | In Review | Approved for implementation | Shipped | Superseded -->
**Owner:** Jon Streeter
**Plan:** `docs/dev/plans/2026-11-25-autopilot-super-looper.md`
**Scope:** Adds an unattended `autopilot` mode to Super Looper and Handhold with a 3-tier decision policy (Two-Way Door auto-proceed, One-Way Door park + sideways pivot, Holdable defer), an in-plan `## Decision Ledger` table, a pre-verify `ratify` Morning Brief checkpoint, unattended browser verification priority, and Layer 2 enforcement in `scripts/check_sdd_docs.py`. Does not change `bootstrap.py` copy lists, does not add new CLI subcommands, and never authorizes crossing the `┃` release boundary (push, PR, merge, deploy, or archive) unattended.

---

## Motivation

Today, running an approved SDD plan unattended (e.g. overnight) stalls almost immediately for four structural reasons:

1. **No one-word trigger:** `handhold.md` has `d` and `dd`, both of which stop at any decision, while `super-looper.md` requires prose opt-in (`"run autonomous"`) for `auto_advance`.
2. **Binary `HARD_BLOCK` wall:** `phase-worker.md` classifies *every* product, scope, or minor design ambiguity as a `HARD_BLOCK`, halting the entire overnight run even when a safe, reversible default exists.
3. **No structured ratification path:** Without a repository-local Decision Ledger and a morning ratification gate, an agent cannot safely proceed with a recommended default and guarantee human review before shipping.
4. **Baton schema mismatch:** `phase-worker.md` still specifies an older `PHASE RESULT` block (`status: DONE`, omitting `Verify:` and `Escalation Tripwires:`) that fails `check_sdd_docs.py can-auto-advance`, and `can_auto_advance()` halts on `SOFT_HOLD` even though `super-looper.md` allows continuing on `SOFT_HOLD`.

Users currently compensate by re-explaining an ad-hoc "I'm going to bed, take the recommended choice, use browser MCP if needed, and show me decisions in the morning" prompt every session. Codifying this as `autopilot` turns high-engagement planning + unattended execution + morning ratification into a first-class, mechanically enforced kit capability.

## Design tenets

1. **Three-layer conformance (`ADR-0001`):** Process rules live in Layer 1 (`docs/dev/workflows/`, `docs/dev/plans/_TEMPLATE.md`, `docs/dev/README.md`); mechanical parsing and gates live in Layer 2 (`scripts/check_sdd_docs.py`, Python 3.9+ stdlib only); Layer 3 (`AGENTS.md`, `template/AGENTS.md`) adds only the `autopilot` token to the existing Handhold shortcut list.
2. **Never cross `┃` unattended:** `autopilot` stops strictly before `archive`, `push`, `PR`, `merge`, and `deploy`. No remote or irreversible release action ever runs unattended.
3. **Two-Way Doors proceed; One-Way Doors park & pivot:** Reversible local choices proceed with the recommended/idiomatic default and are logged `PENDING`. Irreversible choices (Escalation Tripwires, auth/tenancy/storage-of-record, Tier 3 contracts, missing credentials, failed verification after remediation) never guess — they park the task cleanly and pivot sideways to independent rows if any exist.
4. **Ratchet clean-worktree invariant:** A parked `HARD_BLOCK` in `autopilot` mode must never leave dirty product files or a broken WIP commit on the branch; unverified product edits are reverted before parking so the next independent phase starts from a green, clean worktree.
5. **Mechanical ratification gate:** Layer 2 `validate` blocks marking a plan `Done` or archiving it while any `## Decision Ledger` row is `PENDING` or `BLOCKED`, guaranteeing no overnight assumption can ship unratified.
6. **Zero new CLI subcommands:** Ratification updates the plan's markdown table directly (`PENDING` -> `RATIFIED` / `REVISED`). Existing `validate`, `can-auto-advance`, and `status` commands absorb all Layer 2 checks.
7. **Backwards compatibility:** Plans without a `## Decision Ledger` section remain valid; standard (non-autopilot) Super Looper behavior is preserved.

## Data flow

```
User replies `autopilot` (Handhold) or invokes Super Looper in autopilot mode
  -> Conductor sets mode=autopilot, auto_advance=on
  -> Packs CONTEXT PACK (includes `mode: autopilot`) -> spawns fresh phase worker
  -> Phase worker executes task:
       - Two-Way Door ambiguity -> picks recommended default, appends PENDING row to
         plan's `## Decision Ledger`, verifies (CLI -> browser MCP -> PENDING visual note),
         commits phase + ledger update + baton (`PHASE RESULT: DONE`, `Decisions: D1`)
       - One-Way Door / Tripwire / failed remediation -> reverts unverified product edits,
         marks tracker row `⛔ blocked`, appends BLOCKED row to `## Decision Ledger`,
         commits baton (`chore(sdd): park blocked task <N>`), returns `HARD_BLOCK`
  -> Conductor runs `accept-gate` + out-of-band `verify:` + `can-auto-advance`
       - On `DONE` / `SOFT_HOLD` + `AUTO_ADVANCE: OK` -> packs next todo row
       - On `HARD_BLOCK` in `autopilot` -> checks remaining `☐ todo` rows for
         independent pivot (no declared dependency & disjoint `Files`); pivots if found,
         else halts loop
  -> Loop finishes (PLAN_COMPLETE or no unblocked rows left)
  -> Conductor emits Morning Brief & hands control to Handhold at Track A step 6.5 (`ratify`)
  -> User reviews Decision Ledger (`ratify all` / revise specific IDs), tests app, tweaks
  -> Plan ledger rows become `RATIFIED` / `REVISED`
  -> `check_sdd_docs.py validate` passes -> Track A step 7 (`verify`) -> 8 (`archive`) -> ┃ `ship`
```

## Interface contracts

### 1. Handhold shortcut & Track A map (`docs/dev/workflows/handhold.md`)

- **New shortcut token:** `autopilot`
  - Meaning: Engage `super-looper.md` in `mode: autopilot` (`auto_advance: on`). Drive all remaining independent tracker rows through steps 4–6 without pausing for routine confirmation, applying the 3-tier decision policy and unattended browser verification, then stop at **`ratify`** (before `verify`, `archive`, and `┃`).
- **Track A step 6.5 (`ratify`):** Inserted between `4–6 build (super-looper)` and `7 full verify` whenever `autopilot` ran or the plan has `PENDING`/`BLOCKED` Decision Ledger rows. Omitted from the Map for Tier 1 patches or standard runs with no pending decisions.
- **`AGENTS.md` and `template/AGENTS.md`:** Add `autopilot` to the inline shortcut list (`d`, `dd`, `to <step>`, `autopilot`, `ship`, `p`). No other lines added (preserves instruction token budget).

### 2. Super Looper & Phase Worker contract (`docs/dev/workflows/super-looper.md`, `phase-worker.md`)

- **Context pack field:** `mode: standard | autopilot` (defaults to `standard` if omitted).
- **3-Tier Decision Policy (when `mode: autopilot`):**
  1. **Two-Way Door (Reversible):** Minor UX/copy/defaults, internal helper layout, non-contract naming, or implementation choices confined to `files:`. Pick the recommended/idiomatic/lowest-blast-radius option (Ponytail ladder), implement and verify normally, append a `PENDING` row to `## Decision Ledger` in the plan file, and record IDs in `Decisions:`.
  2. **One-Way Door (Irreversible / Tripwire):** Escalation tripwire fired, auth/tenancy/storage-of-record, Tier 3 contract authority change, missing credentials, destructive external side effect, or verification failure after remediation. Do **not** guess. Revert any unverified product-file edits (Ratchet rule), mark the tracker row `⛔ blocked`, append a `BLOCKED` row to `## Decision Ledger`, commit only the SDD artifacts (`chore(sdd): park blocked task <N>`), and return `HARD_BLOCK`.
  3. **Holdable:** Opt-in/vendor skips, out-of-scope follow-ups — record in `deferred:` and return `SOFT_HOLD`.
- **Sideways Pivot eligibility (Conductor, `mode: autopilot` only):**
  - After a clean `HARD_BLOCK` park, inspect remaining `☐ todo` rows in tracker order.
  - A row is pivot-eligible iff (a) it does not declare a dependency on any `⛔ blocked` row, and (b) none of its `Files` paths overlap any `⛔ blocked` row's `Files`.
  - If eligible, pack and spawn that row; otherwise halt and emit the Morning Brief.
- **Unattended Browser / UI Verification priority (when `mode: autopilot` touches UI):**
  1. Headless CLI runner (e.g. `npx playwright test`) if configured.
  2. Harness browser tool / browser MCP to verify rendered state, console errors, and key flows, recording evidence in the verification log / handoff.
  3. If no browser tool is available in the harness, do not stall — log a `PENDING` visual-verification row in `## Decision Ledger` and continue.
- **Unified `PHASE RESULT` baton schema (`phase-worker.md` aligned with `super-looper.md` and `_parse_baton_fields`):**
  ```markdown
  PHASE RESULT: DONE | SOFT_HOLD | HARD_BLOCK | INCOMPLETE
  Tasks: [numbers]
  Verify: <concrete command>
  MSW Audit: <details or PASS>
  Escalation Tripwires: NONE | FIRED: <trigger>
  Decisions: NONE | D1, D2
  Telemetry: ToolCalls: <N> | Starvation: NONE | <note>
  Commit: <hash or none>
  Handoff: <path>
  ```
- **Morning Brief (Closeout when `mode: autopilot`):**
  1. Summary of phases completed, commits landed, and any blocked/skipped rows.
  2. Numbered table/list of all `PENDING` and `BLOCKED` Decision Ledger rows with commit hashes.
  3. Verification and browser/UI evidence summary.
  4. Hand control to Handhold at `ratify` (Decision: `🔴 needed — ratify N autopilot decision(s)` when any `PENDING`/`BLOCKED` rows exist; otherwise `7 full verify`).

### 3. In-Plan Decision Ledger format (`docs/dev/plans/_TEMPLATE.md`)

Optional `## Decision Ledger` section in plan documents:

```markdown
## Decision Ledger

Record reversible choices taken during `autopilot` runs (`PENDING`) and parked
One-Way Door blockers (`BLOCKED`). All rows must be `RATIFIED` or `REVISED`
before the plan can be marked `Done` or archived.

| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
```

Valid `Status` values (case-insensitive): `PENDING`, `BLOCKED`, `RATIFIED`, `REVISED`.

### 4. Layer 2 CLI engine (`scripts/check_sdd_docs.py`)

- **`_parse_baton_fields(text)`:** Add `"decisions"` regex matching `Decisions?:` line.
- **`can_auto_advance(...)`:**
  - Accept `PHASE RESULT` in `{"PASS", "DONE", "SOFT_HOLD"}` (reject `HARD_BLOCK`, `INCOMPLETE`, missing/unknown).
  - Retain all six safety checks: clean worktree, valid phase result, concrete `Verify:`, `Escalation Tripwires: NONE`, contract authority safety, and `validate_repository` == 0.
- **`_parse_decision_ledger(lines)` & `_validate_decision_ledger(root, path, status, lines)`:**
  - Parse markdown table rows under `## Decision Ledger` (until next `## ` heading or EOF). Skip template files (`_TEMPLATE.md`).
  - For every data row, validate the `Status` column (last column, or column named `Status` in the header) is in `{"PENDING", "BLOCKED", "RATIFIED", "REVISED"}`; emit `invalid-decision-status` otherwise.
  - When `status in COMPLETED_PLAN_STATUSES` (`Done`) OR `"/archive/" in relative_path`, if any row has status `PENDING` or `BLOCKED`, emit `unratified-decisions` violation naming the row IDs.
- **`status` output:**
  - When an active plan contains `PENDING` or `BLOCKED` Decision Ledger rows, print a summary line under that plan (e.g. `  Decisions: 2 pending ratification, 1 blocked`) and include counts in `--json` output (`pending_decisions`, `blocked_decisions`).

### What stays the same

- `accept-gate` CLI flags and allowlist semantics (the plan file is already an allowed workflow artifact in `accept-gate`).
- `contracts.json`, `.dev-process-kit.json`, and `bootstrap.py` file copy manifests.
- Standard `d`, `dd`, `to <step>`, `ship`, `park` Handhold shortcuts.

## Edge cases & failure modes

- **Plan has no `## Decision Ledger` section:** Parser returns empty list; zero violations. Existing plans and tests remain 100% unaffected.
- **Empty `## Decision Ledger` table (header + separator only):** Valid; zero pending/blocked rows.
- **Worker hits `HARD_BLOCK` mid-edit in `autopilot` mode:** Ratchet rule requires reverting unverified product-file edits before committing the parked SDD baton. If the worktree is still dirty or `accept-gate` fails, the conductor halts immediately instead of pivoting sideways.
- **Cascading dependency after a blocked row:** If Task 2 is `⛔ blocked` and Task 3 overlaps Task 2's `Files` or references Task 2 as a prerequisite, the conductor does *not* pivot to Task 3; it checks Task 4+ or halts with the Morning Brief.
- **User tries to archive or mark plan `Done` with `PENDING` decisions:** `check_sdd_docs.py validate` exits non-zero with `unratified-decisions`, blocking archive and CI.
- **Malformed `Status` cell in Decision Ledger (e.g., `TBD`, `OPEN`):** `validate` catches it immediately with `invalid-decision-status` during the phase's own validation step.
- **Harness has no browser tool during UI phase in `autopilot`:** Worker logs a `PENDING` visual-verification row in `## Decision Ledger` and continues rather than stalling.

## Observable success criteria / evals

- **Golden cases:**
  - `check_sdd_docs.py validate` passes on an active `In progress` plan containing `PENDING` and `BLOCKED` Decision Ledger rows.
  - `check_sdd_docs.py validate` passes on an archived `Done` plan where all Decision Ledger rows are `RATIFIED` or `REVISED`.
  - `check_sdd_docs.py can-auto-advance` returns `AUTO_ADVANCE: OK` (exit 0) for a baton formatted with `phase-worker.md`'s updated schema (`PHASE RESULT: DONE` or `SOFT_HOLD`, `Decisions: D1`, `Escalation Tripwires: NONE`).
  - `check_sdd_docs.py status` prints pending/blocked decision counts for an active plan with unresolved ledger rows (and exposes them in `--json`).
- **Invariants:**
  - Every shipped file in `docs/dev/` and `template/` passes `test_shipped_files_pass_the_kits_own_fixers` (single trailing newline, no trailing whitespace) and instruction budget checks.
  - Plans without `## Decision Ledger` produce identical `validate` and `status` behavior to before.
- **Failure assertions:**
  - `check_sdd_docs.py validate` emits `unratified-decisions` (exit 1) when a `Done` or archived plan has any `PENDING` or `BLOCKED` Decision Ledger row.
  - `check_sdd_docs.py validate` emits `invalid-decision-status` (exit 1) when a Decision Ledger row uses an unrecognized status.
  - `check_sdd_docs.py can-auto-advance` returns `HALT` (exit 1) on `PHASE RESULT: HARD_BLOCK` or `INCOMPLETE` or `Escalation Tripwires: FIRED: ...`.

## Adversarial review

Applied `architect`, `planner`, and `simplification-expert` lenses inline against this spec and `docs/dev/plans/2026-11-25-autopilot-super-looper.md`:

- **BLOCKER (`architect`) — Dirty worktree / broken WIP commit breaks sideways pivot:** If a worker hits `HARD_BLOCK` and leaves a WIP commit or dirty files, pivoting sideways either fails `can-auto-advance` or builds subsequent phases on broken code.
  - *Resolution:* Added Design Tenet 4 (Ratchet clean-worktree invariant): in `autopilot`, unverified product edits are reverted before parking the `⛔ blocked` task, committing only SDD state (`chore(sdd): park blocked task <N>`).
- **HIGH (`architect`) — Sideways pivot into dependent/overlapping tasks:** Pivoting blindly to the next `☐ todo` row can corrupt files owned by the blocked task.
  - *Resolution:* Added explicit pivot-eligibility rule (no declared dependency and disjoint `Files` paths) in Interface Contracts and Edge Cases.
- **HIGH (`planner`) — Backwards compatibility with existing plans and `_TEMPLATE.md`:** Strict ledger validation could break existing plans or template files.
  - *Resolution:* Made `## Decision Ledger` opt-in (empty when absent) and excluded `_TEMPLATE.md` from ledger validation.
- **MEDIUM (`simplification-expert`) — Avoid unnecessary CLI ceremony:** Considered adding a `check_sdd_docs.py ratify` subcommand; rejected because editing the markdown table directly is simpler and keeps Layer 2 minimal (Design Tenet 6).

**Final Spec + Plan Gate:** PASSED (no open BLOCKER or HIGH findings remaining; ready for owner approval).

## Out of scope

- Multi-agent parallel worktree execution (Super Looper remains strictly one worker at a time).
- Automatic git push, PR creation, or deployment during `autopilot` (the `┃` boundary is never crossed unattended).
- A dedicated `check_sdd_docs.py ratify` mutating CLI subcommand (candidate follow-up only if markdown edits prove error-prone).
- Interactive web UI for decision ratification.

## Open questions

None — trigger word (`autopilot`), ledger location (in-plan `## Decision Ledger` table), and Tier 3 scope were confirmed by the owner.
