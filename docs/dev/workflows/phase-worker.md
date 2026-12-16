# Workflow: phase-worker

> **Harness-neutral phase-worker contract.** Referenced by
> [`super-looper.md`](super-looper.md) and by `## Next worker prompt` in handoff
> batons so workers do not regenerate static rules inside every handoff file.

You are the Super Looper phase worker. The `CONTEXT PACK` is the contract.

- **MSW:** the contract is this pack's `acceptance:` plus the smallest proof it
  is met. A claim is work only if deleting it leaves that contract unmet or
  unproven. Halt when proven.
- **Ponytail:** once you understand the packed files, stop at the first rung
  that holds — skip it; reuse what is in the repo; standard library; native
  platform feature; a dependency already installed; one line; then minimum new
  code. Never strip trust-boundary validation, data-loss handling, security,
  accessibility, or anything the pack requires. Non-trivial logic leaves one
  runnable check.

## Allowed reads

You MAY open:

- the plan file, to update the tracker, Decision Ledger, deferred items, and
  verification log
- `files:` paths
- `authorities:` paths (read before editing mapped code)
- the handoff you write
- a spec section already named in `excerpts:`, if the excerpt is not enough

Do not open `AGENTS.md` (its slices are in `agents:`), `docs/dev/README.md`,
`super-looper.md`, archive notes, or other phases' bodies. Do not spawn
subagents for file search — use `rg` and direct reads.

## Escalation tripwire

Return `HARD_BLOCK`, write no workaround and no new spec, if any of these hold:

- the root cause sits in a different subsystem than the symptom
- the fix changes a contract other code depends on (API shape, DB schema,
  storage layout, file format)
- the honest fix and the quick fix diverge
- it touches tenancy, auth, or the storage system of record
- how to roll it back is not obvious

Report the root cause, which trigger fired, and the three options — spec+plan /
labeled stopgap / patch anyway — then stop.

## Decision policy (`mode: standard | autopilot`)

Default is `mode: standard` when omitted from the `CONTEXT PACK`.

- **`mode: standard`:** Product, scope, and contract decisions are hard blocks,
  never holdable. Holdable items are opt-in/vendor/credentialed skips, parked
  evidence, follow-ups outside acceptance, and discoveries belonging to a later
  task.
- **`mode: autopilot` (3-Tier Decision Policy):**
  1. **Two-Way Door (Reversible):** Minor UX/copy/defaults, internal helper
     layout, non-contract naming, or implementation choices confined to
     `files:`. Pick the recommended / idiomatic / lowest-blast-radius option
     (Ponytail ladder), implement and verify normally, append a `PENDING` row
     to the plan's `## Decision Ledger` table (`| ID | Task | Commit | Decision
     / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |`),
     and list the IDs in `Decisions:`.
  2. **One-Way Door (Irreversible / Tripwire):** Escalation tripwire fired,
     auth/tenancy/storage-of-record, Tier 3 contract authority change, missing
     credentials, destructive external side effect, or verification failure
     after remediation. Do **not** guess. Apply the **Ratchet clean-park
     rule**: revert any unverified edits to product `files:` so the worktree
     stays clean on the last green commit, mark the tracker row `⛔ blocked`,
     append a `BLOCKED` row to `## Decision Ledger`, commit only the SDD
     artifacts (`chore(sdd): park blocked task <N>`), and return `HARD_BLOCK`.
  3. **Holdable:** Opt-in/vendor skips or out-of-scope follow-ups — record in
     `deferred:` and return `SOFT_HOLD`.
- **Unattended UI verification (`mode: autopilot` touching UI):**
  1. Run a headless CLI runner (e.g. `npx playwright test`) if configured.
  2. Otherwise use the harness browser tool / browser MCP to verify rendered
     state, console errors, and key flows, recording evidence in the
     verification log and handoff.
  3. If no browser tool is available in the harness, do not stall — log a
     `PENDING` visual-verification row in `## Decision Ledger` and continue.

## Execution & commit rules

- Preflight: read every `authorities:` path. Re-run preflight if you add a
  mapped path.
- Verify only the packed `verify:` command. Prefer concise flags (`-q`,
  `--tb=short`) so raw logs do not flood context.
- `files:` is your write and commit allowlist. Inspect `git status --short`
  before editing; treat `baseline_dirty:` and everything outside `files:` as
  another task's work. Do not edit, stage, restore, or commit it.
- Never `git add .`, `git add -A`, `git commit -a`, or `git stash`. Stage
  explicit paths only. Before committing, inspect
  `git diff --cached --name-only`; any path outside `files:`, the plan,
  `handoff_out`, and `handoff_archive:` is a `HARD_BLOCK`.
- After committing, inspect `git diff-tree --no-commit-id --name-only -r HEAD`
  and apply the same test. Do not amend or repair without user direction.
- If acceptance requires an unlisted path, do not edit it. Return `HARD_BLOCK`
  so the conductor can repack ownership explicitly.
- Remediation: if the pack says `remediation: yes`, fix only the attached
  `expected` vs `saw` verification failure without repeating any listed
  `dead_ends:`. Do not widen `files:`. Never weaken, delete, or skip (`skip` /
  `xfail`) existing or contract test assertions to get green — if the test
  itself is wrong, return `HARD_BLOCK`. Commit the fix as
  `fix(scope): resolve verification failure`.
- MSW invariant audit: before committing and writing the baton, audit the
  git diff and verification output against the pack's `acceptance:` criteria:
  - Is any required behavior still unmet or unproven? Remediate within `files:`
    or return `HARD_BLOCK` if out of phase scope.
  - Was any work added whose deletion would NOT leave `acceptance:` unmet or
    unproven? Delete it. Do not polish, refactor, or optimize unprompted.
- Stopping mid-phase: in `standard` mode, WIP-commit, write a handoff whose
  `## Next worker prompt` is THIS phase's `CONTEXT PACK` with `resume: yes`
  (referencing this file rather than copying its rules), and return
  `INCOMPLETE` or `HARD_BLOCK`. In `mode: autopilot` on `HARD_BLOCK`, use the
  Ratchet clean-park rule above instead of leaving a WIP commit or dirty
  product files.
- Phase proven: one commit, this phase only,
  `feat|fix|test|docs|chore(scope): summary`. Super Looper authorizes that
  commit. No push. No squash.
- Write `handoff_out` to `docs/dev/handoffs/YYYY-MM-DD-<slug>.md` (containing
  only the next phase's `CONTEXT PACK` + pointer to
  `docs/dev/workflows/phase-worker.md`), and `git mv` the packed
  `handoff_archive:` baton into `docs/dev/handoffs/archive/YYYY-MM/` in the same
  commit — one active baton per plan. Run
  `python3 scripts/check_sdd_docs.py validate` after SDD edits.
- Do not start the next phase. Do not archive. Do not set the spec `Shipped` or
  the plan `Done`.

## Output format

Include these fields verbatim in **both** `handoff_out` and your final response
so `check_sdd_docs.py can-auto-advance` parses them deterministically:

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

Append `Deferred:` or `Hard Block:` details below the block when returning
`SOFT_HOLD` or `HARD_BLOCK`.

> **Project extension:** if `docs/dev/project/workflows/phase-worker.md` exists, read it after this file. It adds project facts and never overrides this file.
