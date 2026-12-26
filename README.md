# dev-process-kit

A portable spec-driven development process for a solo developer working with AI
coding agents. Docs workflow, adversarial review lenses, a contract registry,
and enforcement that works the same whether the code was written by Claude Code,
Codex, Kilo, Roo, Cursor, Aider, or you.

Extracted from the MagicMirror project's `docs/dev` process.

---

## The idea in one paragraph

Working with coding agents fails in a specific way: the reasoning is good, and
it evaporates. A root cause gets diagnosed in a chat log that is gone tomorrow.
A workaround ships without anything recording that it was one. A second harness
opens the same repo and does not know a decision was ever made. This kit's
answer is that **anything load-bearing has to exist as a file in the repo**, and
that **the rules must not live inside any one tool**, because the moment they
do, the next tool silently disagrees.

## Three layers, and why the split matters

| Layer | Lives in | Nature | Reachable by |
| --- | --- | --- | --- |
| **1. Process** | `docs/dev/**.md` | Prose: the flow, the lenses, the escalation rules | Anything that reads files |
| **2. Capability** | `scripts/*.py` | Plain CLI: validation, preflight, status, gates | Anything that runs Python |
| **3. Adapters** | `.claude/`, `.kilocode/`, `.cursor/`, … | Pointers, plus optional automation calling layer 2 | One tool each |

The rule that holds it together: **an adapter may not contain a rule that is not
in layer 1, and may not implement logic that belongs in layer 2.**

Every proprietary automation surface — Claude's hooks, Cursor's rules, Kilo's
modes — is a place the process can fork. Once two harnesses disagree, the repo
does not have a process, it has two. Layer 2 exists so "run the gate" means the
same thing everywhere; layer 3 stays too thin to drift.

The practical test: switching harnesses may change *when* you are told something.
It must never change *what* you are told.

---

## Quick start — new repo

```bash
mkdir my-app && cd my-app && git init
git clone --depth 1 --branch v1.4.0 https://github.com/jonstreeter/dev-process-kit /tmp/dpk
python3 /tmp/dpk/bootstrap.py .            # add --with-ui if the project has a UI
rm -rf /tmp/dpk
```

Always clone a **release tag**, never `main`: the installer copies scripts that
run on every commit and every agent edit, so what you install should be a
version you chose, not whatever was pushed last. On Windows, use `python`
instead of `python3`, or `pwsh /tmp/dpk/bootstrap.ps1 .`.

Or hand one prompt to any agent:

> Clone tag v1.4.0 of https://github.com/jonstreeter/dev-process-kit into a temp
> dir, run its bootstrap.py against this repo (with --with-ui if it has a UI), fill in the AGENTS.md placeholders for this
> project, then read AGENTS.md and docs/dev/README.md and follow them from now
> on.

Add `--dry-run` to see what would change without writing anything.

## Quick start — existing repo

Paste this prompt into any coding agent opened in an existing repository. It
installs the kit without clobbering existing config, adapts the templates to
your stack, and runs a read-only audit of the codebase against the kit's
principles (replace `v1.4.0` with a newer release tag if available):

```text
Add dev-process-kit (release tag v1.4.0 of https://github.com/jonstreeter/dev-process-kit) to this repository, adapt it to this project, and then run a read-only codebase audit against the kit's principles.

1. Inspect the repository first
   - Identify the tech stack, directory layout, entry points, and real build/test/lint/typecheck/deploy commands.
   - Check whether the project has a UI (determines whether to pass --with-ui).
   - Check for existing files the installer touches: AGENTS.md, CLAUDE.md, .claude/settings.json, .cursor/, .kilocode/, .roo/, .pre-commit-config.yaml, .github/workflows/, and docs/dev/.

2. Install safely into this workfolder
   - Clone tag v1.4.0 of https://github.com/jonstreeter/dev-process-kit into a temporary directory outside this repo.
   - Run `bootstrap.py . --dry-run` (adding `--with-ui` if the project has a UI; use `python` on Windows or `python3` on macOS/Linux) and inspect what will be copied, merged, or skipped.
   - Run `bootstrap.py .` (without `--force` so existing files are not overwritten) and delete the temporary clone when done.

3. Adapt the kit to this project
   - Fill in `AGENTS.md` (Repo Map, First Places To Look, Canonical Commands, Search Boundaries, Deployment Reminder) from the actual codebase. If the repo already had `AGENTS.md`, `CLAUDE.md`, or other agent rules, preserve project-specific facts: keep `AGENTS.md` lean, move longer domain/architecture prose into `docs/dev/project/` overlays, and keep `CLAUDE.md` and other harness adapters as thin pointers per `docs/dev/harnesses/README.md`.
   - Fill in `docs/dev/workflows/verify.md` with the project's real typecheck, lint, and test commands.
   - Wire the `project` job in `.github/workflows/sdd.yml` (or integrate cleanly with existing CI without duplicating or breaking it) and merge `.pre-commit-config.yaml` if one already existed.
   - Populate `GUARDED` in `scripts/sdd_tripwire.py` with this project's real high-blast-radius / irreversible surfaces (auth, migrations, storage of record, public APIs/schemas, etc.).
   - Leave `docs/dev/contracts.json` uncreated unless durable specs/ADRs already exist — do not invent authority for undocumented code.
   - Verify the installation with `scripts/check_sdd_docs.py validate` and `scripts/check_sdd_docs.py status` (and run `pre-commit install` if `pre-commit` is installed).

4. Audit the existing codebase (read-only — do not edit application code)
   - Read `docs/dev/README.md`, `docs/dev/principles.md`, and the relevant review lenses in `docs/dev/reviewers/` (`architect`, `simplification-expert`, `code-reviewer`, plus `gui-ux-expert` and `accessibility-cognition-auditor` if `--with-ui` was installed).
   - Examine the existing codebase and produce a concise Adoption & Architecture Audit covering:
     a. Undocumented high-blast-radius surfaces: subsystems that would trip the escalation tripwire (auth, tenancy, persistence/migrations, public APIs/schemas, cross-module contracts) and should get baseline specs/ADRs and `contracts.json` entries before major changes.
     b. Major misalignments with kit principles: structural/boundary issues, over-engineering or duplication failing the Ponytail ladder, invented/unauthoritative limits or magic thresholds, missing validation or error handling at trust boundaries, gaps in automated verification/CI, or conflicting harness rule files.
     c. Prioritized adjustments going forward: group only necessary, high-leverage adjustments by SDD tier (Tier 1 patch, Tier 2 feature/plan, Tier 3 durable spec+plan), applying the MSW necessity test so nitpicks are excluded (list deliberately skipped items in one line each).

5. Stop and report
   - Summarize what was installed and adapted, show the `validate` and `status` results, present the audit report, and wait for my decision before starting any refactoring, specs, or plans.
```

---

## What gets installed, and why each part exists

### Layer 1 — the process (`docs/dev/`)

| Path | Why it exists | How it is invoked |
| --- | --- | --- |
| `README.md` | The flow: spec → plan → build → verify → handoff, plus the three tiers that stop the ceremony applying to everything | Read at the start of any planning, review, or verification task |
| `principles.md` | The necessity test (MSW) and the laziness ladder (Ponytail) — *how* to work, as opposed to what to work on | Read when planning, building, reviewing, or deciding whether to build at all. Deliberately **not** in `AGENTS.md`: that file is loaded every turn, and a per-turn budget spent on philosophy is a budget not spent on repo facts |
| `harnesses/` | The layering contract above, one adapter note per tool, and how to add a new one | Read when wiring a tool or when tempted to put a rule in a tool's config |
| `design-system/` (only with `--with-ui`) | Universal UI/UX principles (vendored TypeUI), the motion catalog, and a curated design reference library | Read when building, restyling, or reviewing any UI/UX surface |
| `reviewers/` | Adversarial review lenses (architecture, code, planning, simplification; GUI/UX and accessibility with `--with-ui`) | Adopted inline by any harness; spawned as subagents only if you explicitly ask |
| `workflows/` | `are-we-done`, `plan-feature`, `review-prd`, `verify`, `handhold`, `super-looper` — task recipes any tool can follow | Read directly, or wired as a slash command that *points* at the file |
| `specs/`, `plans/`, `adr/`, `handoffs/` | The durable artifacts, each with a `_TEMPLATE.md` that validates the moment it is copied | Copied by hand or by an agent; checked by `validate` |
| `contracts.json` | Optional registry mapping durable code paths → the specs and ADRs that govern them | Queried by `preflight`; enforced by hooks, pre-commit, and CI |

### Layer 2 — the capability (`scripts/`)

Every one of these is a plain CLI. No harness API, no tool-specific input. This
is what makes the kit portable.

| Command | Why it exists | How it is invoked |
| --- | --- | --- |
| `check_sdd_docs.py status` | A fresh session otherwise rediscovers the repo's state by reading it. Prints active plans with tracker progress, newest handoffs, uncommitted surface, parked branches, always-loaded token footprint, active heavy MCP servers, and session task-switch/age advisories | Start of every session — by hand, or by a harness hook |
| `check_sdd_docs.py validate` | Structural correctness of specs, plans, cross-links, archive state, optional owner `AGENTS.md` token budget, and the registry | pre-commit, CI, and the `verify` workflow |
| `check_sdd_docs.py accept-gate` | Single-command mechanical artifact verification for [`super-looper.md`](docs/dev/workflows/super-looper.md) phases (commit, handoff baton, prior archive move, tracker status, verification log, and `files:` allowlist) | Super Looper conductor between phases |
| `check_sdd_docs.py preflight <paths>` | Surfaces the contracts governing a path *before* you edit it, and writes the receipt that unblocks pre-edit gates | Before editing mapped code — by hand, or prompted by a denied edit |
| `check_sdd_docs.py impact --base <ref>` | The merge gate: mapped paths changed without a `Contract impact:` acknowledgement | CI, on both PRs and direct pushes |
| `check_sdd_docs.py progress` | Reminds you when code lands without touching an in-progress plan tracker | pre-commit (advisory; `--strict` makes it blocking) |
| `sdd_contract_hook.py` | Claude adapter: turns a hook payload into a `preflight` call | Claude Code `PreToolUse` on edit tools |
| `sdd_tripwire.py` | Reminds the agent to apply the escalation test when an edit lands on a surface that is expensive to unwind | Claude Code `PostToolUse`; `GUARDED` is yours to fill in |
| `sdd_bypass_guard.py` | Refuses commands that disable the commit gates. Pure Python — the previous shell version needed `jq` and failed open without it, on exactly the machines where it mattered | Claude Code `PreToolUse` on Bash, or `python3 scripts/sdd_bypass_guard.py "<command>"` from any wrapper |
| `sdd_subagent_guard.py` | Refuses untiered `general-purpose` subagent calls that omit an explicit `model` tier (`haiku` / `sonnet` / `opus`) and would otherwise inherit the top-tier model by default | Claude Code `PreToolUse` on `Agent\|Task`, or `python3 scripts/sdd_subagent_guard.py --type ... --model ...` |

### Layer 3 — the adapters

| File | Contents |
| --- | --- |
| `AGENTS.md` | The instruction layer most tools read: repo map, commands, boundaries, escalation tripwire, and pointers. Fill the `{{PLACEHOLDER}}`s |
| `CLAUDE.md` | One line: `@AGENTS.md` |
| `.claude/settings.json` | Hook wiring only. Merged, never overwritten, on re-bootstrap: every project hook is kept, and a kit hook is added only when its exact command is not already wired for that event |
| `.kilocode/rules/sdd.md`, `.roo/rules/sdd.md`, `.cursor/rules/sdd.mdc` | Identical pointer text. No rules of their own |

### The gates

| Gate | Applies to | Skippable? |
| --- | --- | --- |
| Harness hooks | One tool | Yes — trivially. They only move a check *earlier* |
| `.pre-commit-config.yaml` | Every commit from this machine | Yes, with `--no-verify` — which `sdd_bypass_guard.py` makes harder, not impossible |
| `.github/workflows/sdd.yml` | Every push and PR | **Only if the default branch is protected** and requires the `sdd` job to pass. Without branch protection, CI reports failures but blocks nothing |

The bypass guard is a denylist of commands, and a denylist can always be
worded around. Treat it as a reminder for agents. Branch protection plus CI is
the control.

The `Contract impact:` line is an acknowledgement, not proof: it checks that a
change to mapped code *names* the authorities it affects, not that anyone read
them. That is enough for a solo developer to keep honest records; a team that
needs proof of review should require a reviewer approval as well.

Pre-commit runs secret scanning first (gitleaks), then the standard footgun
checks, then the SDD gates. CI re-runs validation, secret scanning,
and the contract-impact acknowledgement check — on direct pushes as well as PRs, so working
solo on the default branch is not a way around it.

---

## Bootstrap options

| Option | Effect |
| --- | --- |
| `--with-ui` / `--without-ui` | Install (or leave out) the UI/UX docs, the GUI and accessibility lenses, and the *Interface Work* section of `AGENTS.md`. Off by default; remembered for updates. Repos installed before this option existed keep their UI material |
| `--python NAME` | Interpreter the Claude hooks call. Defaults to `python3` (`python` on Windows), because a hook naming a missing interpreter fails silently and turns the gate off. Remembered for updates |
| `--force` | Update: replace pure kit files; write `<file>.kit-new` beside files you customized |
| `--dry-run` | Show what would change; write nothing |

## After bootstrap (required)

1. Fill the `{{PLACEHOLDER}}` sections in `AGENTS.md`, and the commands in
   `docs/dev/workflows/verify.md`.
2. Fill the `project` job in `.github/workflows/sdd.yml` with this project's
   real lint, typecheck, and tests. The kit ships the job empty on purpose —
   guessing a stack is how a process kit starts fighting its project — but a
   repo with no real CI is the bigger problem.
3. Populate `GUARDED` in `scripts/sdd_tripwire.py` with this project's
   irreversible surfaces (migrations, auth, storage of record).
4. Register your first real contract: copy `contracts.example.json` →
   `contracts.json`. The registry is optional until you have durable specs.
5. `pre-commit install`
6. **Protect the default branch** and require the `sdd` workflow to pass
   before merge. This is the step that makes the gates real.
7. Verify:
   ```bash
   python3 scripts/check_sdd_docs.py validate
   python3 scripts/check_sdd_docs.py status
   ```

## Updating a repo that already runs the kit

Hand this to whatever agent is driving the repo:

> Update this repo's dev-process-kit to release <tag>. Clone that tag of
> https://github.com/jonstreeter/dev-process-kit to a temp dir, run
> `python <tmp>/bootstrap.py . --dry-run` from the repo root and show me the
> plan, then run it again with `--force` instead of `--dry-run`. Merge anything
> it leaves as a `.kit-new` file into my version, delete the `.kit-new` files,
> then run `python3 scripts/check_sdd_docs.py validate`. Read the kit's
> CHANGELOG between my stamped version and <tag>, and tell me what changed and
> whether anything needs action from me.

Or by hand:

```bash
git clone --depth 1 --branch <tag> https://github.com/jonstreeter/dev-process-kit /tmp/dpk
python3 /tmp/dpk/bootstrap.py . --dry-run   # see what would change
python3 /tmp/dpk/bootstrap.py . --force     # apply
```

### What `--force` does and does not touch

| | Behavior |
| --- | --- |
| Your specs, plans, ADRs, handoffs, and code | Never touched |
| Pure kit files (process docs, `scripts/`, templates, pointers) | Replaced |
| Files you customized during setup — `AGENTS.md`, `sdd_tripwire.py`, `.pre-commit-config.yaml`, `sdd.yml`, `verify.md` | **Kept.** The new version is written beside it as `<path>.kit-new` and reported for you to merge |
| `.claude/settings.json` | Hooks replaced, your permissions and env preserved |

Nothing is written when a file already matches the incoming version, so a
no-op update is quiet and re-running is safe.

Each install stamps `.dev-process-kit.json` with the kit version and revision,
your `--with-ui` and `--python` choices, and a hash of every pure kit file. An
update prints `STAMP <old> -> <new>`. `check_sdd_docs.py validate` reports
`kit-file-drift` when a pure kit file was edited in place, because the next
update would silently overwrite that edit: change it upstream instead.

## Requirements

Python 3.9+ and git. Nothing else — no `jq`, no shell assumptions, no
tool-specific runtime. 3.9 is past upstream end-of-life, but it is what macOS
ships as `/usr/bin/python3`, so the kit keeps supporting it and CI tests it.

## Maintenance model

Evolve the process here and cut a release tag (`VERSION` + `CHANGELOG.md`).
Projects hold their own copy, pinned to a tag, and re-bootstrap from a newer
tag to update.

**Why copy the scripts instead of referencing them** (as pre-commit remote
hooks or a pip package would): the whole point of layer 2 is that *any* tool,
or a human, can run `python3 scripts/check_sdd_docs.py ...` from the repo with
nothing installed. Claude's hooks, Cursor rules and plain agents all need the
file on disk. Copying has one real cost, drift, and the version pin plus the
`kit-file-drift` check address it directly.

## License

MIT — see [LICENSE](LICENSE).
