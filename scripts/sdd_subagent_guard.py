"""Refuse untiered general-purpose subagent spawns that silently inherit the top-tier model.

Harness-neutral in two ways:

* As a CLI -- ``python3 scripts/sdd_subagent_guard.py --type general-purpose [--model sonnet]``
  returns non-zero with an explanation when no model tier was chosen. Any
  harness, wrapper, or conductor script can call this; it needs only Python.
* As a Claude Code PreToolUse hook on ``Agent|Task`` -- reads the payload on
  stdin and emits a deny decision when a ``general-purpose`` (or untyped)
  subagent is spawned without an explicit ``model`` field.

Why this exists: spawning a ``general-purpose`` subagent without a ``model``
parameter defaults to inheriting the parent session's frontier model, paying
full system-prompt, ``AGENTS.md``, and MCP tool-schema overhead at the highest
rate for bounded phase implementation or simple file lookups. Requiring an
explicit model parameter forces the caller to pick the right capability tier
(``haiku`` for scouting/checks, ``sonnet`` for Super Looper phase workers, or
``opus`` when deep reasoning is genuinely required).
"""

from __future__ import annotations

import argparse
import json
import sys

SUBAGENT_TOOLS = {"Agent", "Task", "dispatch_agent", "invoke_subagent"}
UNTIERED_TYPES = {"", "general-purpose"}

REASON = (
    "Blocked: spawning a general-purpose subagent without an explicit `model` "
    "inherits the parent's top-tier model by default.\n"
    "Pass an explicit `model` matching the task's capability tier:\n"
    '  - `model: "haiku"` (fast) — narrow scouting, mechanical checks, or log summaries\n'
    '  - `model: "sonnet"` (worker) — default for Super Looper phase workers and bounded coding\n'
    '  - `model: "opus"` (deep) — only when architecture design, adversarial review, or a hard block requires it\n'
    "If you only need to search or read files, run `rg` and read files directly in "
    "this session instead of spawning a subagent."
)


def check(subagent_type: str | None, model: str | None) -> str | None:
    """Return an explanation if the subagent spawn lacks a required model tier."""
    normalized_type = (subagent_type or "").strip().lower()
    normalized_model = (model or "").strip()
    if normalized_model:
        return None
    if normalized_type in UNTIERED_TYPES:
        return REASON
    return None


def evaluate(payload: object) -> dict:
    """Evaluate a PreToolUse hook payload."""
    if not isinstance(payload, dict) or payload.get("hook_event_name") != "PreToolUse":
        return {}
    if payload.get("tool_name") not in SUBAGENT_TOOLS:
        return {}
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return {}
    subagent_type = tool_input.get("subagent_type") or tool_input.get("TypeName")
    model = tool_input.get("model") or tool_input.get("Model")
    reason = check(
        subagent_type if isinstance(subagent_type, str) else None,
        model if isinstance(model, str) else None,
    )
    if not reason:
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def main(argv: list[str] | None = None) -> int:
    args_list = sys.argv[1:] if argv is None else argv[1:]
    if args_list:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--type", dest="subagent_type", default="general-purpose")
        parser.add_argument("--model", default="")
        parsed = parser.parse_args(args_list)
        reason = check(parsed.subagent_type, parsed.model)
        if reason:
            print(reason, file=sys.stderr)
            return 1
        return 0

    try:
        payload = json.load(sys.stdin)
    except Exception:  # A hook bug must not break the session.
        return 0
    response = evaluate(payload)
    if response:
        print(json.dumps(response))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

