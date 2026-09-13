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
git clone --depth 1 https://github.com/jonstreeter/dev-process-kit /tmp/dpk
python /tmp/dpk/bootstrap.py .
rm -rf /tmp/dpk
```

On Windows, `pwsh /tmp/dpk/bootstrap.ps1 .` wraps the same installer.

Or hand one prompt to any agent:

> Clone https://github.com/jonstreeter/dev-process-kit into a temp dir, run its
> bootstrap.py against this repo, fill in the AGENTS.md placeholders for this
> project, then read AGENTS.md and docs/dev/README.md and follow them from now
> on.

Add `--dry-run` to see what would change without writing anything.

---

## What gets installed, and why each part exists

### Layer 1 — the process (`docs/dev/`)

| Path | Why it exists | How it is invoked |
| --- | --- | --- |
| `README.md` | The flow: spec → plan → build → verify → handoff, plus the three tiers that stop the ceremony applying to everything | Read at the start of any planning, review, or verification task |
| `principles.md` | The necessity test (MSW) and the laziness ladder (Ponytail) — *how* to work, as opposed to what to work on | Read when planning, building, reviewing, or deciding whether to build at all. Deliberately **not** in `AGENTS.md`: that file is loaded every turn, and a per-turn budget spent on philosophy is a budget not spent on repo facts |
| `harnesses/` | The layering contract above, one adapter note per tool, and how to add a new one | Read when wiring a tool or when tempted to put a rule in a tool's config |
| `design-system/fundamentals/` | Universal UI/UX principles (vendored TypeUI) and curated design reference library | Read when building, restyling, or reviewing any UI/UX surface |
| `reviewers/` | Adversarial review lenses (architecture, code, planning, simplification, GUI/UX, accessibility) | Adopted inline by any harness; spawned as subagents only if you explicitly ask |
| `workflows/` | `plan-feature`, `review-prd`, `verify` — task recipes any tool can follow | Read directly, or wired as a slash command that *points* at the file |
| `specs/`, `plans/`, `adr/`, `handoffs/` | The durable artifacts, each with a `_TEMPLATE.md` that validates the moment it is copied | Copied by hand or by an agent; checked by `validate` |
| `contracts.json` | Optional registry mapping durable code paths → the specs and ADRs that govern them | Queried by `preflight`; enforced by hooks, pre-commit, and CI |

### Layer 2 — the capability (`scripts/`)

Every one of these is a plain CLI. No harness API, no tool-specific input. This
is what makes the kit portable.

| Command | Why it exists | How it is invoked |
| --- | --- | --- |
| `check_sdd_docs.py status` | A fresh session otherwise rediscovers the repo's state by reading it. Prints active plans with tracker progress, newest handoffs, uncommitted surface | Start of every session — by hand, or by a harness hook |
| `check_sdd_docs.py validate` | Structural correctness of specs, plans, cross-links, archive state, and the registry | pre-commit, CI, and the `verify` workflow |
| `check_sdd_docs.py preflight <paths>` | Surfaces the contracts governing a path *before* you edit it, and writes the receipt that unblocks pre-edit gates | Before editing mapped code — by hand, or prompted by a denied edit |
| `check_sdd_docs.py impact --base <ref>` | The merge gate: mapped paths changed without a `Contract impact:` acknowledgement | CI, on both PRs and direct pushes |
| `check_sdd_docs.py progress` | Reminds you when code lands without touching an in-progress plan tracker | pre-commit (advisory; `--strict` makes it blocking) |
| `sdd_contract_hook.py` | Claude adapter: turns a hook payload into a `preflight` call | Claude Code `PreToolUse` on edit tools |
| `sdd_tripwire.py` | Reminds the agent to apply the escalation test when an edit lands on a surface that is expensive to unwind | Claude Code `PostToolUse`; `GUARDED` is yours to fill in |
| `sdd_bypass_guard.py` | Refuses commands that disable the commit gates. Pure Python — the previous shell version needed `jq` and failed open without it, on exactly the machines where it mattered | Claude Code `PreToolUse` on Bash, or `python scripts/sdd_bypass_guard.py "<command>"` from any wrapper |

### Layer 3 — the adapters

| File | Contents |
| --- | --- |
| `AGENTS.md` | The instruction layer most tools read: repo map, commands, boundaries, escalation tripwire, and pointers. Fill the `{{PLACEHOLDER}}`s |
| `CLAUDE.md` | One line: `@AGENTS.md` |
| `.claude/settings.json` | Hook wiring only. Merged, never overwritten, on re-bootstrap |
| `.kilocode/rules/sdd.md`, `.roo/rules/sdd.md`, `.cursor/rules/sdd.mdc` | Identical pointer text. No rules of their own |

### The gates

| Gate | Applies to | Skippable? |
| --- | --- | --- |
| Harness hooks | One tool | Yes — trivially. They only move a check *earlier* |
| `.pre-commit-config.yaml` | Every commit from this machine | Yes, with `--no-verify` — which `sdd_bypass_guard.py` refuses |
| `.github/workflows/sdd.yml` | Every push and PR | **No.** This is the one the kit actually relies on |

Pre-commit runs secret scanning first (gitleaks), then the standard footgun
checks, then the SDD gates. CI re-runs validation, the tests, secret scanning,
and the contract-impact gate — on direct pushes as well as PRs, so working
solo on the default branch is not a way around it.

---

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
6. Verify:
   ```bash
   python scripts/check_sdd_docs.py validate
   python -m pytest tests -q
   python scripts/check_sdd_docs.py status
   ```

## Updating a repo that already runs the kit

Hand this to whatever agent is driving the repo:

> Update this repo's dev-process-kit to the latest version. Clone
> https://github.com/jonstreeter/dev-process-kit to a temp dir, run
> `python <tmp>/bootstrap.py . --dry-run` from the repo root and show me the
> plan, then run it again with `--force` instead of `--dry-run`. Merge anything
> it leaves as a `.kit-new` file into my version, delete the `.kit-new` files,
> then run `python scripts/check_sdd_docs.py validate` and
> `python -m pytest tests -q`. Read the kit's CHANGELOG and tell me what
> changed and whether anything needs action from me.

Or by hand:

```bash
git clone --depth 1 https://github.com/jonstreeter/dev-process-kit /tmp/dpk
python /tmp/dpk/bootstrap.py . --dry-run   # see what would change
python /tmp/dpk/bootstrap.py . --force     # apply
```

### What `--force` does and does not touch

| | Behavior |
| --- | --- |
| Your specs, plans, ADRs, handoffs, and code | Never touched |
| Pure kit files (process docs, `scripts/`, templates, pointers, tests) | Replaced |
| Files you customized during setup — `AGENTS.md`, `sdd_tripwire.py`, `.pre-commit-config.yaml`, `sdd.yml`, `verify.md` | **Kept.** The new version is written beside it as `<path>.kit-new` and reported for you to merge |
| `.claude/settings.json` | Hooks replaced, your permissions and env preserved |

Nothing is written when a file already matches the incoming version, so a
no-op update is quiet and re-running is safe.

Each install stamps `.dev-process-kit.json` with the kit revision, and an
update prints `STAMP <old> -> <new>` so you can see what a repo moved between.

## Requirements

Python 3.9+ and git. Nothing else — no `jq`, no shell assumptions, no
tool-specific runtime.

## Maintenance model

Evolve the process here. Projects hold their own copy; re-bootstrap to pull
improvements. New projects always get latest at bootstrap time.

## License

MIT — see [LICENSE](LICENSE).
