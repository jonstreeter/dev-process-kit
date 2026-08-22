"""Block mapped Claude Edit/Write calls until contract authorities are acknowledged."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

VALIDATOR_PATH = Path(__file__).with_name("check_sdd_docs.py")
VALIDATOR_SPEC = importlib.util.spec_from_file_location(
    "sdd_contract_validator", VALIDATOR_PATH
)
assert VALIDATOR_SPEC and VALIDATOR_SPEC.loader
validator = importlib.util.module_from_spec(VALIDATOR_SPEC)
sys.modules[VALIDATOR_SPEC.name] = validator
VALIDATOR_SPEC.loader.exec_module(validator)


def evaluate(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("hook_event_name") != "PreToolUse":
        return {}
    if payload.get("tool_name") not in {"Edit", "Write"}:
        return {}
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return {}
    file_path = tool_input.get("file_path")
    cwd = payload.get("cwd")
    if not isinstance(file_path, str) or not isinstance(cwd, str):
        return {}
    domains = validator.preflight_paths(Path(cwd), [file_path])
    if not domains:
        return {}
    required = [
        authority["path"]
        for domain in domains
        for authority in domain["authorities"]
        if authority["role"] in {"contract", "refines"}
    ]
    acknowledged = tool_input.get("contract_authorities_acknowledged", [])
    if isinstance(acknowledged, list) and set(required) <= set(acknowledged):
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
            }
        }
    message = (
        "Contract preflight required before this mapped edit. Run "
        f"`python scripts/check_sdd_docs.py preflight {file_path}` and read or "
        "acknowledge every current authority:\n" + "\n".join(required)
    )
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
        },
        "systemMessage": message,
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        response = evaluate(payload)
        if response:
            print(json.dumps(response))
    except (OSError, ValueError, TypeError):
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
