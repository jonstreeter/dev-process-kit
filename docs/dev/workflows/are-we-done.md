# Workflow: are-we-done

> **Harness-neutral workflow.** Triage whether this session is complete, ready to archive, blocked by uncommitted or unverified work, or obsolete. Safe for any harness to invoke (as `are we done?`, `/are-we-done`, or by following this file). Prevents session clutter and guarantees no dirty git state or incomplete tasks are abandoned unnoticed.

## Principle: Assessment Only

**Do not start new implementation work.** When running this workflow, the agent must evaluate the current state and report findings. Do not begin refactoring, fixing bugs, or implementing next phases unless explicitly instructed by the user after reviewing the verdict.

## Evaluation Steps

Follow these steps in order:

### Step 1 — Determine original intent
Review the initial prompt and session history:
- What was this session asked to accomplish?
- What was the agreed scope (patch, feature, or durable SDD task)?

### Step 2 — Inspect working tree and git hygiene
Inspect repository state directly:
- Branch name and active worktree.
- `git status --short` for uncommitted modifications, staged changes, or untracked files.
- Recent commits and unpushed commits relative to upstream.
- Any active stashes (`git stash list`).

### Step 3 — Check verification and SDD process state
Check verification and artifact status:
- Run `python3 scripts/check_sdd_docs.py status` to check active plans, handoff notes, and session age.
- Have typechecks, linter checks, and tests been run for modified code? Did they pass?
- If working under a plan (`docs/dev/plans/*.md`), is the task tracker updated to reflect completed tasks?
- If work is pausing mid-flight, does an active handoff note exist under `docs/dev/handoffs/`?

### Step 4 — Formulate the verdict

Select exactly one verdict:

| Verdict | Meaning |
| --- | --- |
| `[READY TO ARCHIVE]` | Goal met, verification passed, git working tree clean (or changes committed), safe to close session immediately. |
| `[READY TO ARCHIVE (OBSOLETE)]` | Session goal was superseded, abandoned, or is no longer relevant. Safe to discard or close immediately. |
| `[BLOCKED FOR CLOSURE]` | Work is finished or paused, but dirty git state or incomplete housekeeping blocks clean archival (e.g. uncommitted changes, untracked files, unpushed commits, unrun tests, stale plan tracker, missing handoff baton). |
| `[ACTIVE / INCOMPLETE]` | Work is actively mid-flight with outstanding requirements or open blockers. |

### Step 5 — Output report format

Emit the report using this exact template:

```markdown
### 1. VERDICT
- [<VERDICT>] — <One-sentence rationale>

### 2. ORIGINAL INTENT
- <1-2 sentence summary of what this session was asked to do>

### 3. CURRENT STATE & ARTIFACTS
- Branch / Worktree: <branch name or worktree path>
- Git hygiene: <clean / N uncommitted files / untracked files / unpushed commits / stashes>
- Verification: <tests passed / broken / unverified / N/A>
- SDD Docs: <plan progress N/M / handoff active / none>

### 4. OUTSTANDING WORK
- <Bullet points of remaining tasks, missing coverage, or unresolved questions, or "None">

### 5. RECOMMENDED NEXT ACTION
- <Exact command to commit/stash/verify/archive, or "Safe to close session immediately.">
```

### Step 6 — Clear the exit path

If the verdict is `[BLOCKED FOR CLOSURE]`:
- Give the exact one-liner commands to unblock closure (e.g. `git add ... && git commit -m "..."`, or `git stash`, or `python3 scripts/check_sdd_docs.py status`).
- If tests or verification are pending, specify the exact canonical verification command from `AGENTS.md`.

### Step 7 — Harvest outer-loop feedback (optional)

When closing a session that completes a feature, milestone, or user demo, check
if there is outer-loop steering to retain for future work:
- **Developer steering:** choices rejected, manual overrides, or constraints
  discovered during the build.
- **External signal:** user observations, test feedback, or performance characteristics.

Record these directly in the relevant design spec's retrospective notes or feed
them into the next feature spec's `Motivation` or `Design tenets`. Keeping
outer-loop signal in feature specs prevents cluttering mid-flight handoff batons.

> **Project extension:** if `docs/dev/project/workflows/are-we-done.md` exists, read it after this file. It adds project facts and never overrides this file.
