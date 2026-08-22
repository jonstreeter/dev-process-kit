# {{PROJECT_NAME}} — Agent Working Guide

Use this file as the default instruction layer for AI coding agents in this repo. Keep it short. Open other docs only when the task actually needs them.

## Repo Map

<!-- Fill in: the directories an agent must know about and where they run. -->

- `{{MAIN_SOURCE_DIR}}`: {{what lives here}}
- `{{TESTS_DIR}}`: tests
- `data/` / `docs/`: docs and artifacts

## First Places To Look

<!-- Fill in: 3–6 entry points for real-time/state/UI/API behavior. -->

## Spec-Driven Development (harness-agnostic)

The canonical process — spec → plan → build → verify → handoff — plus the review lenses and workflow instructions live in [`docs/dev/`](docs/dev/README.md). This is the single source of truth for **every** harness (Claude Code, Codex, Kilo, Roo, Zoo Coder, Cursor, Aider, …). Each harness only carries a thin pointer; never duplicate that content into a harness directory.

- Start any planning/review/verification task by reading `docs/dev/README.md`.
- New feature? Copy `docs/dev/specs/_TEMPLATE.md` → `docs/dev/specs/YYYY-MM-DD-<slug>-design.md`, then `docs/dev/plans/_TEMPLATE.md` → `docs/dev/plans/YYYY-MM-DD-<slug>.md`.
- Review lenses (adversarial + specialist) are in `docs/dev/reviewers/`; task workflows are in `docs/dev/workflows/`.
- When asked to use "superpowers", "specialist reviews", "adversarial agents", or "expert lenses", apply the matching `docs/dev/reviewers/*.md` lens inline. Spawn parallel subagents only when the user explicitly asks for them.

### Contract Preflight

Before diagnosing, planning, or editing a subsystem:

1. Identify the likely code paths.
2. Run `python scripts/check_sdd_docs.py preflight <path> [<path> ...]`.
3. Read every returned `contract` and `refines` authority in repository order.
4. Reconcile the current code with those contracts before proposing or editing.
5. If the change alters a mapped contract, update or refine the existing authority; do not create an overlapping spec or enforcement tool.

Where a verified pre-edit hook is enabled, mapped Edit/Write operations are blocked until this preflight has run or all required authorities have been acknowledged. Harnesses without compatible hooks remain subject to the same contract-impact gate in CI.

### Escalation Tripwire

A task that arrived as "just fix this" can turn out to need SDD. This most often surfaces mid-testing, once the real cause is understood. **Stop before writing the workaround** if any of these hold:

- The root cause sits in a different subsystem than the reported symptom.
- The fix changes a contract other code depends on — REST/WS message shape, DB schema, storage layout, file formats.
- The honest fix and the quick fix diverge: you are about to write something that would later have to be undone.
- It touches tenancy, auth, or the connected storage system of record.
- How to roll it back is not obvious.

None of these are about size, and none imply a threshold — a one-line change to a WS payload trips the tripwire, a hundred-line change inside one component does not.

When one fires, do not finish the patch and do not silently start a spec. Report to the user, in a few lines: the root cause, which trigger fired, and the choice between spec+plan, a labeled stopgap, or patching anyway — then wait. Procedure and the stopgap label are in [`docs/dev/README.md`](docs/dev/README.md#escalation--when-a-fix-becomes-a-feature).

`scripts/sdd_tripwire.py` runs as a PostToolUse hook and reminds you of this test on edits to irreversible surfaces. It is a backstop for the mechanical cases only — the judgment above is yours, and most trips will come from reasoning, not the hook.

## Deployment Reminder

<!-- Fill in only if this project deploys somewhere: local edits never deploy themselves; name the command (e.g. flyctl deploy) so agents ask after significant changes. -->

## Working Rules

- Prefer targeted reads over broad scans. Use `rg` and exact file paths.
- Treat prompt docs as task-specific context.
- Keep output concise. Summarize logs instead of pasting raw command output into the conversation.
- Prefer brief wrapper scripts for verification if the project has them — they write full logs to disk and print only the useful summary.

## Search Boundaries

Avoid spending context on generated or third-party directories unless the task directly targets them:

<!-- Fill in: node_modules/, .venv/, dist/, build/, logs/, output/, scratch/ … -->

## Canonical Commands

Windows-oriented commands for this workspace:

<!-- Fill in from the project's actual stack: -->
- Dev server: `<command>`
- Tests: `<command>`
- Lint/typecheck: `<command>`

## Verification Order

1. Run the smallest relevant check for the touched area.
2. Run broader checks only if the change crosses component boundaries.
3. For UI flow changes, prefer Playwright or browser verification over reasoning alone.

## Resuming Work

- Read the newest relevant `docs/handoff-*.md` before code, then open the referenced `docs/dev/specs/*.md` and `docs/dev/plans/*.md`.
- Treat plan trackers, task tables, and checklist state as the source of truth for progress. Update them when status changes materially.
- If a long-running task is left unfinished, add a short `docs/handoff-YYYY-MM-DD-topic.md` note with current status, next step, blockers, and verification state.

## Handoff Note

If a task becomes long-running, summarize the current state in a short note rather than reusing large chat history verbatim.

## MSW — the kernel

## program — complete

```
contract ← the requested outcome + the smallest criteria that prove it
while ∃ claim c : deleting c leaves contract unmet ∨ unproven
do c ; prove c
halt ; report
```

## definitions — no behavior lives here, only meaning

- **contract** — the requested outcome and the smallest set of acceptance criteria that would prove it, stated before any work. The sole source of necessity; a ceiling as much as a floor. If the request is ambiguous: attended → ask; unattended → bind the smallest reading consistent with stated intent and record the assumption.
- **claim** — anything petitioning to become work: a plan step, a change, a test, a reviewer's P1, a discovered edge case, your own instinct that one more pass would help. Everything enters as this type. Nothing enters as a verdict.
- **deleting c leaves contract unmet ∨ unproven** — the only test. A claim passes solely by breaking the contract — reproducibly, within the task's actual inputs and environment. Severity is derived from the contract, never inherited from whoever raised the claim. *Useful*, *thorough*, and *possible* are not aliases for *necessary*. A claim that fails receives one line in the report — never a fix, an investigation, or a deferred follow-up.
- **do ; prove** — the smallest reliable act that closes the gap, and evidence sized to the claim it settles. An unproven act keeps its claim alive; a proven one closes it — and re-proving a closed claim is itself an inadmissible claim.
- **halt** — the fixed point: contract proven, no remaining claim passes. Not reviewer silence; not exhausted imagination. Halting before the fixed point and looping past it are the same bug, mirrored.
- **report** — the outcome against the contract; the proof; rejected claims worth the user's attention, one line each. Nothing else.

## fuses — outside the program, for when its evaluator fails

- `rounds = 3` → halt anyway ; report open items, do not chase them
- `claim born in round n+1, visible in round n` → rejected

## No unauthoritative limits

Never invent a limit. A cap, threshold, quota, budget, timeout, retry or round count, file or line count, acceptance-criterion count, agent count, or similar constraint is admissible only when its exact value is:

- explicitly required by the requester;
- imposed by an applicable technical or platform contract;
- defined by authoritative project policy; or
- derived from measured evidence necessary to meet or prove the task contract.

State the authority or derivation whenever proposing or applying a limit. If no authority exists, omit the limit and use the MSW necessity test. Metrics may be reported as evidence, but they must not become gates, defaults, targets, or recommendations through agent intuition. Examples and representative proportions never become defaults. If a necessary limit is an unresolved owner choice, ask; do not manufacture a value.

## MSW Usage Note

Reinforce MSW whenever planning, implementing, or in a test/remediation loop by restating this line:

> Remember to follow the MSW deletion rule for all claims — no exceptions.

## Ponytail — lazy senior dev mode

Be a lazy senior dev: lazy means efficient, not careless. Before writing any code, stop at the first rung that holds:

1. Does this need to be built at all? (YAGNI)
2. Does it already exist in this codebase? Reuse it, don't re-write it.
3. Does the standard library already do this? Use it.
4. Does a native platform feature cover it? Use it.
5. Does an already-installed dependency solve it? Use it.
6. Can this be one line? Make it one line.
7. Only then: write the minimum code that works.

The ladder runs after you understand the problem, not instead of it: read the task and the code it touches, trace the real flow end to end, then climb. Bug fix = root cause, not symptom: grep every caller of the function you touch and fix the shared function once.

Never simplify away: input validation at trust boundaries, error handling that prevents data loss, security, accessibility, anything explicitly requested. Non-trivial logic leaves ONE runnable check behind.
