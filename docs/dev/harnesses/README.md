# Harness adapters

A **harness** is whatever is driving the work: Claude Code, Codex, Kilo, Roo,
Cursor, Aider, Zoo Coder, a future tool, or a human with an editor. This
directory holds one small adapter per harness, and defines what an adapter is
allowed to be.

## The three layers

The kit is deliberately split so that no harness owns any rule.

| Layer | Lives in | Nature | Who can use it |
| --- | --- | --- | --- |
| **1. Process** | `docs/dev/**.md` | Prose. The flow, the lenses, the escalation rules. | Anything that can read a file |
| **2. Capability** | `scripts/*.py` | Plain CLI. Validation, preflight, status, gates. | Anything that can run Python |
| **3. Adapter** | `.claude/`, `.kilocode/`, `.cursor/`, … | A pointer, plus optional automation that calls layer 2. | One harness each |

The rule that keeps this honest: **an adapter may not contain a rule that does
not exist in layer 1, and may not implement logic that belongs in layer 2.**
If you find yourself explaining the process inside a harness config file, that
content is in the wrong layer. Move it to `docs/dev/`, and leave a pointer.

Why it matters: every proprietary automation surface — Claude's hooks, Cursor's
rules, Kilo's modes — is a place where the process can quietly fork. Once two
harnesses disagree about the rules, the repo has no process, it has two. Layer 2
exists so that "run the gate" means the same thing everywhere, and layer 3 stays
too thin to drift.

## Harnesses, loops, and durable state

Recent industry discussions often describe modern agentic architectures in terms
of "harnesses", "loops", and "graphs" — contrasting them with prompt-only
workflows. The kit embodies these concepts directly in portable, file-backed
artifacts:

| Industry concept | Kit implementation | Why it is built this way |
| --- | --- | --- |
| **Harness** | The three-layer architecture + thin adapters | The harness drives execution and holds tooling hooks, but owns zero process rules. Rules live in Layer 1 prose; deterministic logic lives in Layer 2 Python. Switching harnesses never forks the process. |
| **Inner Loop (Agentic coding)** | [`../workflows/super-looper.md`](../workflows/super-looper.md) + verify/remediate | Bounded context pack → single fresh worker → deterministic verification → remediation. One task at a time; no context haze. |
| **Middle Loop (Developer steering)** | [`../workflows/handhold.md`](../workflows/handhold.md) + review lenses | The human steers via the five-line handhold block (`d`, `dd`, `p`) and specialist review lenses before code is written. |
| **Outer Loop (Product / Market)** | Specs, plans, ADRs, closeout | Captures user requirements, architectural decisions, and post-ship feedback for subsequent spec cycles. |
| **Durable State** | Markdown artifacts + contracts | State lives in files on disk (`specs/`, `plans/`, `handoffs/`, `contracts.json`), never in the conversational memory of an LLM. Fresh sessions resume instantly without drift. |
| **Verification & Evals** | `scripts/check_sdd_docs.py` (`validate`, `preflight`, `accept-gate`, `impact`) | Deterministic CLI checks and runnable test suites, not model self-grading. |

Prompt engineering is not dead, but the leverage has shifted from clever phrasing
to the systems surrounding the model: harness architecture, verified iterative
loops, deterministic gates, and durable state. As Andrew Ng observes regarding
agentic workflows, real products iterate across nested loops (agentic coding loop
→ developer steering loop → external feedback loop). The kit is engineered so
that each loop operates at its natural frequency with clear boundaries between
them.

## What every harness must do

This is the conformance contract. It is five items, all satisfiable by a tool
that can only read files and run commands.

1. **Read the process.** Start planning, review, and verification work from
   `docs/dev/README.md`.
2. **Load state before acting.** Run `python3 scripts/check_sdd_docs.py status`
   at the start of a session. It prints the active plans and their tracker
   progress, the newest handoff notes, and the uncommitted surface — the things
   a fresh session would otherwise rediscover by reading the repo.
3. **Preflight mapped code.** Before editing a path governed by
   `docs/dev/contracts.json`, run
   `python3 scripts/check_sdd_docs.py preflight <paths>` and read what it
   returns. This also writes the receipt that unblocks harnesses with a
   pre-edit gate.
4. **Never bypass the commit gates.** No `--no-verify`, no `SKIP=`, no
   disabling hooks. If a gate is wrong, change the gate in its own commit.
5. **Offer the handhold block.** When it is on (the user asked, or the harness
   has no next-step display of its own), every response that touches code, docs,
   tests, or git carries the five-line block from
   [`../workflows/handhold.md`](../workflows/handhold.md): position, one next
   action, the step after, whether input is needed or what is being monitored,
   and the worktree verdict. **Input** gates the `d` shortcut: append
   "— reply `d`" only when the agent is waiting for the user and `d` can
   trigger **Do next**; omit it while a process is being monitored. The block is what makes the
   process legible to the person driving, not only to the tool, and its
   one-key replies (`d`, `dd`, `p`) let them act without retyping.

## Automation is a convenience, never the guarantee

Some harnesses can enforce items 2–4 automatically; most cannot, and a human
committing by hand certainly cannot. So the kit never relies on that:

- **The real gates are `pre-commit` and CI.** Both run the same layer-2 scripts,
  both apply to every harness and every human equally, and CI cannot be skipped
  from a workstation.
- **Harness automation only moves a gate earlier.** Claude Code's pre-edit hook
  catches a contract violation before the edit rather than at commit time. That
  is a better experience, not a different rule. A harness without hooks reaches
  the same verdict a few minutes later.

Judge an adapter by that standard: if switching harnesses changes *when* you get
told, fine. If it changes *what you are told*, the adapter is wrong.

## Workflows that need a second session

Everything in the conformance contract is satisfiable by a tool that can read
files and run commands. One workflow asks for more:
[`../workflows/super-looper.md`](../workflows/super-looper.md) drives an
approved plan one phase at a time, each phase in a **fresh** worker session, so
that phase 9 is not reasoned about through the residue of phases 1–8.

That capability is not part of conformance, because a harness without it is
still fully spec-driven — it just builds long plans by hand. The rule is that a
harness which cannot spawn a fresh session must **refuse the workflow and say
so**, not approximate it by running every phase in the one session it has. An
approximation still emits `PHASE RESULT` and still looks like the workflow ran,
which is worse than not having it.

Where a harness offers slash commands, skills, or named agents, those may be
wired to this workflow — as pointers to the file, carrying no rules of their
own, exactly like every other adapter.

## Model capability tiers and session hygiene

Every harness that spawns subagents or manages long sessions follows the same
layer-1 cost rules (enforced early by `scripts/sdd_subagent_guard.py` and
surfaced by `scripts/check_sdd_docs.py status`):

| Tier | Role | Example model mapping |
| --- | --- | --- |
| `fast` | Narrow read-only scouting, mechanical checks, log summaries | `haiku` / mini |
| `worker` | Default for [`../workflows/super-looper.md`](../workflows/super-looper.md) phase workers and bounded coding | `sonnet` / standard |
| `deep` | Spec/architecture design, adversarial synthesis, hard-block root-cause diagnosis | `opus` / frontier |

Never spawn a `general-purpose` subagent without an explicit model tier, and
never spawn a subagent just to run `rg` or read files. When switching tasks,
parking a branch, or finishing a workflow, start a fresh session (`/clear` or
new chat) and run `python3 scripts/check_sdd_docs.py status --reset-session` so
prior conversation history is not billed on every turn of the new task.

## The pointer marker

Markdown files in a harness's agent or skill directories (`.claude/agents/`,
`.claude/skills/`, `.kilo/agents/`, `.kilocode/agents/`, `.roo/agents/`) must be
pointers, and say so with exactly one marker line on its own:

```markdown
<!-- dev-process-kit:pointer docs/dev/workflows/verify.md -->
```

The path is repo-relative, starts with `docs/dev/`, ends in `.md`, must exist,
and must not be under `docs/dev/project/` — point at the kit file, which links
to its overlay. `check_sdd_docs.py validate` reports `copied-harness-doc` for a
file with no marker, more than one, or a bad target. The marker cannot prove a
file holds no copied rules; it makes the intent explicit and keeps the target
honest.

## Adapters in this repo

| Harness | Adapter file | What it does |
| --- | --- | --- |
| Any tool reading `AGENTS.md` (Codex, Cursor, Aider, Zed, …) | `AGENTS.md` | Pointer only. This is the default path. |
| Claude Code | `CLAUDE.md` → `AGENTS.md`, `.claude/settings.json` | Pointer, plus hooks that call layer-2 scripts early |
| Kilo Code | `.kilocode/rules/sdd.md` | Pointer only |
| Roo Code | `.roo/rules/sdd.md` | Pointer only |
| Cursor | `.cursor/rules/sdd.mdc` | Pointer only |
| Human / anything else | `docs/dev/README.md` | Read it; run the same commands |

See [`claude.md`](claude.md) for the one adapter with real automation, and what
it is and is not allowed to do.

## Adding a harness

1. Create its native rules file.
2. Put a pointer in it — the wording in the per-harness adapters here is a fine
   starting point. Nothing else.
3. If the harness has an automation surface, wire it to *existing* layer-2
   commands. If you need behavior that does not exist yet, add it to
   `scripts/` as a subcommand first, so every other harness gains it too.
4. Add a row to the table above.

If step 3 tempts you to write harness-specific logic, that is the signal that
layer 2 is missing something. Fix it there.
