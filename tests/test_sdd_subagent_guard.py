"""Tests for the harness-neutral subagent model-tier guard."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sdd_subagent_guard.py"
SPEC = importlib.util.spec_from_file_location("sdd_subagent_guard", SCRIPT)
assert SPEC and SPEC.loader
guard = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = guard
SPEC.loader.exec_module(guard)


def test_untiered_general_purpose_is_blocked() -> None:
    assert guard.check("general-purpose", None) is not None
    assert guard.check("general-purpose", "") is not None
    assert guard.check(None, None) is not None
    assert guard.check("", "") is not None


@pytest.mark.parametrize("model", ["haiku", "sonnet", "opus", "claude-sonnet-4-5"])
def test_explicit_model_tier_is_allowed(model: str) -> None:
    assert guard.check("general-purpose", model) is None
    assert guard.check(None, model) is None


def test_named_specialized_subagent_is_allowed_without_inline_model() -> None:
    """A custom agent in .claude/agents/ or a built-in specialized type defines its own model."""
    assert guard.check("Explore", None) is None
    assert guard.check("code-reviewer", None) is None


@pytest.mark.parametrize("tool_name", ["Agent", "Task"])
def test_hook_payload_denies_untiered_general_purpose(monkeypatch, tool_name: str) -> None:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": {
            "subagent_type": "general-purpose",
            "prompt": "Implement phase 1",
        },
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert guard.main(["sdd_subagent_guard.py"]) == 0
    decision = json.loads(out.getvalue())["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "sonnet" in decision["permissionDecisionReason"]
    assert "haiku" in decision["permissionDecisionReason"]


def test_hook_payload_allows_explicit_model(monkeypatch) -> None:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Agent",
        "tool_input": {
            "subagent_type": "general-purpose",
            "model": "sonnet",
            "prompt": "Implement phase 1",
        },
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert guard.main(["sdd_subagent_guard.py"]) == 0
    assert out.getvalue() == ""


def test_non_subagent_tools_are_ignored() -> None:
    assert (
        guard.evaluate(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "ls"},
            }
        )
        == {}
    )


def test_malformed_payload_is_silent(monkeypatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert guard.main(["sdd_subagent_guard.py"]) == 0
    assert out.getvalue() == ""


def test_cli_flags_work_for_non_hook_harnesses(capsys) -> None:
    assert guard.main(["sdd_subagent_guard.py", "--type", "general-purpose"]) == 1
    assert "sonnet" in capsys.readouterr().err
    assert (
        guard.main(
            ["sdd_subagent_guard.py", "--type", "general-purpose", "--model", "sonnet"]
        )
        == 0
    )

