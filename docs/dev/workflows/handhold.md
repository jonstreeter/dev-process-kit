# Workflow: handhold

> **Harness-neutral workflow.** Ends every response with a short **Handhold**
> block telling the user where they are in the feature/bug lifecycle and the
> single next thing to do — including when to owner live-test, commit, push,
> deploy, archive, and when to **close this session**. Every harness activates
> it the same way: `AGENTS.md` carries the always-on instruction and each
> adapter points back here.

## Why this exists

The process in [`../README.md`](../README.md) is complete but it is a map, not a
compass. A person mid-task does not need the whole flow restated; they need the
one next move. Without that, two failures repeat: work sits uncommitted for days
because no moment ever felt like the right one, and a second task starts on top
of an unfinished first until neither can be untangled.

The block is the compass. It is small on purpose — five lines, one action.

## The block

Append at the very end of the response, after everything else:

```
---
🧭 **Handhold**
- **You are here:** <track> · step <n>/<total> — <one-phrase task name>
- **Do next:** <one concrete action; exact command if there is one; append "— reply `d`" only when Input is `needed — reply d to …`>
- **After that:** <the following step, one line>
- **Input:** <needed — exact owner input | not needed — monitoring <what>>
- **Worktree:** <clean | N files: areas> — <keep going | commit now | park it first>
```

Rules:

- Append it to every response that touches code, docs, tests, or git. Not to
  pure question-answering.
- Exactly one **Do next**. Never a menu. If two things are genuinely equal, pick
  one and say why in six words.
- Give the literal command when one exists, not a description of it.
- Five lines. Anything longer belongs in the body of the response.
- **Input** is mandatory. It answers one question: *is progress waiting on the
  owner, or on something this session is already watching?* Never write
  “mechanical”.
  - `needed — <exact input>` — progress is blocked on the owner. Name it (push
    or park, live-test pass/fail, close this session, `reply d to <Do next>`).
    Make **Do next** request that same input. Omit “reply `d`” unless the input
    *is* `reply d to …`.
  - `not needed — monitoring <what>` — a background session, job, or wait is
    in flight; this session will continue when it finishes. Name what is being
    watched. Do not ask for input. Do not offer `d`.
- Never present a step as done that has not been verified. If the checks were
  not run, the next step is running them.
- Never send the owner to live-test until **coder verify is green**. Coder-green
  is not owner-visible: do not write “reload the app” / “try it” / “the fix is
  done” as **Do next** until the owner live-test step, and never against a
  checkout that does not contain the change. See [Owner live-test](#owner-live-test).
- Read the real state before writing it (see [Reading the current
  state](#reading-the-current-state)); never infer it from the conversation.

## Shortcuts

The person driving should not have to retype the next step. Three one-key
replies:

| Reply | Means |
|---|---|
| `d` | Do the **Do next** exactly as written, then show a fresh block. |
| `dd` | Keep doing next steps without asking again — stop at the first **Input** that is not `reply d to …`, or at spend / leave-machine (push, deploy, anything destructive). |
| `p` | **Park** the current task at its next commit point, switch to the default branch, then [Session end](#session-end) — do not ask for the next task. |

`d` is for **do**, not `n` — `n` reads as "no". Never offer `n`/`nn` in the
block.

An exact `d`, `dd`, or `p` binds only to the **immediately preceding Handhold
block in this conversation**. Never recover a shortcut target from an older
block, memory, or another session. If there is no immediately preceding block,
re-read the repository state and restate the verified next action; do nothing
consequential. `d`/`dd` runs **Do next** only when **Input** is
`needed — reply d to …`. Any other `needed` is not a shortcut — restate the
required input. If **Input** is `not needed — monitoring …`, do nothing; wait
for that work.

`d` is a command, not a conversation: run it, report the result in a line or
two, re-emit the block. If the **Do next** turns out to be wrong once you look
at the real state, say so in one sentence and do the correct step instead —
never do the wrong one literally.

## Track A — new feature

Tier comes first: [`../README.md`](../README.md#three-tiers--most-work-is-not-tier-3)
decides whether steps 2–3 apply at all. Tier 1 work starts at step 4.

| # | Step | Done when | Then |
|---|------|-----------|------|
| 1 | Frame it | You can state the outcome and how you would prove it | → 2 |
| 2 | Spec (tier 3) | `docs/dev/specs/YYYY-MM-DD-<slug>-design.md`, reviewed per `review-prd` | → 3 |
| 3 | Plan (tier 2+) | `docs/dev/plans/YYYY-MM-DD-<slug>.md` with a numbered tracker; review gate passed | **commit the spec+plan** → 4 |
| 4 | Build one slice | One tracker task compiles and does something visible. With an approved plan, [`super-looper.md`](super-looper.md) runs 4–6 | → 5 |
| 5 | Verify the slice | Smallest relevant check green (`workflows/verify.md`) | → 6 |
| 6 | Commit the slice | `feat(<area>): …`; tick the task in the plan tracker | more tasks? → 4, else → 7 |
| 7 | Full verify | The complete `workflows/verify.md` loop | → 8 |
| 8 | Owner live-test | Owner has confirmed the user-visible change on the checkout that contains it (skip when nothing is observable in the running app; say so) | → 9 |
| 9 | Push | `git push` | → 10, or [Session end](#session-end) if parked |
| 10 | Deploy | Only if this project deploys and the change ships — **ask the user first** (see the Deployment Reminder in `AGENTS.md`) | → 11 |
| 11 | Archive | Spec `Status: Shipped`, plan `Status: Done`, both moved to `archive/`, handoff archived, scratch files deleted, `python scripts/check_sdd_docs.py validate` green | [Session end](#session-end) |

When skipping 2–3, say out loud that you are skipping and which tier you judged
it to be. A silent skip is how tier 3 work gets built as a patch.

### Super Looper owns steps 4–6

When an approved numbered plan exists, **this session does not implement steps
4–6 itself.** Start [`super-looper.md`](super-looper.md) and wait: it is the
build loop — one fresh worker per phase, one commit per proven phase, halt on a
hard block. Handhold stays the navigator; it does not become the builder.

Start it **in this turn**, without waiting for `d`, when any of these hold:

- The spec and plan were just committed and the request was to build, not to
  stop at the plan.
- The user replied `d` or `dd` and **Do next** is Super Looper.
- The user asked to build, implement, continue, or resume the plan, and step 3
  is done.
- Session start finds exactly one `Status: In progress` plan with tracker rows
  left and the user asked to continue that work.

Write the **Do next** as "read `docs/dev/workflows/super-looper.md` and follow
it", never as a slash command: a command name that exists in one harness and
not the next tells the user to run something that is not there.

Do **not** start it for tier 1 or tier 2 work with no plan (build that slice
here), during steps 1–3, for Track B, once it has already halted (steps 7–11
are yours), when two plans are `In progress`, when `git status --short` shows
dirt overlapping the plan's next `Files`, or when a conductor is already
running for that plan. Where the harness cannot spawn a fresh worker session,
Super Looper refuses — say so rather than building the phases here.

When it returns:

| Result | Handhold step |
| --- | --- |
| `PLAN_COMPLETE` | → 7 Full verify, then 8 Owner live-test |
| `HARD_BLOCK` / `INCOMPLETE` | stop; **Do next** is the decision it reported, **Input: needed** |
| still looping | do not steal the loop; one status line, **Input: not needed — monitoring Super Looper** |

## Track B — bug fix

| # | Step | Done when | Then |
|---|------|-----------|------|
| 1 | Reproduce | You have made it fail on demand, or have the exact error/log | → 2 |
| 2 | Root cause | You can name the file and line and explain *why*, not just where | → 3 |
| 3 | Tripwire check | Run the escalation tripwire in `AGENTS.md`. If one fires: stop, report, wait for the user's call | → 4, or switch to Track A |
| 4 | Fix at the root | Fix the shared function once; check its other callers | → 5 |
| 5 | Regression test | A test that fails before the fix and passes after | → 6 |
| 6 | Verify | Smallest relevant check green — **coder** is confident | → 7 |
| 7 | Owner live-test | Owner has confirmed the symptom is gone on the checkout that contains the fix (skip when nothing is observable in the running app; say so) | → 8 |
| 8 | Commit | `fix(<area>): <symptom>` — one bug per commit | → 9 |
| 9 | Push, then deploy if it ships | Same rule as Track A step 10 — ask first | → 10, or [Session end](#session-end) if parked |
| 10 | Close out | Debug scaffolding reverted, scratch files deleted | [Session end](#session-end) |

Debug-only edits — extra logging, probes, temporary asserts — are not part of
the fix. Revert them before step 8 or the worktree stops being trustworthy.

## Owner live-test

Coder verify (Track A step 7 / Track B step 6) proves the change in *this*
session's tree. It does not prove it in the app the owner already has running.

The owner's usual start command boots **that checkout**, not “whatever branch
the agent is on”. A Studio / dev server started from the primary clone
(often the default branch) will not show a `fix/` / `feat/` worktree.

**Do next** at this step is the owner's live check, not `d`. Set **Input** to
`needed — owner live-test pass or fail`.

Write all three, in the **Do next** line (details can sit in the body if the
line would overflow):

1. The branch and checkout path that contain the change.
2. How to boot *that* tree: stop the running primary stack first if it holds
   the same ports, then run this tree's start command. If this session *is*
   the primary checkout and HEAD already has the change, say to restart the
   dev server so the running process picks it up.
3. The one action that would prove the symptom is gone.

Never:

- Treat an app started from a different checkout as the test.
- Say the bug/feature is done, or ask the owner to “reload and try”, while
  HEAD of their running checkout does not contain the change.
- Ask for owner live-test before coder verify is green.
- Skip this step for a user-visible app change. Skip only when the change
  cannot be seen there (docs, CI, scripts); say that in **You are here**.

Pass → next numbered step. Fail → stay on this track; the next step is
diagnosis, not push.

## Session end

Once this task is **pushed or parked**, this session is finished. Old chat is
contamination for the next fix or feature.

**Do next:** Close this session. Open a new session for any new task.

- **Input:** `needed — close this session`. Omit “reply `d`” — the owner
  closes the session; the agent cannot.
- Do not ask what to work on next. Do not offer a new `fix/` / `feat/`
  branch. Do not start the next task here, even if the owner names it in the
  same turn as `p` or after close-out — tell them to paste that request into
  a **new** session.
- After `p`, switch to the default branch (worktree clean) and emit the
  block above. Do not `git switch -c fix/<next-thing>`.

Unfinished work in this session is different: [Starting a second task while
one is open](#starting-a-second-task-while-one-is-open) still applies until
the current task is pushed or parked.

## Starting a second task while one is open

If the current task is already pushed or parked, do not start a second task
here — [Session end](#session-end).

Otherwise ask three questions, in order:

1. **Is the current work committed?** If yes → the bytes are safe, but do not
   start the next task in this session once this one is pushed or parked.
2. **Do the two tasks touch the same files?** Run `git status --short` and
   compare against the files the new task will touch.
    - **Overlap** → do not start. Finish the current slice to its next commit
      point (Track A step 6 / Track B step 8), then switch. Interleaved edits to
      one file cannot be untangled later.
   - **No overlap** → safe, but checkpoint first.
3. **Is the current work green?**
   - **Green** → commit it now, even mid-plan. A green slice is always worth a
     commit; that is the checkpoint.
   - **Broken / mid-edit** → finish the slice (preferred, usually minutes) or
     `git stash push -u -m "<what it was>"`. Write the message; an unlabelled
     stash is a lost afternoon.

Genuinely parallel long-running work — two multi-day features at once — belongs
in a separate `git worktree`, not a stash. That is the only case that justifies
one.

If more than one agent session is open on the same directory, say so in the
block and scope edits to non-overlapping files.

## Keeping the worktree clean

- **Commit small and often.** A commit is a save point, not a milestone. Green
  checks plus a coherent change is enough reason.
- **One concern per commit.** Feature code, drive-by formatting, and a doc
  rewrite are three commits.
- **Never bypass the gates.** No `--no-verify`, no `SKIP=`. A failing hook is a
  real finding. (Conformance item 4 in `docs/dev/harnesses/README.md`.)
- **Temp files stay out of the repo.** Dumps, one-off scripts, downloaded
  fixtures.
- **A long-lived dirty worktree is a warning sign, not a state.** If
  `git status` has been noisy for days, the fix is to commit or revert in
  batches, not to work around it.
- **Before switching tasks, `git status --short` should be empty** or hold only
  the one thing being worked on.

## Reading the current state

```
python scripts/check_sdd_docs.py status
git status --short
git log --oneline -3
git stash list
```

`status` gives the process position — active plans, tracker progress, newest
handoff. The git commands give the worktree verdict. Fill the block from those,
not from memory of the conversation.
