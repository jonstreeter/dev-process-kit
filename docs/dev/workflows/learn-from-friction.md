# Workflow: learn-from-friction

> **Harness-neutral workflow.** Distill user corrections, tool spin, and broken invariants into compiled assertions or targeted domain overlays. Prevents context degradation and global prompt bloat by applying the TRACE / MemPrompt / ExpeL feedback distillation pattern.

---

## 1. The Principle: Distill, Don't Bloat

State-of-the-art agent research (TRACE, MemPrompt, ExpeL) demonstrates that appending raw natural-language guidelines to global system instructions (`AGENTS.md` or system prompts) degrades agent performance. Large, unstructured prompt files lead to:
- Attention dilution and rule neglect (>50% violation rates as rule lists grow).
- Context window exhaustion on every turn, billing tokens for rules irrelevant to the active task.
- Unresolvable semantic contradictions between legacy advice and current practices.

**The Golden Rule:** Never append unvetted natural-language rules directly to `AGENTS.md`. Global instructions are a thin router and stopping gate, not a scrapbook. Every piece of friction must be distilled into either a deterministic machine check or a scoped domain overlay loaded on demand.

---

## 2. What Counts as Friction?

Friction is any signal where agent execution diverged from human expectations, process contracts, or system invariants:

1. **User Corrections:**
   - Explicit negative feedback ("Don't use `foo` here", "Always run `check_sdd_docs.py` with `-q`", "Use standard library only").
   - Course-corrections mid-task ("Stop modifying that file; it belongs to another subsystem").
2. **Tool Spinning & Wandering:**
   - Repeated failing tool calls (e.g. trying shell commands that do not exist on the platform).
   - Broad recursive directory scans or reading unrelated source files looking for context.
   - Hitting tool timeouts or retry caps without settling a claim.
3. **Broken Invariants & Tripwires:**
   - Tripping an Escalation Tripwire (touching unmapped contracts, divergent quick-fixes).
   - Regressing a previously passing test or breaking an architectural boundary.
   - Linter, typechecker, or SDD validation failures caused by missing repo conventions.

---

## 3. Atomic Distillation

Before routing or recording, distill the raw feedback or error trace into an **Atomic Rule** containing three explicit elements:

| Component | Definition | Example |
| --- | --- | --- |
| **Trigger / Condition** | The precise context, file pattern, command, or lifecycle phase where the rule applies. | "When modifying files under `scripts/*.py`..." |
| **Invariant / Constraint** | The strict directive or negative constraint. Must be unambiguous and testable. | "...do not import third-party packages; use Python 3.9+ stdlib only." |
| **Rationale** | The failure mode, broken contract, or historical reason. | "Preserves zero-dependency portable execution across all developer environments." |

### Distillation Template

```markdown
- **Trigger:** When [exact scenario, path glob, or action]
- **Constraint:** Must [mandatory action] / Must not [prohibited action]
- **Rationale:** Because [root cause, contract link, or failure mode avoided]
```

---

## 4. Scope Routing: The TRACE Priority Order

Apply the three-level priority ladder to decide where the distilled rule lives:

```
[Distilled Friction]
         │
         ├──► 1. Machine-Checkable? ──► Compile into Test / Hook (Layer 2)
         │
         └──► 2. Policy / Prose?   ──► Route to Domain Overlay (`docs/dev/project/`)
         │
         └──► [NEVER]              ──► Core `AGENTS.md` (Strictly Forbidden)
```

### Priority 1 (Primary): Compiled Enforcement (Layer 2)
If a rule can be verified by an AST check, regular expression, exit code, schema validation, or pytest assertion, **compile it into code**:
- Add a pytest case in `tests/`.
- Add a pre-commit or contract check in `scripts/`.
- Add an invariant assertion to an existing validation script.

*Why:* Deterministic code never forgets, hallucinates, or suffers from context degradation. It costs 0 prompt tokens during reasoning.

### Priority 2 (Secondary): Targeted Domain Overlay
If the rule represents architecture nuance, design philosophy, or human preference that cannot be automated with deterministic code:
- Route the rule to a targeted domain overlay under `docs/dev/project/<domain>.md` (e.g. `docs/dev/project/installer.md`, `docs/dev/project/cli.md`).
- Ensure the overlay is mapped in `contracts.json` or referenced in `docs/dev/README.md`.
- Workers load the overlay **only** when touching the mapped domain (via `check_sdd_docs.py preflight` or context packs).

*Why:* Context is paid for only when actively relevant to the files being edited.

### Failure-to-Layer Routing

Before distilling a lesson, match the failure symptom to the kit layer that owns the fix — do not patch a weak check or a starved context pack with prose:

| Symptom | Root layer | Where the fix belongs |
| --- | --- | --- |
| Agent couldn't find contracts, signatures, or tools | Harness (context/tools) | `CONTEXT PACK`, `contracts.json`, or `docs/dev/project/` overlay |
| Agent repeated an already-disproven approach | Harness (memory) | Handoff `## Dead ends (do not retry)` / `dead_ends:` in `CONTEXT PACK` |
| Agent touched forbidden paths or ignored a prose rule | Harness (walls) | Layer 2 test, pre-commit hook, or `scripts/` guard |
| Agent reported "done" without proof or weakened a test | Loop (verification) | Stricter `verify:` command, red-first regression test, or `accept-gate` |
| Retries burned budget on the same error | Loop (exits) | Stall exit (`expected` vs `saw` + halt on identical failure) |
| One phase broke multiple unrelated subsystems | Plan (scope/grain) | Split tracker rows where things fail separately |

### The Forbidden Anti-Pattern: Core `AGENTS.md` Bloat
Do not add domain rules, library preferences, or procedural reminders to `AGENTS.md` or `CLAUDE.md`. `AGENTS.md` is strictly limited to:
- The repo map.
- First places to look & canonical commands.
- The two stopping rules (contract preflight, escalation tripwire).
- One-line pointers to workflows and overlays.

---

## 5. Deduplication & Conflict Resolution

Rules accumulate and rot unless actively managed. Whenever recording distilled friction:

1. **Semantic Search & Deduplication:**
   - Check existing overlays and test suites for existing rules covering the same condition.
   - If an existing rule already addresses the problem, sharpen its trigger or strengthen its test assertion rather than creating a duplicate entry.
2. **Conflict Resolution:**
   - If a new correction contradicts an existing overlay rule (e.g. legacy: "Use library X", new: "Do not use library X"):
     - Halt and clarify if the contradiction is ambiguous.
     - If the correction supersedes the old rule, delete or update the obsolete rule in the overlay.
     - Never keep contradictory instructions active simultaneously.
3. **Pruning Stale Rules & Model-Upgrade Decay Check:**
   - When a prose rule in an overlay is successfully compiled into a deterministic test or hook, prune the prose rule from the overlay.
   - Periodically review domain overlays during milestone cleanups to retire rules rendered obsolete by refactoring.
   - **Model-Upgrade Decay Check:** Rules and hooks encode bets about model weaknesses that go stale when the primary model upgrades. On a major model upgrade, audit `docs/dev/project/` overlays and custom hooks on a branch: identify which weakness each rule was added for, test removing it against your test suite and representative tasks, and delete any rule whose removal performs the same or better (keep and document why if worse).

---

## 6. Invocation & Linkage

### How Humans Trigger This Workflow
- Harness slash command: `/learn`
- Natural language prompt: "Learn from this friction", "Remember this correction", or "Record this invariant".
- Running the CLI directly:
  ```bash
  python scripts/check_sdd_docs.py record-friction --trigger "<condition>" --rule "<constraint>" --overlay docs/dev/project/<domain>.md --write
  ```

### How Agents Trigger This Workflow
Agents should initiate friction distillation autonomously in three scenarios:
1. **Immediately After User Correction:** Once the immediate fix is verified, ask: "Should I distill this correction into a test assertion or a domain overlay under `docs/dev/project/`?"
2. **During Handoff Creation:** If a task encountered tool loops or tripwire stops, record the root cause in the handoff under `## Parked discoveries / Friction log`.
3. **During Conductor Retrospectives:** After a Super Looper phase completes with non-zero retries, distill the friction before archiving the plan.

### Execution Procedure

1. **Acknowledge the friction:** Identify the exact trigger and root failure.
2. **Distill:** Write the 3-part tuple (Trigger, Constraint, Rationale).
3. **Assess machine-checkability:**
   - Can this be a unit test? If yes, write the test first.
   - Can this be a hook? If yes, add to `scripts/` or pre-commit.
4. **If prose is necessary:**
   - Identify the affected domain overlay (`docs/dev/project/<domain>.md`).
   - Run `check_sdd_docs.py record-friction` or edit the overlay cleanly.
5. **Verify hygiene:**
   - Ensure the modified file ends with a single newline and has zero trailing whitespace.
   - Run `python scripts/check_sdd_docs.py validate` to verify process compliance.
