"""Focused tests for the blocking contract pre-edit adapter."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HOOK_PATH = Path(__file__).parents[1] / "scripts" / "sdd_contract_hook.py"
SPEC = importlib.util.spec_from_file_location("sdd_contract_hook", HOOK_PATH)
assert SPEC and SPEC.loader
hook = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = hook
SPEC.loader.exec_module(hook)


def _root(tmp_path: Path) -> Path:
    authority = "docs/dev/specs/2026-08-09-contract-design.md"
    path = tmp_path / authority
    path.parent.mkdir(parents=True)
    path.write_text(
        "# Contract\n\n**Status:** Draft\n**Plan:** _(not yet written)_\n",
        encoding="utf-8",
    )
    registry = {
        "version": 1,
        "domains": [
            {
                "id": "example-domain",
                "summary": "Example.",
                "paths": ["backend/example/**"],
                "authorities": [{"path": authority, "role": "contract"}],
            }
        ],
    }
    registry_path = tmp_path / "docs/dev/contracts.json"
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    return tmp_path


def test_mapped_edit_is_denied_with_exact_authority_context(tmp_path: Path):
    response = hook.evaluate(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "cwd": str(_root(tmp_path)),
            "tool_input": {"file_path": "backend/example/new.py"},
        }
    )
    assert response["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "docs/dev/specs/2026-08-09-contract-design.md" in response["systemMessage"]


def test_acknowledged_mapped_edit_is_allowed(tmp_path: Path):
    response = hook.evaluate(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "cwd": str(_root(tmp_path)),
            "tool_input": {
                "file_path": "backend/example/new.py",
                "contract_authorities_acknowledged": [
                    "docs/dev/specs/2026-08-09-contract-design.md"
                ],
            },
        }
    )
    assert response["hookSpecificOutput"]["permissionDecision"] == "allow"


def test_unmapped_or_malformed_payload_is_noop(tmp_path: Path):
    root = _root(tmp_path)
    assert hook.evaluate({}) == {}
    assert (
        hook.evaluate(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Edit",
                "cwd": str(root),
                "tool_input": {"file_path": "README.md"},
            }
        )
        == {}
    )
