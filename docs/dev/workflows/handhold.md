# Workflow: handhold

> **Harness-neutral workflow.** Ends every response with a short **Handhold**
> block telling the user where they are in the feature/bug lifecycle and the
> single next thing to do — including when to commit, push, park, deploy,
> archive, and whether it is safe to start a second task. The user replies `d`
> to do the recommended next step, or an action keyword (`commit`, `push`,
> `PR`, `ship`, `deploy`, `park`) when those are offered. Every harness activates it the
> same way: `AGENTS.md` carries the always-on instruction and each adapter
> points back here.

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
- **Do next:** `<keyword>` (recommended) — <exact command> · or `<keyword>` — reply `d`
- **After that:** <the following step, one line>
- **Decision:** <needed — exact owner choice | none — <background work> continues | none — workflow complete>
- **Worktree:** <clean | N files: areas> — <keep going | commit now | park it first>
- **Parked:** <branch — one-phrase what it is> × N — <push the batch | still batching>   (omit this line when nothing is parked)
```

When there is no action-keyword choice, drop `(recommended)` and the `or <keyword>` parts:

```
- **Do next:** <action; exact command if there is one> — reply `d`
```

After a ship, if a draft PR or parked batch is still the remaining work, that is the recommended keyword — not `nothing`:

```
- **Do next:** `PR` (recommended) — `gh pr ready 37` then merge · or `park` — reply `d`
```

Rules:

- Only while handhold is on (see `AGENTS.md`): the user asked for it, or the
  harness shows no next step of its own. Then append it to every response that
  touches code, docs, tests, or git. Not to pure question-answering. It costs
  tokens on every turn, so it is never on by default.
- Exactly one recommended **Do next**. Never a menu. If two things are genuinely
  equal, pick one as recommended and say why in six words.
- Give the literal command when one exists, not a description of it.
- Keep it to those five lines, plus the **Parked** line when there is parked
  work. Anything longer belongs in the body of the response.
- **Action keywords** are `commit`, `push`, `PR`, `ship`, `deploy`, and `park`. List a
  keyword on **Do next** only when that action is actually available now. Never
  list a no-op. When two or more apply, mark one `(recommended)` and join the
  rest with `· or` plus the keyword. `d` does the recommended one; a listed
  keyword does that one instead.
- Never write **Do next** as `nothing — or <command>`. If a command remains, it
  is the recommended action (or a keyword choice). `nothing` is valid only with
  **Decision** `none — workflow complete`.
- The **Decision** line is mandatory. It distinguishes user input that blocks
  progress from background work that will continue on its own — not whether a
  step is "mechanical". Use `needed` only for a substantive owner choice that is
  **not** an action-keyword pick (design, product call, tripwire). Make **Do
  next** request that exact decision and omit "reply `d`". Use `none — <what>
  continues` when CI, Super Looper, or another session will proceed without
  input. Use `none — workflow complete` only when no recommended action and no
  relevant action keywords remain. Never write `none — next step is mechanical`.
- Never present a step as done that has not been verified. If the checks were
  not run, the next step is running them.
- **At the push step (Track A step 8 / Track B step 8), the Do next is always a
  keyword choice:** `` `push` (recommended) — `git push …` · or `park` — reply
  `d` ``. **Decision** stays `none` — the keywords are the reply. Same pattern
  later for `PR` vs `park`, `deploy` vs `park`, or `push` (parked batch) vs `PR`
  when those are the real options.
- **Fill the Parked line from git, every time**, not from memory of this
  session — parked work is usually from *other* sessions.
- Read the real state before writing it (see [Reading the current
  state](#reading-the-current-state)); never infer it from the conversation.

## Shortcuts

The person driving should not have to retype the next step. Replies are
case-insensitive whole-message tokens:

| Reply | Means |
|---|---|
| `d` | Do the **recommended** **Do next**, then show a fresh block. |
| `dd` | Keep doing next steps without asking again — stop at the first thing that needs a decision, costs money, or leaves the machine (push, PR, deploy, force-push, anything destructive). |
| `commit` | Commit the current worktree, only if `commit` was listed. |
| `push` | Push (current branch or parked batch, as written), only if `push` was listed. |
| `PR` | Open, mark ready, or merge the PR as written, only if `PR` was listed. |
| `deploy` | Deploy as written, only if `deploy` was listed. Typing `deploy` is consent. |
| `ship` | Run the whole release chain in one go, only if `ship` was listed: push, open or mark the PR ready, run CI if project policy needs it, wait for checks, merge on green, then deploy if the change ships. Typing `ship` (or `d` while `ship` is recommended) is consent for every step, including CI cost and the deploy. Stop at the first red check, conflict, refused command, or step that needs a decision. |
| `p` / `park` | **Park** the current task (see [Parking a finished task](#parking-a-finished-task)) and instruct starting a fresh session (`/clear` or new chat) for the next task. `park` may be listed even when `p` still works. |

`d` is for **do**, not `n` — `n` reads as "no". Never offer `n`/`nn` in the
block.

An exact shortcut or listed action keyword binds only to the **immediately
preceding Handhold block in this conversation**. Never recover a shortcut
target from an older block, memory, or another session. If there is no
immediately preceding block, re-read the repository state and restate the
verified next action; do nothing consequential. If **Decision** is `needed`,
`d`/`dd` and action keywords are not a substitute — restate the required
choice. If the user replies with a keyword that was not listed, do not execute
it; restate the offered set.

`d` and listed keywords are commands, not conversation: run the matching action,
report the result in a line or two, re-emit the block. If the **Do next** turns
out to be wrong once you look at the real state, say so in one sentence and do
the correct step instead — never do the wrong one literally.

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
| 8 | Push — or park | `push` (recommended): `git push`; open the PR as a draft while iterating, `PR` before merge. Once full verify is green, offer `ship` (recommended) to run steps 8–9 in one reply; the project overlay supplies the literal commands and CI rules. Whether the change needs a CI run is project policy, defined in the overlay. Not ready to merge? reply `park` and start the next task | → 9 |
| 9 | Deploy | Only if this project deploys and the change ships: list `deploy` — typing it is consent (see the Deployment Reminder in `AGENTS.md`) | → 10 |
| 10 | Archive | Spec `Status: Shipped`, plan `Status: Done`, both moved to `archive/`, handoff archived, scratch files deleted, `python3 scripts/check_sdd_docs.py validate` green | done — start a fresh session (`/clear`) before the next task |

When skipping 2–3, say out loud that you are skipping and which tier you judged
it to be. A silent skip is how tier 3 work gets built as a patch.

**Project CI policy** — which changes need a CI run, how to trigger one, and
what it costs — lives in the project overlay, not here.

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
here), during steps 1–3, for Track B, once it has already halted (steps 7–10
are yours), when two plans are `In progress`, when `git status --short` shows
dirt overlapping the plan's next `Files`, or when a conductor is already
running for that plan. Where the harness cannot spawn a fresh worker session,
Super Looper refuses — say so rather than building the phases here.

When running under [`super-looper.md`](super-looper.md) with Auto-Advance, the
conductor evaluates `python3 scripts/check_sdd_docs.py can-auto-advance` after
each verified phase and continues through remaining tracker rows automatically
without prompting for `d` on every step, halting only for escalation tripwires
or test failures. Handhold Decision reflects `none — Super Looper auto-advancing`.

When it returns:

| Result | Handhold step |
| --- | --- |
| `PLAN_COMPLETE` | → 7 Full verify |
| `HARD_BLOCK` / `INCOMPLETE` | stop; **Do next** is the decision it reported, **Decision: needed** |
| still looping | do not steal the loop; one status line, **Decision: none — Super Looper continues** (or `none — Super Looper auto-advancing` in Auto-Advance mode) |

## Track B — bug fix

| # | Step | Done when | Then |
|---|------|-----------|------|
| 1 | Reproduce | You have made it fail on demand, or have the exact error/log | → 2 |
| 2 | Root cause | You can name the file and line and explain *why*, not just where | → 3 |
| 3 | Tripwire check | Run the escalation tripwire in `AGENTS.md`. If one fires: stop, report, wait for the user's call | → 4, or switch to Track A |
| 4 | Fix at the root | Fix the shared function once; check its other callers | → 5 |
| 5 | Regression test | A test that fails before the fix and passes after | → 6 |
| 6 | Verify | Smallest relevant check green | → 7 |
| 7 | Commit | `fix(<area>): <symptom>` — one bug per commit | → 8 |
| 8 | Push, then deploy if it ships | Same rule as Track A steps 8–9 — `push` (recommended) or `park`; `deploy` only when listed; `PR` before merge | → 9 |
| 9 | Close out | Debug scaffolding reverted, scratch files deleted | done — start a fresh session (`/clear`) before the next task |

Debug-only edits — extra logging, probes, temporary asserts — are not part of
the fix. Revert them before step 7 or the worktree stops being trustworthy.

## Parking a finished task

**Parked means: everything is done except the push.** The work is committed,
the checks are green, and the only thing left is the push that sends it to the
remote and through CI. Park it — leave it committed on its own branch, switch
away, and spend the project's CI run once, later, on a batch of finished work.
This is not a workaround: the commit is the save point; push and CI are a
separate decision with a separate cost.

So parking is only ever offered at one moment — **when the Do next has become
"push"** (Track A step 8, Track B step 8). Before that, the answer to "can I
park this?" is no: finish the slice and commit first. After that, there is
nothing left to park. A parked branch uses the explicit `park/<slug>` namespace;
ordinary `fix/` and `feat/` branches are active work, not parked state.

**Park only from a commit point.** Track A step 6 or Track B step 7: checks
green, worktree clean, push the only thing left. Parking mid-edit is a dirty
worktree with a nicer name — if the work is not finished,
`git stash push -u -m "<what it was>"` instead and call it a stash, not a park.
Never park work committed directly on `main`; stop and ask before changing that
branch topology.

To park:

```
git status --short                    # must be empty
git branch -m park/<finished-task>    # explicit machine-readable parked state
git switch -c fix/<next-thing> main   # use feat/<next-thing> for a feature
```

Once parked, **do not start the next task in the same session.** Carrying a
finished task's conversation history into the next task re-bills that context on
every turn. After switching branches, set **Do next** to starting a fresh
session (`/clear` or a new chat) and running
`python3 scripts/check_sdd_docs.py status --reset-session`. Because `status`
reads the `park/` namespace, active plans, and handoffs directly from disk, the
new session resumes with zero state loss.

The `park/` namespace *is* the parking lot — no list or doc to maintain. Do not
infer parked state from every branch holding commits absent from `main`: that
also describes active worktrees and squash-merged branches.
`python3 scripts/check_sdd_docs.py status` inspects `worktree list`,
`park/*` branches, `git log main..<parked-branch>`, and `git cherry main <parked-branch>`
in a single call:

```
git worktree list --porcelain
git branch --list "park/*" --format="%(refname:short) %(upstream:track)"
git log --oneline main..<parked-branch>
git cherry main <parked-branch>
```

If a `park/` branch is checked out in another worktree, report it as active
rather than parked. `git cherry` lines prefixed `-` are patch-equivalent to
`main` (common after a squash merge), so do not offer to push or batch those
commits again; identify the branch as stale cleanup instead.

Fill the block's **Parked** line from that. Report how long eligible branches
have been parked as evidence, but do not invent an age threshold. Parked work
rots against a moving `main`; age informs the owner's push-or-keep-parking
decision rather than forcing it.

### Parked work is cross-session

The parking lot is the repo, not the conversation. **Run the parked-branch
query at the start of every handhold session**, before the first block — most
of what is parked was parked by a different session, days ago, and the user is
relying on the block to remember it for them.

Two consequences for the block:

- Show the **Parked** line whenever an eligible `park/` branch holds patches not
  already present on `main`, even when this session's task is unrelated. Name
  each one in a phrase (`park/thumbnail-race — local thumbnail 404s`), not by
  branch name alone. Exclude stale patch-equivalent branches and branches active
  in another worktree.
- When this session's task reaches its own push step, the push-or-park Do next
  must account for what is already parked. With N branches waiting, the choice
  the user actually has is:
  - **`push` (recommended)** — un-park the batch together with the task just
    finished (the integration-branch recipe below), one CI run for all of it; or
  - **`park`** — add it to the lot and keep working.

  Offer exactly those two keywords, in that order, and say how many branches
  the batch would carry. `d` does `push`. Do not silently push just the current
  branch when a lot is waiting; that spends a CI run on one item and leaves the
  rest rotting.

Two rules keep parking honest:

- **Start each parked branch from `main`,** never from the previous parked
  branch. Chained branches un-park in a fixed order, and one rejected review
  blocks everything behind it.
- **One concern per parked branch.** That is what makes the batch un-park cheap.

### Un-parking: one CI run for the batch

When you are ready to spend the CI time, the cheap shape is **one integration
branch, one PR, one CI run** — not N PRs each running CI on their own:

```
git switch -c "batch/<YYYY-MM-DD>" main
git merge --no-ff park/one park/two park/three   # resolve any conflict here, not in CI
<project verify commands>                        # the full docs/dev/workflows/verify.md loop
git push -u origin HEAD
gh pr create --title "batch: <the fixes>" --body "<one line per fix>"   # plus whatever the project's CI policy needs to run CI
```

After it merges, verify each branch with `git cherry main <branch>` and delete
the parked branches. A squash-merged branch may require `git branch -D`; treat
that as destructive and obtain explicit approval first.

Keep a fix as its own PR instead when it is **risky, reviewable on its own
merits, or likely to be reverted** — a batch is one revert unit, and unpicking
one bad fix out of a merged batch costs more than the CI time it saved. Auth,
tenancy, and build-image changes travel alone.

Either way the merge rule does not move: **if anything in the batch needs the
project's CI run, it must be green on the final commit that lands on `main`.**
Parking defers that cost; it never skips it.

## Starting a second task while one is open

Ask three questions, in order:

1. **Is the current work committed?** If yes → the bytes are safe, but the
   branch still needs separation. Finished work with only push left becomes an
   explicit `park/` branch; active multi-day work gets a separate worktree;
   otherwise switch to `main` and create the next task branch. Never stack an
   unrelated task on the current branch.
2. **Do the two tasks touch the same files?** Run `git status --short` and
   compare against the files the new task will touch.
   - **Overlap** → do not start. Finish the current slice to its next commit
     point (Track A step 6 / Track B step 7), then switch. Interleaved edits to
     one file cannot be untangled later.
   - **No overlap** → safe, but checkpoint first.
3. **Is the current work green?**
   - **Green** → commit it now, even mid-plan. A green slice is always worth a
     commit; that is the checkpoint. If the task is actually *finished* and
     only the push is left, park it rather than pushing.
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
python3 scripts/check_sdd_docs.py status
```

`status` gathers the process position and worktree state in a **single CLI call**
(avoiding 6–8 separate git tool calls per turn): current branch, latest commit,
active plans with tracker progress, newest handoffs, uncommitted paths, stash
count, active worktrees, and `park/*` branches (already checked against
`git worktree list`, `git log`, and `git cherry` for patch-equivalence). It also
reports always-loaded instruction token footprint, active heavy MCP servers, and
session task-switch or age advisories. Run individual `git` commands only when
`status` shows something that needs closer inspection. Fill the block from
`status`, never from memory of the conversation.

> **Project extension:** if `docs/dev/project/workflows/handhold.md` exists, read it after this file. It adds project facts and never overrides this file.
