# Workflow: verify

> **Harness-neutral workflow.** Run the full verification loop: static checks and tests. In Claude this is the `verify` skill; in other harnesses, read and follow this file directly. Prefer concise wrapper scripts that write full logs to disk and print only the useful summary, if this project has them.

## Instructions

Run all verification checks in order. Stop and report on the first BLOCKER. Summarize all warnings at the end. Adapt the exact commands to this project's stack from AGENTS.md "Canonical Commands"; the shape below is the contract.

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
- Report coverage if `--cov` flag is available

### Report format

```
VERIFICATION REPORT
===================
Typecheck:  PASS / FAIL (N errors)
Lint:       PASS / WARN (N warnings)
Tests:      PASS / FAIL (N failed, N passed)

BLOCKERS:
- [list any blocking issues with file:line references]

WARNINGS:
- [list any non-blocking issues]

STATUS: READY TO COMMIT / BLOCKED
```

Do not commit or push if STATUS is BLOCKED. Fix blockers first.
