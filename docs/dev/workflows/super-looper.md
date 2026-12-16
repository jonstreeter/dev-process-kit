# Workflow: super-looper

> **Harness-neutral workflow.** Drive an approved plan to completion with one
> clean worker session per phase. The conductor is a tiny state machine; the
> worker sees a **context pack**, not the whole spec and plan. This file is the
> single source of truth — every harness reaches it the same way, see
> [Invoking this workflow](#invoking-this-workflow).

Remember to follow the MSW deletion rule for all claims — no exceptions
([`../principles.md`](../principles.md)).

## Why this exists

A plan with twelve tasks fails in one of two ways. Run in a single session, the
context fills: by task 9 the agent is reasoning about task 9 through a haze of
tasks 1–8, half-remembered and no longer true. Run as twelve fresh sessions by
hand, the person driving becomes the state machine — re-deriving where things
stopped, what was already proven, and what the next session needs to know.

Super Looper is the small amount of machinery that removes both. One session
holds the state and hands each phase exactly what that phase needs; one fresh
worker implements it, proves it, commits it, and writes the baton for the next.
Nothing else is added: no reviewer agents, no worktrees, no parallelism.

[`handhold.md`](handhold.md) is the compass and stays in charge of the
lifecycle. This is the engine it starts at Track A build.

## Invoking this workflow

Same rule as [handhold](handhold.md): the content is this file, and each
harness carries a thin pointer to it. Read and follow this file directly; never
reconstruct the loop from an adapter.

| Harness | Conductor | Phase worker |
| --- | --- | --- |
| Claude Code | this file, read in the main session | one subagent call per phase (`model: "sonnet"` by default), fresh each time |
| Codex | this file, read in the main session | one fresh sub-session per phase (standard coding model tier) |
| Kilo / Roo | this file, read in the main session | one fresh sub-session or subagent per phase (standard coding model tier) |
| Anything else | this file | whatever spawns a *fresh* session per phase |

**Model tier for phase workers:** Because the architectural reasoning was already
resolved in the spec and plan and distilled into the `CONTEXT PACK`, spawn phase
workers on the **Standard Worker (`worker` / `sonnet`)** capability tier by
default — never as an untiered `general-purpose` subagent that silently inherits
the top-tier reasoning model. Escalate a phase worker to the `deep` (`opus`)
tier only when a remediation pass or complex algorithmic task explicitly requires
it.

The conductor is not special machinery. It is whatever session is reading this
file: it holds the plan path, the next task numbers, and the last handoff, and
it spawns one worker at a time. No harness needs a bespoke command for it — a
slash command or skill, where a harness has them, is a pointer to this file and
nothing more (see [`../harnesses/README.md`](../harnesses/README.md)).

**Where a harness cannot spawn a fresh worker session, refuse.** Say so, name
the workflow, and tell the user to run it from a harness that can. Do not fall
back to implementing phases in the conductor session, and do not reuse one
session across phases: the clean-worker-per-phase boundary is the whole design,
and a loop that quietly drops it produces exactly the context bleed it exists
to prevent while still reporting `PHASE RESULT`. A refusal is recoverable; a
silently degraded loop is not.

## What this is not

Orchestrator modes, worktree fleets, reviewer swarms, and "keep coding" loops
are not this. One worker at a time. Never two.

## Preconditions

- An approved plan at `docs/dev/plans/YYYY-MM-DD-<slug>.md` with a numbered
  task tracker, past the review gate in [`../README.md`](../README.md).
- Handoffs at `docs/dev/handoffs/YYYY-MM-DD-<slug>.md`, superseded ones under
  `archive/YYYY-MM/`. One active baton per plan —
  [`../handoffs/README.md`](../handoffs/README.md).
- Artifact priority: user request > handoff > spec > plan.
- Do not invent a plan. Unnamed → the single newest `Status: In progress` plan.
  Two or more in progress → stop and ask.
- Tier 1 work has no plan and does not come here. Build it in the session that
  is already open.

## Roles

| Role | Job |
| --- | --- |
| **Conductor** | Reads `AGENTS.md` **once** at startup. Holds the plan path, next task numbers, last handoff path, deferred list, and the `AGENTS.md` slices already taken. Builds or copies a context pack, spawns **one** fresh worker, runs the accept-gate, then forgets the worker transcript. Writes no product code. |
| **Phase worker** | Implements the packed phase. Verifies what it touched. Runs the MSW invariant audit against acceptance criteria. Updates the plan tracker. Commits. Writes the next baton. Returns `PHASE RESULT`. Does not start the next phase. |

Never reuse a worker session for a later phase.

## What counts as a phase

Resolve in this order:

1. The user named a phase, tranche, or task range.
2. The plan has explicit phases or named groups listing task numbers — one
   group is one phase.
3. Otherwise **one remaining tracker row**.

Do not merge rows because their `Files` overlap. Skip rows the plan marks
terminal (`✅ done`, or a rejected marker the plan defines). A `⛔ blocked` row
is a hard block if a later required row depends on it; otherwise hold it and
take the next independent row.

## Context pack

The conductor pastes this into the spawn prompt.

```
CONTEXT PACK
plan: [path]
spec: [path or none]
phase: [name]
tasks: [numbers]
resume: no | yes
mode: standard | autopilot
acceptance:
- [verbatim tracker wording for those tasks]
files:
- [Files cells + paths named in Resume]
baseline_dirty:
- [paths already dirty at conductor startup; informational, never touch]
verify: [the row's verify command, else the smallest relevant check from
         AGENTS.md "Canonical Commands"]
preflight: [python3 scripts/check_sdd_docs.py preflight <files>, or "unmapped"]
authorities:
- [contract/refines paths preflight returned - the worker must read these]
excerpts:
- [only the spec/plan sentences these tasks require]
agents:
- [only the AGENTS.md slices this phase needs - never the whole file]
prior:
- [HEAD commit hash]
- [in-progress leftovers if resume=yes]
dead_ends:
- [approaches already tried and disproven, if resume=yes or remediation=yes; omit if none]
next_after: [following task numbers and one-line titles only]
handoff_out: docs/dev/handoffs/YYYY-MM-DD-<slug>.md
handoff_archive: [this plan's prior baton -> docs/dev/handoffs/archive/YYYY-MM/<file>, or none]
```

Forbidden in the pack: other phases' bodies, archive notes, the full spec, the
full plan, the full `AGENTS.md`. A pack that grows to "everything, just in
case" is a single-session build with extra steps. `mode:` defaults to
`standard` when omitted.

`files:` is the phase's write and commit allowlist. Before the first spawn the
conductor snapshots `git status --short` into `baseline_dirty:` and carries it
into every rebuilt or copied pack. A path already dirty outside `files:`
belongs to another task or another session: report it, never stage, overwrite,
restore, or include it. If a phase discovers that acceptance requires a path
outside its allowlist, it returns `HARD_BLOCK`; only the conductor may repack
with wider ownership.

### Context-pack sufficiency checklist

Before spawning a phase worker, the conductor must verify the pack against this
checklist to prevent worker stalling, context starvation, or unguided exploration:

- **Authority Sufficiency:** Mapped contracts and refines paths from
  `python3 scripts/check_sdd_docs.py preflight <files>` are included in
  `authorities:`. The worker must not be left to discover governing contracts
  by scanning the repository.
- **File Scope Precision:** `files:` explicitly lists both implementation and
  test targets. No target path is implied or left ambiguous.
- **Deterministic Verification:** `verify:` contains a concrete, bounded test
  or command (e.g. `pytest tests/test_foo.py -k bar` or a specific CLI
  invocation instead of vague instructions or broad whole-repo test suites).
- **No Context Starvation:** `excerpts:` contains the exact API signatures,
  interface types, or contract expectations needed to complete the phase so the
  worker does not need to search files broadly or ask the human.

### AGENTS.md once

The conductor reads `AGENTS.md` at startup and does not reopen it. Each pack's
`agents:` carries only the slices that phase needs:

- The escalation tripwire — always, unless the phase-worker rules below already
  carry it; do not duplicate.
- The canonical command behind the packed `verify:`.
- The repo-map and first-places-to-look entries for the packed `files:`.
- The deployment reminder — only if the phase touches deploy surfaces.

Workers never open `AGENTS.md`. A missing slice is a pack bug: rebuild the pack
with the excerpt rather than sending the worker to the whole file.

### Coverage gate (before spawn)

The plan must already schedule the proof. Super Looper does not invent a test
plan. Before spawning, check the packed `files:` against the tracker and the
plan's **Test plan**: if this phase touches a layer whose proof appears
*neither* in this row's verify command *nor* in any later tracker row, return
`HARD_BLOCK` — the plan is incomplete, and completing it is the plan author's
call, not the worker's.

Read "layer" from this project's own stack: whatever `AGENTS.md` names as its
typecheck, lint, unit, integration, and browser checks. A phase touching UI
that no row ever drives in a browser is the common instance of this gate
firing.

Opt-in checks — GPU, vendor credentials, release smokes, anything the project
marks manual — stay holdable unless the row's verify command names them.

### Copy or rebuild

Copy the prior handoff's `## Next worker prompt` verbatim only if **all** hold:

- No user message since that handoff changed scope.
- `git rev-parse HEAD` equals the handoff's commit (or its WIP hash if
  `resume: yes`).
- The tracker's next required tasks equal the pack's `tasks:`.
- The Next worker prompt actually exists.

Otherwise rebuild from the tracker, spec excerpts, current HEAD, and the
`AGENTS.md` slices already taken.

## Conductor loop

```
state <- {plan, next_tasks, last_handoff, deferred}
while required work remains:
    coverage-gate the packed files; HARD_BLOCK if a layer has no proof row
    verify context-pack sufficiency checklist; HARD_BLOCK if starved or ambiguous
    pack <- copy Next worker prompt if fresh, else rebuild
    mark packed tasks in progress; plan Status = In progress
    remediations <- 0
    max_rem <- owner max_remediations if declared, else 1
    prior_failure <- none
    while true:
        spawn one fresh worker with pack + phase-worker rules
        artifact-gate the PHASE RESULT
        artifact-gate fail | HARD_BLOCK | INCOMPLETE -> report and halt
        out_of_band_verify <- conductor itself runs the packed verify: command
        if out_of_band_verify passes: break
        if out_of_band_verify.signature == prior_failure:
            HARD_BLOCK (stalled: identical verification failure) -> report and halt
        if remediations < max_rem:
            remediations <- remediations + 1
            prior_failure <- out_of_band_verify.signature
            pack <- pack + "remediation: yes" + structured expected/saw + failing output tail
                    + dead_ends (prior failed approaches), with the instruction to fix the
                    failure without widening files: or weakening test assertions
            continue
        HARD_BLOCK (verification failed after remediation) -> report and halt
    gate pass on DONE | SOFT_HOLD -> one status line; last_handoff <- result.handoff
    if auto_advance:
        check can-auto-advance; if HALT -> prompt operator and halt loop
closeout
```

Do not retry a failed phase unless the user says to — except for the automated
remediation attempts above (one by default, or the owner's `max_remediations`),
for a deterministic verification failure.

A failure **signature** is the first failing check plus its normalized error
line (test id and assertion/exception message, with paths, timestamps, and
addresses stripped). Two consecutive identical signatures mean the remediation
changed nothing that matters, so the loop halts as stalled rather than spending
the remaining budget.

### Owner-declared ceilings and run limits

Long autonomous runs (e.g. overnight or batch execution) can declare explicit
ceilings to prevent runaway retries or unplanned scope. In keeping with
*No unauthoritative limits* ([`../principles.md`](../principles.md)), **the conductor
never invents a default limit**; ceilings apply only when explicitly declared by
the owner in the prompt, the plan header, or project policy:

- `max_phases: N` — Halt after completing $N$ phases.
- `max_remediations: M` — Override the single-remediation default per phase ($M \ge 0$).
- `halt_at_task: K` — Halt once task $K$ is verified and committed.

When an owner ceiling is reached:
1. Conductor halts the loop without spawning the next worker.
2. Status is reported as `SOFT_HOLD (owner ceiling reached: <ceiling>)`.
3. The baton written by the last completed phase remains active under `docs/dev/handoffs/`,
   ready for the next session to resume cleanly.

### Auto-advance mode

When auto-advance is enabled (e.g. via conductor configuration or user prompt "run autonomous" / "auto-advance"), the conductor executes consecutive phases without pausing for human interaction between successful steps, while guaranteeing deterministic stops upon unexpected anomalies or risk boundaries.

To decide safely whether to spawn the next worker immediately, the conductor evaluates the completed phase using Layer 2 CLI validation:

```bash
python3 scripts/check_sdd_docs.py can-auto-advance [--plan <path>] [--commit <hash>] [--handoff <path>]
```

`can-auto-advance` enforces six non-negotiable safety conditions:
1. **Clean Worktree:** No uncommitted or dirty files outside git.
2. **Phase Completion Status:** The phase worker baton explicitly reports `PHASE RESULT: PASS`, `DONE`, or `SOFT_HOLD`.
3. **Actionable Verification:** A concrete, non-vague test command was provided in `Verify:` (e.g., rejecting placeholder tokens like `todo`, `none`, or `manual`).
4. **Clean Escalation Tripwires:** `Escalation Tripwires:` is declared `NONE`.
5. **Contract Safety:** Changes in the phase commit do not violate mapped contract domains or alter Tier 3 durable contract authorities in `docs/dev/contracts.json` without explicit approval.
6. **SDD Doc Validation:** Repository documentation integrity and status rules pass (`validate` returns code 0).

**Progression Logic:**
- If all checks pass (`AUTO_ADVANCE: OK`, exit code 0): The conductor packs the next remaining tracker phase and spawns the next worker immediately.
- If any check fails (`HALT: <reason>`, exit code 1): Automated progression halts immediately. The conductor prints the blocker reason and prompts the human operator.

### Autopilot mode

Triggered by the Handhold `autopilot` shortcut or a user prompt requesting an
`autopilot` / unattended run. Autopilot automatically enables
`auto_advance: on` and sets `mode: autopilot` in every `CONTEXT PACK`.

Autopilot **never crosses the `┃` release boundary** — no push, PR, merge,
deploy, or archive.

#### 3-Tier Decision Policy (`mode: autopilot`)

1. **Two-Way Door (Reversible):** Minor UX/copy/defaults, internal helper
   layout, non-contract naming, or implementation choices confined to `files:`.
   The worker picks the recommended / idiomatic / lowest-blast-radius option
   (Ponytail ladder), implements and verifies normally, appends a `PENDING` row
   to the plan's `## Decision Ledger` table (`| ID | Task | Commit | Decision /
   Ambiguity | Choice Taken | Alternatives | Reversibility | Status |`), and
   records the IDs in `Decisions:`.
2. **One-Way Door (Irreversible / Tripwire):** Escalation tripwire fired,
   auth/tenancy/storage-of-record, Tier 3 contract authority change, missing
   credentials, destructive external side effect, or verification failure after
   remediation. The worker does **not** guess; it applies the **Ratchet
   clean-park rule** (reverts unverified edits to product `files:` so the
   worktree stays clean on the last green commit, marks the tracker row
   `⛔ blocked`, appends a `BLOCKED` row to `## Decision Ledger`, commits only
   the SDD artifacts as `chore(sdd): park blocked task <N>`, and returns
   `HARD_BLOCK`).
3. **Holdable:** Opt-in/vendor skips or out-of-scope follow-ups — recorded in
   `deferred:` and returns `SOFT_HOLD`.

#### Sideways Pivot eligibility (Conductor, `mode: autopilot` only)

- After a clean `HARD_BLOCK` park (verified clean worktree and `accept-gate`
  pass on the parked SDD commit), inspect remaining `☐ todo` rows in tracker
  order.
- A row is pivot-eligible iff **(a)** it does not declare a dependency on any
  `⛔ blocked` row, and **(b)** none of its `Files` paths overlap any
  `⛔ blocked` row's `Files`.
- If an eligible row exists, pack and spawn it; otherwise halt and emit the
  Morning Brief.
- **Never pivot** if the worktree is dirty or `accept-gate` failed.

#### Unattended Browser / UI Verification priority (`mode: autopilot` touching UI)

1. Headless CLI runner (e.g. `npx playwright test`) if configured.
2. Harness browser tool / browser MCP to verify rendered state, console errors,
   and key flows, recording evidence in the verification log and handoff.
3. If no browser tool is available in the harness, do not stall — log a
   `PENDING` visual-verification row in `## Decision Ledger` and continue.

### Accept-gate

Check the artifacts, then verify the proof independently. A worker's own log
is a claim, not proof. The conductor runs the single-command mechanical check:

```
python3 scripts/check_sdd_docs.py accept-gate \
  --plan <plan> --commit <hash> --handoff <handoff> \
  --tasks <tasks> --status <STATUS> --files <files...> \
  [--archived-handoff <prior>]
```

and re-runs only the packed `verify:` command, keeping only its exit code and,
on failure, the output tail — never the worker transcript:

1. `PHASE RESULT` is present and well-formed.
2. The claimed commit exists (`accept-gate` checks `git rev-parse --verify`).
3. The handoff exists under `docs/dev/handoffs/`, names that commit, and the
   packed `handoff_archive:` baton is no longer in the active folder
   (`accept-gate`).
4. Tracker rows for `tasks:` match the claim (`✅` / `⛔` / `▶` for
   `INCOMPLETE`) (`accept-gate`).
5. **Out-of-band conductor verification.** On `DONE` or `SOFT_HOLD`: the
   plan's verification log has a PASS line for the packed `verify:` command
   (`accept-gate`), and the conductor itself runs that command against the
   claimed commit and gets exit code 0. The worker's reported result is advisory.
6. The commit's changed paths
   (`git diff-tree --no-commit-id --name-only -r <hash>`) are all in `files:`,
   except the plan, `handoff_out`, and `handoff_archive:`, which are required
   workflow artifacts (`accept-gate`). Any other path fails the gate even if it
   was already dirty at startup.
7. On `DONE` or `SOFT_HOLD`: no unexplained uncommitted changes to packed
   `files:` (`accept-gate`). Dirt outside `files:` is another session's state —
   reported, not fatal. WIP dirt is allowed only with `INCOMPLETE` plus a WIP
   commit.

Any miss is treated as `INCOMPLETE`. Do not start the next phase.

### Baton telemetry and loop auditing

Phase workers emit standardized failure and execution telemetry in their `PHASE RESULT` baton:

- `Tasks: [...]` — Array of tracker tasks addressed in this phase.
- `Verify: <concrete command>` — The exact bounded verification command executed by the worker.
- `MSW Audit: <details or PASS>` — Confirmation that unneeded code or extra claims were pruned per the MSW invariant audit.
- `Escalation Tripwires: NONE | FIRED: <trigger>` — Explicit declaration of whether any architectural escalation trigger was encountered.
- `Decisions: NONE | D1, D2` — Decision Ledger IDs logged during the phase (or `NONE`).
- Optional `Telemetry: ToolCalls: <N> | Starvation: NONE | <note>` — Execution metrics including tool invocation count, search loop indicators, or missing context notes.

In conversational responses and subagent batons, the worker reports:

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

These telemetry fields provide the conductor and audit tooling (`check_sdd_docs.py audit-loop`) with structured visibility to diagnose bottlenecks and prevent compounding failures:
- **Detect Context Starvation:** If a worker logs high tool call counts spent on broad repository searches or notes missing context in `Telemetry:`, the conductor identifies that the context pack was starved (e.g., omitted API signatures, unmapped authority contracts, or vague acceptance criteria). The conductor corrects the pack before spawning subsequent workers.
- **Isolate Escalations Immediately:** When `Escalation Tripwires: FIRED: <trigger>` appears, the conductor immediately halts the loop and surfaces the architectural decision to the operator without requiring human inspection of extensive worker transcripts.
- **Audit Verification Integrity:** The conductor checks `Verify:` to ensure the worker executed a concrete, bounded command matching the plan before running its out-of-band verification.

## Phase-worker rules

Canonical standalone copy: [`phase-worker.md`](phase-worker.md). Append to every
spawn prompt (or instruct the worker to read `docs/dev/workflows/phase-worker.md`).
Never copy-paste these static rules into `## Next worker prompt` inside handoff
files — handoff files store only the dynamic `CONTEXT PACK` plus a one-line
pointer to `docs/dev/workflows/phase-worker.md` so workers do not burn output
tokens regenerating 80 lines of boilerplate on every phase.

```
You are the Super Looper phase worker. The CONTEXT PACK is the contract.

MSW: the contract is this pack's acceptance plus the smallest proof it is met.
A claim is work only if deleting it leaves that contract unmet or unproven.
Halt when proven.

Ponytail: once you understand the packed files, stop at the first rung that
holds - skip it; reuse what is in the repo; standard library; native platform
feature; a dependency already installed; one line; then minimum new code. Never
strip trust-boundary validation, data-loss handling, security, accessibility,
or anything the pack requires. Non-trivial logic leaves one runnable check.

You MAY open:
- the plan file, to update the tracker, Decision Ledger, deferred items, and verification log
- files: paths
- authorities: paths (read before editing mapped code)
- the handoff you write
- a spec section already named in excerpts:, if the excerpt is not enough

Do not open AGENTS.md (its slices are in agents:), docs/dev/README.md, this
workflow, archive notes, or other phases' bodies.

Escalation tripwire - return HARD_BLOCK, write no workaround and no new spec,
if any of these hold:
- the root cause sits in a different subsystem than the symptom
- the fix changes a contract other code depends on (API shape, DB schema,
  storage layout, file format)
- the honest fix and the quick fix diverge
- it touches tenancy, auth, or the storage system of record
- how to roll it back is not obvious
Report the root cause, which trigger fired, and the three options - spec+plan /
labeled stopgap / patch anyway - then stop.

- Product, scope, and contract decisions are hard blocks, never holdable.
- Holdable: opt-in/vendor/credentialed skips, parked evidence, follow-ups
  outside acceptance, discoveries belonging to a later task.
- Preflight: read every authorities: path. Re-run preflight if you add a mapped
  path.
- Verify only the packed verify: command.
- files: is your write and commit allowlist. Inspect `git status --short`
  before editing; treat baseline_dirty: and everything outside files: as
  another task's work. Do not edit, stage, restore, or commit it.
- Never `git add .`, `git add -A`, `git commit -a`, or `git stash`. Stage
  explicit paths only. Before committing, inspect
  `git diff --cached --name-only`; any path outside files:, the plan,
  handoff_out, and handoff_archive: is a HARD_BLOCK.
- After committing, inspect `git diff-tree --no-commit-id --name-only -r HEAD`
  and apply the same test. Do not amend or repair without user direction.
- If acceptance requires an unlisted path, do not edit it. Return HARD_BLOCK so
  the conductor can repack ownership explicitly.
- Remediation: if the pack says remediation: yes, fix only the attached
  expected vs saw verification failure without repeating any listed dead_ends:.
  Do not widen files:. Never weaken, delete, or skip (skip/xfail) existing or
  contract test assertions to get green - if the test itself is wrong, return
  HARD_BLOCK. Commit the fix as fix(scope): resolve verification failure.
- MSW invariant audit: before committing and writing the baton, audit the git
  diff and verification output against the pack's acceptance criteria:
  - Is any required behavior still unmet or unproven? Remediate within files:
    or return HARD_BLOCK if out of phase scope.
  - Was any work added whose deletion would NOT leave acceptance unmet or
    unproven? Delete it. Do not polish, refactor, or optimize unprompted.
- Stopping mid-phase: WIP-commit, write a handoff whose Next worker prompt is
  THIS phase with resume: yes, return INCOMPLETE or HARD_BLOCK. The next worker
  continues; it does not restart.
- Phase proven: one commit, this phase only, feat|fix|test|docs|chore(scope):
  summary. Super Looper authorizes that commit. No push. No squash.
- Write handoff_out to docs/dev/handoffs/YYYY-MM-DD-<slug>.md, and `git mv` the
  packed handoff_archive: baton into docs/dev/handoffs/archive/YYYY-MM/ in the
  same commit - one active baton per plan. Run
  `python3 scripts/check_sdd_docs.py validate` after SDD edits.
- Do not start the next phase. Do not archive. Do not set the spec Shipped or
  the plan Done.

Return exactly:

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

## The handoff is the next prompt

Written from [`../handoffs/_TEMPLATE.md`](../handoffs/_TEMPLATE.md), with one
addition that makes the loop resumable across sessions and harnesses without
duplicating static boilerplate:

```
## Next worker prompt
Read `docs/dev/workflows/phase-worker.md` and execute this CONTEXT PACK:
[the CONTEXT PACK for the next spawn — never the static phase-worker rules]
```

Unfinished phase → that prompt is **this** phase with `resume: yes`. Finished →
the next single phase. Nothing required left → `next: PLAN_COMPLETE`.

This is why a dead session costs nothing: the baton in the repo already holds
the exact prompt the next conductor would have built.

## Commits and verification

- One commit per proven phase — not one at the end of the plan.
- A WIP commit only when stopping mid-phase. Never squash.
- In-phase, the worker runs only the packed `verify:` command. The full
  [`verify.md`](verify.md) loop runs when a row says so, or at handhold Track A
  step 7 once the loop halts.
- The conductor runs the accept-gate, which includes one out-of-band run of
  the packed `verify:` command per phase (and one more after a remediation).
  It runs nothing else from the phase.

## Blocks

**Hard — stop the loop:** a tripwire; any product, scope, or contract decision;
credentials the worker cannot obtain; a failed verify; a failed accept-gate; a
dependent blocked row.

On a hard block: the worker writes its handoff (`resume: yes` if the same phase
continues), the conductor sets the plan `Status: Blocked`, reports the decision
in one or two sentences, and waits. Offer only the three escalation choices in
[`../README.md`](../README.md) — spec+plan, labeled stopgap, patch anyway — or
options the spec already lists. Never invent product options.

**Holdable — record and continue:** opt-in or vendor skips, follow-ups outside
acceptance, parked evidence, discoveries belonging to a later task.

If only holdable items remain, close out with them listed.

## Closeout

Super Looper does **not** archive, and does not set the plan `Done` or the spec
`Shipped` — those statuses require the documents to be in `archive/`, and
archiving is the owner's call.

1. Final handoff with leftovers and `next: PLAN_COMPLETE`, archiving the prior
   baton as usual.
2. Leave the plan `Status: In progress`.
3. Halt and report: phases run, commits, leftovers.
4. Hand control back to [`handhold.md`](handhold.md) at Track A step 7 (full
   verify). Push, deploy, and archive are its steps, not this workflow's.

### Morning Brief closeout (`mode: autopilot`)

When `mode: autopilot` completes all phases or no unblocked rows remain, emit a
**Morning Brief**:

1. Summary of phases completed, commits landed, and any blocked or skipped rows.
2. Numbered table or list of all `PENDING` and `BLOCKED` `## Decision Ledger`
   rows with their commit hashes.
3. Verification and browser/UI evidence summary.
4. Hand control to [`handhold.md`](handhold.md) at Track A step **6.5
   (`ratify`)** when any `PENDING` or `BLOCKED` rows exist (or `autopilot`
   ran), otherwise step 7 (`verify`). Note that
   `python3 scripts/check_sdd_docs.py validate` blocks marking the plan `Done`
   or archiving until all `## Decision Ledger` rows are `RATIFIED` or `REVISED`.

> **Project extension:** if `docs/dev/project/workflows/super-looper.md` exists, read it after this file. It adds project facts and never overrides this file.
