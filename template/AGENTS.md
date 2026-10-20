# {{PROJECT_NAME}} — Agent Working Guide

Default instruction layer for every AI coding agent and every human in this
repo. It is loaded constantly, so it holds only what is needed constantly:
facts about this project, and the two rules that decide when to stop.

Everything else is one hop away and listed at the bottom.

## Repo Map

<!-- Fill in: the directories an agent must know about and where they run. -->

- `{{MAIN_SOURCE_DIR}}`: {{what lives here}}
- `{{TESTS_DIR}}`: tests
- `docs/`: specs, plans, handoffs

## First Places To Look

<!-- Fill in: 3-6 entry points for real-time / state / UI / API behavior. -->

## Canonical Commands

<!-- Fill in from this project's actual stack. -->

- Session state: `python scripts/check_sdd_docs.py status`
- Dev server: `<command>`
- Tests: `<command>`
- Lint / typecheck: `<command>`

## Search Boundaries

Avoid spending context on generated or third-party directories unless the task
directly targets them:

<!-- Fill in: node_modules/, .venv/, dist/, build/, logs/, output/, scratch/ … -->

## Working Rules

- Prefer targeted reads over broad scans. Use `rg` and exact file paths.
- Keep output concise. Summarize logs; do not paste raw command output.
- For UI flow changes, prefer browser verification over reasoning alone.
- Run the smallest relevant check first; broaden only when a change crosses
  component boundaries.

<!-- ui:start -->
## Interface Work

Before editing, adding, restyling, or reviewing any UI surface, token, or CSS file:

1. Read [`docs/dev/design-system/fundamentals/README.md`](docs/dev/design-system/fundamentals/README.md) — universal UI/UX principles (visual hierarchy, spacing rhythm, type scale, interaction/focus states, touch targets, motion, cognitive load, WCAG detail) and the curated reference library.
2. If the work is a transition, loader, or agent-status treatment, also read [`docs/dev/design-system/motion/README.md`](docs/dev/design-system/motion/README.md). Prefer a transitions.dev CSS recipe; reach for a libraries.dev package only when CSS cannot honestly do the effect.
3. If the project defines a governing schema or token set, project-specific contracts outrank universal principles.
4. For ease-of-use or accessibility reviews, apply the `gui-ux-expert` and `accessibility-cognition-auditor` review lenses in `docs/dev/reviewers/`.
<!-- ui:end -->

## Spec-Driven Development

The process — spec → plan → build → verify → handoff — the review lenses, and
the workflow instructions live in [`docs/dev/`](docs/dev/README.md). That is the
single source of truth for **every** harness. Each harness carries a pointer
only; never duplicate process text into a harness directory.

Start any planning, review, or verification task by reading
`docs/dev/README.md`. Not every change needs a spec — `docs/dev/README.md`
defines the three tiers and which one applies.

### Contract Preflight

Before diagnosing, planning, or editing a subsystem:

1. Identify the likely code paths.
2. Run `python scripts/check_sdd_docs.py preflight <path> [<path> …]`.
3. Read every returned `contract` and `refines` authority in repository order.
4. Reconcile the current code with those contracts before proposing an edit.
5. If the change alters a mapped contract, update or refine the existing
   authority; do not create an overlapping spec.

This applies to every harness. Some enforce it before the edit, the rest at
commit time — the requirement is identical either way.

### Escalation Tripwire

A task that arrived as "just fix this" can turn out to need SDD. This usually
surfaces mid-testing, once the real cause is understood. **Stop before writing
the workaround** if any of these hold:

- The root cause sits in a different subsystem than the reported symptom.
- The fix changes a contract other code depends on — REST/WS message shape, DB
  schema, storage layout, file formats.
- The honest fix and the quick fix diverge: you are about to write something
  that would later have to be undone.
- It touches tenancy, auth, or the connected storage system of record.
- How to roll it back is not obvious.

None of these are about size. A one-line change to a WS payload trips the
tripwire; a hundred-line change inside one component does not.

When one fires, do not finish the patch and do not silently start a spec.
Report to the user in a few lines — the root cause, which trigger fired, and
the choice between spec+plan, a labeled stopgap, or patching anyway — then
wait. Procedure and the stopgap label are in
[`docs/dev/README.md`](docs/dev/README.md#escalation--when-a-fix-becomes-a-feature).

## Handhold Block

End every response that touches code, docs, tests, or git with the five-line
**Handhold** block defined in
[`docs/dev/workflows/handhold.md`](docs/dev/workflows/handhold.md). Read that
file before the first such response in a session; do not reconstruct the block
from memory.

It states where the user is in Track A (feature) or Track B (bug), the single
next action with its literal command, the step after, whether input is needed
or what is being monitored, and a worktree verdict. It also defines the
one-key replies (`d`, `dd`, `p`) the user can send instead of retyping the
next step: `d` does it, `dd` keeps going until input, spend, or a machine-
leaving step, and `p` parks the current task. **Input** states who is waiting:
`needed` means the agent waits for the user to trigger **Do next** or act;
`not needed` means the agent is monitoring a process whose result arrives on
its own. Offer `d` only in the former case and only when it can trigger the
action mechanically.
That is what tells the user when to spec, plan, verify, commit, push, deploy,
and archive — and whether starting a second task now is safe. Read the real
state first (`python scripts/check_sdd_docs.py status`, `git status --short`,
`git log --oneline -3`, `git stash list`).

## Building an Approved Plan

When a plan in `docs/dev/plans/` is approved and the job is to build it, do not
implement the whole tracker in one session. Read
[`docs/dev/workflows/super-looper.md`](docs/dev/workflows/super-looper.md) and
follow it: the session holding the conversation becomes the conductor, and each
phase is implemented by one **fresh** worker session that receives a context
pack — that phase's acceptance, files, verify command, and nothing else. One
commit per proven phase; the loop halts on a hard block. Handhold Track A steps
4–6 belong to that loop; steps 7–10 come back here.

If this harness cannot spawn a fresh worker session, say so and stop — do not
run the phases in one session and call it the same workflow.

## Deployment Reminder

<!-- Fill in only if this project deploys somewhere: local edits never deploy
     themselves; name the command (e.g. flyctl deploy) so agents ask after
     significant changes. -->

## Resuming Work

Run `python scripts/check_sdd_docs.py status`. It prints the active plans and
their tracker progress, the newest handoff notes, and the uncommitted surface.
Read the newest handoff before code, then the spec and plan it references.

Plan trackers are the source of truth for progress — update them as status
changes. If work stops mid-flight, write a handoff from
`docs/dev/handoffs/_TEMPLATE.md`.

Artifact priority when they disagree: current user request > handoff > spec >
plan > brainstorm notes. Never let an old plan override a newer user request.

## One Hop Away

| Read when | File |
| --- | --- |
| Planning, building, reviewing, or deciding whether to build at all | [`docs/dev/principles.md`](docs/dev/principles.md) |
| Running the process end to end | [`docs/dev/README.md`](docs/dev/README.md) |
| Doing a specific task | [`docs/dev/workflows/`](docs/dev/workflows/) |
| Building an approved plan | [`docs/dev/workflows/super-looper.md`](docs/dev/workflows/super-looper.md) |
| Reviewing anything | [`docs/dev/reviewers/`](docs/dev/reviewers/) |
| Wiring or questioning a tool's automation | [`docs/dev/harnesses/README.md`](docs/dev/harnesses/README.md) |

<!-- ui:start -->
For interface work, see **Interface Work** above: the design fundamentals in
[`docs/dev/design-system/fundamentals/`](docs/dev/design-system/fundamentals/README.md)
and the motion catalog in [`docs/dev/design-system/motion/`](docs/dev/design-system/motion/README.md).
<!-- ui:end -->
