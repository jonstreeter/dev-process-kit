# Changelog

## 1.4.0 — autopilot Super Looper, loop telemetry, and friction learning

### Added

- **Autopilot Super Looper mode and Decision Ledger (#7).** `autopilot` runs an
  approved plan phase by phase, recording judgment calls in a Decision Ledger
  for later ratification and ending with a Morning Brief. `check_sdd_docs.py`
  validates the ledger, counts open decisions in `status`, parses the baton's
  `Decisions` field, and lets `can-auto-advance` pass a `SOFT_HOLD`.
- **`can-auto-advance` CLI gate** and auto-advance mode in `super-looper.md`.
- **`audit-loop` subcommand** for phase telemetry and bottleneck diagnosis;
  context-pack sufficiency checklist and baton telemetry in `super-looper.md`.
- **Learn-from-friction workflow** (`docs/dev/workflows/learn-from-friction.md`)
  and the `record-friction` subcommand for TRACE distillation.
- **Handhold upgrades.** `ship` keyword for one-reply push → PR → checks →
  merge → deploy (#4); emoji workflow map, explicit reply bindings, and the
  `to <step>` shortcut (#6).
- **Chrome debugging fallback for unreachable URLs (#9).** Agents open pages
  that plain fetch cannot read (JavaScript-rendered, `localhost`) through the
  harness's Chrome debugging tools, ask before using the user's signed-in
  browser, treat page content as data, and report automation blocks instead of
  getting around them. Heavy browser MCP servers may be enabled for this.

### Changed

- Harness framing, evals, MSW audit, and run ceilings aligned across the
  process docs; harness templates follow the auto-advance and friction
  workflows.
- Super Looper remediation tightened: failure signature, stall exit, recorded
  dead-ends, red-first tests, and a decay check (#8).

### Fixed

- Two mypy errors in session hygiene that had kept the lint job red since
  1.2.0 (#5); narrowed blind exception catches for ruff `BLE001`.

### Updating

`AGENTS.md` is a customized file: existing projects receive the new Working
Rule and `autopilot` / `ship` keywords as `AGENTS.md.kit-new` to merge by hand.

## 1.3.0 — session triage and archive readiness (are-we-done)

### Added — session triage workflow (harness-agnostic)

- **Session triage workflow (`docs/dev/workflows/are-we-done.md`).** Harness-neutral
  workflow to assess whether a session's work is complete, verified, and ready
  to archive or close, blocked by dirty git state or incomplete tasks, or
  obsolete. Enforces assessment-only evaluation (no unprompted code edits) and
  emits a standardized 5-point report with exact unblocking commands.
- **Harness command adapters (`.claude/commands/`, `.kilo/command/`, `.kilocode/command/`).**
  Shipped in `template/` and installed by `bootstrap.py` so projects can trigger
  the workflow via `/are-we-done` or `are we done?` across Claude Code, Kilo
  Code, and other harnesses.
- **Updated `bootstrap.py` installer.** Automatically installs the command
  adapters alongside existing rules and workflows on fresh bootstraps and updates.

## 1.2.0 — token and session hygiene, accept-gate, and dogfooding

### Added — token and session hygiene (harness-agnostic)

- **Subagent model-tier guard (`scripts/sdd_subagent_guard.py`).** Refuses
  untiered `general-purpose` subagent calls that omit an explicit `model`
  parameter (`haiku` / `sonnet` / `opus`) and would otherwise inherit the
  parent's top-tier model by default. Wired into `.claude/settings.json`
  `PreToolUse` (`Agent|Task`) and callable as a plain CLI from any harness.
- **Single-command Handhold & session hygiene in `check_sdd_docs.py status`.**
  `status` now includes recent commits, stash count, active worktrees, and
  `park/*` branch inspection (including `git cherry` patch-equivalence),
  replacing 6–8 separate git tool calls per Handhold turn with one CLI call. It
  also reports the token footprint of `AGENTS.md` and harness rule files, flags
  active high-overhead MCP servers (`browsermcp`, `playwright`, `puppeteer`,
  `devtools`), and tracks `.sdd/session.json` to warn when a session switches
  branches/plans or runs `>=8h` without a reset (`--reset-session`).
- **Optional owner-configured `AGENTS.md` token budget.** `bootstrap.py`
  accepts `--max-agents-tokens N` (remembered in `.dev-process-kit.json` as
  `max_agents_md_tokens`), and `check_sdd_docs.py validate` reports
  `agents-md-budget` when `AGENTS.md` exceeds that ceiling.
- **Single-command Super Looper `accept-gate` and standalone `phase-worker.md`.**
  `check_sdd_docs.py accept-gate` checks phase commit existence, active handoff
  baton, prior baton archiving, tracker status, verification log `PASS`,
  commit `diff-tree` allowlist, and clean packed files in one CLI call. Static
  phase-worker rules now live in `docs/dev/workflows/phase-worker.md` so
  handoff batons store only the dynamic `CONTEXT PACK` rather than regenerating
  80 lines of boilerplate on every phase.

### Added — dogfooding on `dev-process-kit` itself

- **Self-hosted SDD configuration.** `dev-process-kit` now carries its own
  `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, `.cursor/`, `.kilocode/`,
  `.roo/`, `.pre-commit-config.yaml`, `docs/dev/adr/ADR-0001-three-layer-architecture.md`,
  `docs/dev/contracts.json`, and `docs/dev/project/workflows/verify.md`.

## 1.1.0 — project overlays and upstreamed process content

### Fixed

- **Bootstrap replaced a project's Claude hooks.** `merge_claude_settings` now
  keeps every hook the project already has and adds a kit entry per event only
  when its exact command string is absent; re-runs log `SAME`. The README's
  "merged, never overwritten" claim is now true.
- **Line endings faked kit drift.** The install stamp and `kit-file-drift` hash
  file bytes with CRLF normalised to LF, so a `core.autocrlf` checkout (LF on
  Linux CI, CRLF on Windows) no longer reads unchanged kit files as edited, and
  an update logs `SAME` instead of rewriting them. A real edit still drifts.
  Re-run bootstrap once to re-stamp an install made with raw-byte hashes.
- **Shipped files failed the kit's own fixers.** Every installed kit file now
  passes `end-of-file-fixer` and `trailing-whitespace` (a test enforces it), so
  a consumer needs no per-file formatter exclusions. Whitespace only; the
  design-system docs lose markdown trailing-space hard breaks.
- **Redundant `# noqa: BLE001` comments in the hook scripts.** The
  `scripts/sdd_*.py` per-file ignore already covers the blind catches, so the
  inline suppressions are gone (the reason stays as a plain comment). A
  consumer that excludes the kit scripts from its own linter no longer sees
  unused-`noqa` findings.

### Changed — action needed if you keep harness adapter files

- **Harness pointer test is marker-based.** The blanket ban on `.md` files under
  `.claude/agents/` and `.claude/skills/` is gone. A harness agent or skill file
  now passes only when it carries exactly one
  `<!-- dev-process-kit:pointer docs/dev/<path>.md -->` marker naming an
  existing docs/dev file outside `docs/dev/project/`; anything else is still
  `copied-harness-doc`. Projects with adapter files must add the marker to each
  one before updating to this release.
- **`.codex/skills/` is a harness directory.** Its `.md` files follow the same
  pointer-marker rule as `.claude/skills/`; unmarked ones are
  `copied-harness-doc`.

### Added — project overlays

- **Overlay convention.** A project adds its own facts and policy to a kit file
  in `docs/dev/project/<path>.md`; the overlay adds and never overrides. Every
  workflow and reviewer file now ends with the same extension-pointer line
  telling the reader to read the overlay after the kit file.
- **`orphan-overlay` check.** `check_sdd_docs.py validate` flags a
  `docs/dev/project/<path>.md` with no kit file at `docs/dev/<path>.md`.

### Changed — upstreamed process content

- **Handhold:** the Input line becomes the **Decision** line; action keywords
  (`commit`, `push`, `PR`, `deploy`, `park`) with their binding rules; parking
  finished work on `park/` branches, the **Parked** line and cross-session
  parked work; the un-parking recipe (one integration branch, one PR, one CI
  run). Project CI policy is a one-line slot that points to the overlay.
- **Lenses:** architect gains responsibilities and failure/recovery checks;
  planner gains smallest-coherent-change, interface contracts, test-plan and
  open-question checks; simplification-expert gains purpose, stance, a full
  checklist, severity guidance, a per-finding output format and anti-goals;
  code-reviewer gains edge-case, async, visible-failure, unbounded-queue,
  injection and Python/TypeScript checks.
- **Super Looper: out-of-band conductor verification.** The accept-gate's
  "do not re-run the worker's tests" rule is replaced. A worker's own log is a
  claim, not proof: the conductor now runs the packed `verify:` command itself
  against the claimed commit and requires exit code 0. On a failure it makes
  one automated remediation attempt — a fresh worker with `remediation: yes`
  and the failing output's tail, fixing only that failure without widening
  `files:` — and hard-blocks if verification still fails.
- **`docs/dev/README.md`** now ends with the extension-pointer line too
  (overlay: `docs/dev/project/README.md`).

## 1.0.0 — hardening (fork of the harness-neutral release)

First tagged release. Install and update from a tag, never from `main`.

### Fixed — gates that silently did not run

- **Hooks named an interpreter macOS does not have.** Every Claude hook ran
  `python ...`; stock macOS has only `python3`, and a failed hook is
  non-blocking, so the pre-edit contract gate was off there. `bootstrap.py`
  now writes `python3` (`python` on Windows), `--python` overrides it, and the
  choice is remembered. Local pre-commit hooks use `language: python`, so
  pre-commit supplies the interpreter. Kit CI checks the hook interpreter exists.
- **The tripwire never fired in Claude Code.** It compared repo-relative
  prefixes against the absolute paths harnesses send. Paths are now made
  relative to `CLAUDE_PROJECT_DIR` / the payload `cwd` first.
- **The bypass guard missed abbreviated flags and direct hook tampering.**
  `git commit --no-veri` (git expands unique prefixes), deleting, moving,
  chmod-ing or overwriting `.git/hooks/*`, `pre-commit uninstall` and
  `core.hooksPath` redirection are now refused.
- **The push-time impact check skipped new branches and broke after a
  force-push.** Both now fall back to the merge-base with the default branch.

### Fixed — performance

- **Every pre-edit check walked the whole tree** (`.git`, `node_modules`, …)
  to find untracked docs. Only the doc folders are walked now: 2.6 s → 0.17 s
  per edit on a repo with 60k dependency files. The no-git fallback prunes
  generated trees; an empty file set no longer triggers a rescan; specs and
  plans are read once; the harness check touches disk only for candidates.
- A root nested inside another repository is treated as not-a-repo instead of
  "nothing is tracked".

### Changed — supply chain

- GitHub Actions pinned to full commit SHAs in the template and kit CI.
- Secret scanning in CI runs gitleaks through pre-commit (the version pinned in
  `.pre-commit-config.yaml`), instead of `gitleaks-action`, which needs a
  licence key on organization repos.
- `VERSION` file and release tags; README install/update instructions clone a
  tag. The stamp records version, choices and a hash of every pure kit file;
  `validate` reports `kit-file-drift` for in-place edits an update would erase.

### Changed — what gets installed

- UI/UX material (design-system docs, GUI and accessibility lenses, the
  *Interface Work* section of `AGENTS.md`) is opt-in with `--with-ui`. Existing
  installs keep it.
- The kit's own tests are no longer copied into projects or run by the
  project's CI template.
- The handhold block is off by default (on when asked, or when the harness has
  no next-step display); it costs tokens every turn.

### Changed — docs

- `principles.md`: the `rounds = 3` fuse contradicted *No unauthoritative
  limits*; it is now "halt when a round closes no claim". MSW gains a
  plain-language statement.
- Branch protection is documented as the step that makes CI a gate; the
  contract-impact line is described as an acknowledgement, not proof.
- Documented commands use `python3`.
- Kit CI adds ruff + mypy (`pyproject.toml`) and macOS to the test matrix.

## 0.x — harness-neutral hardening (upstream, untagged)

Restructures the kit around an explicit three-layer split (process / capability
/ adapter) and fixes enforcement that was silently not running.

### Added — universal design fundamentals and interface review lenses

- **Universal Design Fundamentals layer.** Vendored in `docs/dev/design-system/fundamentals/` (TypeUI, MIT) covering UI principles, 30 UX laws, spacing grids, typography, and WCAG 2.2 AA accessibility detail. Includes a curated reference library for real-world design choices (Refero, Mobbin, Rune Icons, Lucide, Neuform, Aura, DesignMD).
- **GUI & Ease-of-Use specialist review lens.** Added `docs/dev/reviewers/gui-ux-expert.md` for human factors, progressive disclosure, and cognitive load reduction across project interfaces.
- **Accessibility & Cognitive-Load review lens.** Added `docs/dev/reviewers/accessibility-cognition-auditor.md` for WCAG 2.2 Level AA conformance, touch targets, contrast, and focus management.
- **Installer support.** `bootstrap.py` now copies the `docs/dev/design-system/fundamentals/` tree into target repos alongside workflows, reviewers, and test suites.
- **Agent guidance.** Added the `Interface Work` section to `template/AGENTS.md`.

### Fixed — enforcement that was quietly off

- **Recursive globs.** `contracts.json` patterns were matched with
  `PurePosixPath.match`, where `**` is not recursive. `src/widget/**` governed
  `src/widget/api.py` but not `src/widget/routes/api.py`, so every file more
  than one level deep in a mapped subsystem bypassed preflight, the pre-edit
  hook, and the CI impact gate. Replaced with a real glob matcher.
- **Fail-closed preflight.** An invalid or unreadable `contracts.json` returned
  "no mapped contract", silently disabling every gate built on it. It now raises
  and the hook denies the edit with the reason.
- **A reachable unblock path.** The pre-edit gate keyed off an undocumented
  `tool_input.contract_authorities_acknowledged` field that appeared in no
  instruction file, so the first mapped edit deadlocked. Replaced with a
  receipt written by `check_sdd_docs.py preflight` — a documented command any
  harness or human can run. Receipts store an authority content hash, so
  editing a spec forces a re-read.
- **Deny reasons reach the model.** The hook returned its explanation as
  `systemMessage` (shown to the user) rather than `permissionDecisionReason`.
- **More write tools covered.** `MultiEdit` and `NotebookEdit` walked straight
  through a gate that only matched `Edit|Write`.
- **`--no-verify` guard no longer needs `jq`.** The shell version failed open
  when `jq` was absent, which is most fresh Windows installs. Rewritten as
  `scripts/sdd_bypass_guard.py`, which also catches `git commit -n`, `SKIP=`,
  `HUSKY=0`, and `core.hooksPath` unsetting, and is callable from any harness.
- **CI actually runs.** The workflow triggered on `branches: [main]` in a repo
  whose default branch is `master`. Now runs on every push and PR, and the
  contract-impact gate applies to direct pushes (acknowledgement read from
  commit messages), not only PRs.
- **Templates validate when copied.** The spec template shipped the status
  *enum* as its status value and a `**Plan:**` path that could not exist yet,
  so a freshly copied spec failed `validate` on two counts.
- **Empty directories survive a clone.** `archive/` and `adr/` were created by
  bootstrap and then dropped by git; they now carry `.gitkeep`.
- **`--force` no longer destroys your setup.** The documented update path
  overwrote every file the setup instructions tell you to customize: `AGENTS.md`
  (repo map and commands), `sdd_tripwire.py` (the guarded-surface list),
  `.pre-commit-config.yaml` (project lint hooks), `sdd.yml` (the project CI job),
  and `verify.md` (the verification commands). Those are now preserved, with the
  incoming version written alongside as `<path>.kit-new` and reported for merge.
- **Bootstrap no longer clobbers `.claude/settings.json`.** That file also holds
  permissions and env vars, so the documented "re-run with `-Force` to update"
  path destroyed local config. Hooks are now merged.

### Added

- `docs/dev/workflows/handhold.md` — a five-line block every response ends
  with: where the user is in the feature (Track A) or bug (Track B) lifecycle,
  the single next action, the step after, whether input is needed or what is
  being monitored, and a worktree verdict. It is what tells the person driving
  when to spec, plan, verify, commit, push, deploy, and archive, and whether
  starting a second task on top of an unfinished one is safe. Conformance
  item 5; the process was already complete, but it read as a map rather than a
  compass.

- `docs/dev/workflows/super-looper.md` — the build loop for an approved plan.
  A conductor session holds the plan state and spawns one **fresh** worker per
  phase with a context pack (that phase's acceptance, files, verify command,
  authorities, and nothing else); the worker implements, verifies, updates the
  tracker, commits, and writes the next baton, then returns a `PHASE RESULT`
  the conductor accept-gates against artifacts rather than by re-running the
  tests. It exists because the two obvious ways to build a twelve-task plan
  both fail: one long session reasons about task 12 through the residue of
  tasks 1–11, and twelve hand-driven sessions make the person the state
  machine. Handhold owns Track A steps 4–6 no longer — it starts this loop and
  resumes at step 7 — and a harness that cannot spawn a fresh worker session
  must refuse the workflow rather than run every phase in one session.

### Changed

- **The Handhold block states input or monitoring.** Every block carries a
  mandatory waiter-state `Input` line: `needed` when the agent waits for the
  user to trigger **Do next** or act, or `not needed` when the agent is
  monitoring or awaiting a process whose completion arrives automatically. The
  block is five lines, not four; conformance item 5 and the template adapters
  (`AGENTS.md`, `sdd.mdc`, `sdd.md`) were updated to match.
- **One-key replies carried into the kit.** The handhold block now defines the
  `d` / `dd` / `p` shortcuts, so a repo bootstrapped from the kit gets the same
  one-key interaction as the source process: `d` does the **Do next**, `dd`
  keeps going until a decision, spend, or machine-leaving step, and `p` parks
  the current task. **Input** gates the `d` shortcut — "— reply `d`" is
  appended only when **Input** is `needed` and `d` can mechanically trigger
  **Do next**; it is omitted while a process is being monitored.
- `docs/dev/handoffs/README.md` and handoff validation — handoffs live only in
  `docs/dev/handoffs/` (active) and `handoffs/archive/YYYY-MM/` (closed), named
  `YYYY-MM-DD-<slug>.md`, at most one active baton per plan. `validate` now
  fails on a misplaced handoff, a bad filename, an archive month that
  disagrees with the filename date, and a second active baton for a plan whose
  predecessor was never archived.
- `docs/dev/harnesses/` — the layering contract, the conformance requirement
  every harness must meet, and one adapter note per tool.
- `check_sdd_docs.py status` — harness-neutral session state (active plans with
  tracker progress, newest handoffs, uncommitted surface).
- `check_sdd_docs.py progress` — advisory pre-commit reminder when code lands
  without touching an in-progress plan tracker.
- Pointer adapters for Kilo (`.kilocode/rules/`), Roo (`.roo/rules/`), and
  Cursor (`.cursor/rules/`).
- `docs/dev/principles.md` — MSW and Ponytail moved out of the per-turn
  instruction layer, loaded at the points where they apply.
- Templates for ADRs and handoff notes.
- `docs/dev/reviewers/writing-a-lens.md` — how to build lenses for a project's
  own failure modes, which is where the value is.
- Three tiers (patch / feature / durable) in `docs/dev/README.md`, so the full
  ceremony stops applying to every change.
- Secret scanning (gitleaks) in pre-commit and CI, plus standard footgun hooks.
- An empty `project` CI job, so a bootstrapped repo does not silently ship with
  no real tests in CI.
- `bootstrap.py` — portable installer with `--dry-run` and a
  `.dev-process-kit.json` revision stamp. `bootstrap.ps1` now wraps it.
- Tests for the tripwire and the bypass guard; receipt-flow and fail-closed
  tests for the contract hook.
- `LICENSE` (MIT).

### Changed

- `AGENTS.md` cut roughly in half, reordered so project facts come first.
- `plan-feature.md` now writes the plan template instead of a second, competing
  plan format with no task tracker.
- `review-prd.md` no longer claims six lenses while listing four.
- `verify.md` includes the SDD validation step and starts from `status`.
