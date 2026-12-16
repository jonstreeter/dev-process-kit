# Workflow: verify

> **Harness-neutral workflow.** Run the full verification loop: static checks and tests. In Claude this is the `verify` skill; in other harnesses, read and follow this file directly. Prefer concise wrapper scripts or quiet runner flags (`-q`, `--tb=short`) that write full logs to disk and print only the useful summary, and prefer headless CLI test runners (e.g. `npx playwright test`) over interactive browser MCP servers (`browsermcp`) so verification does not bloat context on every turn.

## Instructions

Run `python3 scripts/check_sdd_docs.py status` first to confirm which plan
this work belongs to, then run all verification checks in order. Stop and report on the first BLOCKER. Summarize all warnings at the end. Adapt the exact commands to this project's stack from AGENTS.md "Canonical Commands"; the shape below is the contract.

### Static checks

```bash
<typecheck command for this project>
<lint command for this project>
```
- Zero type errors required to pass — any error is a BLOCKER
- Zero lint errors required to pass; warnings are noted but do not block

### Tests

```bash
<test command for this project>
```
- All tests must pass
- Any test failure is a BLOCKER
- For bug fixes, confirm the new regression check failed before the fix (red → green), not only that the suite passes after
- Report coverage if `--cov` flag is available

### Process checks

```bash
python3 scripts/check_sdd_docs.py validate
```
- SDD artifact and contract-registry structure. Any violation is a BLOCKER.
- If the change touched a mapped contract path, confirm the plan tracker and
  verification log were updated. `python3 scripts/check_sdd_docs.py progress`
  reports this for staged changes.

### Report format

```
VERIFICATION REPORT
===================
Typecheck:  PASS / FAIL (N errors)
Lint:       PASS / WARN (N warnings)
Tests:      PASS / FAIL (N failed, N passed)
SDD docs:   PASS / FAIL (N violations)

BLOCKERS:
- [list any blocking issues with file:line references]

WARNINGS:
- [list any non-blocking issues]

STATUS: READY TO COMMIT / BLOCKED
```

Do not commit or push if STATUS is BLOCKED. Fix blockers first.

> **Project extension:** if `docs/dev/project/workflows/verify.md` exists, read it after this file. It adds project facts and never overrides this file.
