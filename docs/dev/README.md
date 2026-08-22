# Spec-Driven Development (harness-agnostic)

This directory is the **single source of truth** for how features are designed, reviewed, and built in this project — independent of which AI coding tool (harness) you use. Claude Code, Codex, Kilo Code, Roo Code, Zoo Coder, Cursor, Aider, and any future harness all point back to the files here rather than carrying their own copies.

## Layout

```
docs/dev/
  README.md              ← this file: the workflow + how harnesses wire in
  reviewers/             ← adversarial + specialist review lenses (single source)
  workflows/             ← task workflows: plan-feature, review-prd, verify, …
  specs/                 ← design specs (dated), specs/_TEMPLATE.md, specs/archive/
  plans/                 ← implementation plans (dated), plans/_TEMPLATE.md, plans/archive/
  contracts.json         ← optional registry mapping code paths to governing authorities
```

Handoff notes live at `docs/handoff-YYYY-MM-DD-topic.md` (flat under `docs/`).

## The flow

Each non-trivial feature moves through these stages. Small changes can skip straight to build.

1. **Spec** — Write a design spec from [`specs/_TEMPLATE.md`](specs/_TEMPLATE.md) as `specs/YYYY-MM-DD-<slug>-design.md`. Captures motivation, tenets, data flow, contracts, and out-of-scope. Status starts `Draft`. Until a plan exists, use the exact header `**Plan:** _(not yet written)_`; replace it with the canonical repository path when planning begins.
2. **Spec adversarial review** — Run [`workflows/review-prd.md`](workflows/review-prd.md) against the spec. Resolve BLOCKERs before planning and record decisions in the spec. This review does not complete the spec-and-plan request because the plan does not exist yet.
3. **Plan** — Run [`workflows/plan-feature.md`](workflows/plan-feature.md) and write `plans/YYYY-MM-DD-<slug>.md` from [`plans/_TEMPLATE.md`](plans/_TEMPLATE.md). The plan's task table is the source of truth for progress.
4. **Final adversarial review gate** — Run [`workflows/review-prd.md`](workflows/review-prd.md) against the completed spec and plan together. Resolve every finding required by the requested outcome in the artifacts and record the review in both documents. A harness must not call, mark, or present a requested spec or plan as complete before this gate passes.
5. **Build** — Execute the plan tasks in order, updating the tracker as you go. Keep changes scoped to the current task; verify before starting the next.
6. **Verify** — Run [`workflows/verify.md`](workflows/verify.md).
7. **Handoff** — If a task is left unfinished, write `docs/handoff-YYYY-MM-DD-topic.md` with status, next step, exact paths, and verification state.
8. **Archive** — On completion, move the spec and plan into their respective `archive/` folders, update the spec `Status` to `Shipped` and plan `Status` to `Done`, and fix both header cross-links to their new `archive/` paths in the same change.

Run `python scripts/check_sdd_docs.py` after changing SDD artifacts. CI applies the same offline validation to every push and pull request.

## Contract registry

`docs/dev/contracts.json` maps durable subsystem paths to current governing specs and ADRs. Before work on likely code paths, run `python scripts/check_sdd_docs.py preflight <paths>` and read every returned current authority. The registry discovers authority; the referenced documents still define behavior. See [`contracts.example.json`](contracts.example.json) for the shape.

- Add a path only when it carries durable architecture and has a current accepted authority.
- Keep v1 path ownership non-overlapping; leave uncertain paths unmapped rather than inventing authority.
- Update an existing mapped authority when a feature refines that domain. Create a new spec only for a genuinely distinct contract.
- Update `contracts.json` in the same change when an authority is superseded or archived.
- Run `python scripts/check_sdd_docs.py validate` after registry or authority changes.
- Use `python scripts/check_sdd_docs.py impact --base <ref> --ack-file <pr-body-file>` to reproduce the CI contract-impact gate.

Verified enabled pre-edit hooks are mandatory/blocking for mapped edits until preflight has run or the returned authorities have been acknowledged. CI remains the universal merge gate for unsupported, disabled, unknown, or human editing harnesses.

## Escalation — when a fix becomes a feature

Small changes skip to build, and most should. But a bug fix sometimes reveals, usually during testing, that the real cause is structural. The failure mode is finishing the workaround anyway: the diagnosis lives only in a chat log, and the stopgap becomes permanent because nothing records that it was one.

The trigger conditions live in `AGENTS.md` under **Escalation Tripwire**, so every harness carries them without opening this file. They are about blast radius, not size. When one fires:

1. **Stop before writing the workaround.** A half-written patch biases the decision toward keeping it.
2. **Report and wait.** Give the user the root cause, which trigger fired, and the three options below. Do not begin a spec unprompted — escalation is the user's call.
3. **Take the chosen path:**
   - **Spec + plan** — normal SDD from step 1. Write the spec while the diagnosis is fresh; that reasoning *is* the spec's motivation section.
   - **Labeled stopgap** — land the workaround with a `# STOPGAP:` comment naming the root cause and linking the spec that will replace it, then write the spec. Use this when something has to work now.
   - **Patch it** — the user accepts the debt. Record the decision in one line so the next session does not rediscover it.
4. **Never discard the diagnosis.** Whichever path is chosen, the root-cause finding gets written down — in the spec, the stopgap comment, or a `docs/handoff-YYYY-MM-DD-topic.md` note. Rediscovering the same root cause twice is the cost of skipping this.

A stopgap without a linked spec is indistinguishable from a bug. If the user picks the stopgap path and declines the spec, it is a plain patch — label it that way rather than implying a follow-up that will not come.

Artifact priority when they disagree: current user request > handoff doc > spec > plan > brainstorm notes. Never let an old plan override a newer user request.

## Review lenses

The files in [`reviewers/`](reviewers/) are expert review lenses — adopt one to shape analysis, findings, risks, and test plans. Any harness can load them directly; a harness that supports subagents may spawn them in parallel **only when the user explicitly asks for parallel agents/subagents**, otherwise apply the lens inline and say no subagents were spawned.

| Lens | Use for |
| --- | --- |
| `architect` | subsystem design, ADRs, cross-module decisions |
| `planner` | pre-build implementation planning |
| `simplification-expert` | specs, plans, UI, and code that may be overcomplicated |
| `code-reviewer` | correctness/safety review after writing code |

Add domain-specific lenses to `reviewers/` as this project needs them, and extend this table.

## Wiring a harness (the one-line rule)

To make any harness spec-driven, its native rules/agent file should contain **only a pointer** to this directory — never a copy. That keeps a single source of truth and prevents drift.

- **Root entry:** `AGENTS.md` (read by Codex, Kilo, Roo, Zoo, Cursor, Aider, and most modern tools) links here. `CLAUDE.md` defers to `AGENTS.md`.
- **Claude Code:** `.claude/settings.json` carries the SDD hooks (contract preflight gate + tripwire); skills point at `docs/dev/workflows/<name>.md`.
- **Kilo / Roo / Zoo Coder / others:** their rules file (e.g. `.kilo/command/*.md`, `.roo/rules/`, or the tool's `AGENTS.md` support) carries the one-line pointer: *"For planning, review, verification, and specialist lenses, read `docs/dev/README.md` and the referenced files."*

Adding a new harness = one pointer file. Do not duplicate persona or workflow text into a harness directory.
