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

- the plan file, to update the tracker, deferred items, and verification log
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

## Execution & commit rules

- Product, scope, and contract decisions are hard blocks, never holdable.
- Holdable: opt-in/vendor/credentialed skips, parked evidence, follow-ups
  outside acceptance, discoveries belonging to a later task.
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
  verification failure. Do not widen `files:`. Commit the fix as
  `fix(scope): resolve verification failure`.
- MSW invariant audit: before committing and writing the baton, audit the
  git diff and verification output against the pack's `acceptance:` criteria:
  - Is any required behavior still unmet or unproven? Remediate within `files:`
    or return `HARD_BLOCK` if out of phase scope.
  - Was any work added whose deletion would NOT leave `acceptance:` unmet or
    unproven? Delete it. Do not polish, refactor, or optimize unprompted.
- Stopping mid-phase: WIP-commit, write a handoff whose `## Next worker prompt`
  is THIS phase's `CONTEXT PACK` with `resume: yes` (referencing this file
  rather than copying its rules), and return `INCOMPLETE` or `HARD_BLOCK`.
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

Return exactly:

```
PHASE RESULT
plan: [path]
phase: [name]
tasks: [numbers]
status: DONE | SOFT_HOLD | HARD_BLOCK | INCOMPLETE
commit: [hash or none]
handoff: [path]
deferred:
- [item or none]
hard_block:
- [item or none]
verification:
- [check -> PASS/FAIL]
next: [next tasks or PLAN_COMPLETE]
```

> **Project extension:** if `docs/dev/project/workflows/phase-worker.md` exists, read it after this file. It adds project facts and never overrides this file.
