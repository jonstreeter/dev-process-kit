"""Tests for the portable installer.

The merge path is tested hardest: `.claude/settings.json` also holds the user's
permissions and environment, so an installer that overwrites it turns "pull kit
improvements" into "lose your local config".
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "bootstrap.py"
SPEC = importlib.util.spec_from_file_location("dpk_bootstrap", SCRIPT)
assert SPEC and SPEC.loader
bootstrap = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = bootstrap
SPEC.loader.exec_module(bootstrap)


def test_installs_the_expected_surface(tmp_path: Path) -> None:
    assert bootstrap.main([str(tmp_path)]) == 0
    for expected in (
        "AGENTS.md",
        "CLAUDE.md",
        "docs/dev/README.md",
        "docs/dev/principles.md",
        "docs/dev/workflows/handhold.md",
        "docs/dev/workflows/super-looper.md",
        "docs/dev/harnesses/README.md",
        "docs/dev/adr/_TEMPLATE.md",
        "docs/dev/handoffs/_TEMPLATE.md",
        "scripts/check_sdd_docs.py",
        "scripts/sdd_bypass_guard.py",
        ".claude/settings.json",
        ".kilocode/rules/sdd.md",
        ".roo/rules/sdd.md",
        ".cursor/rules/sdd.mdc",
        ".pre-commit-config.yaml",
        ".github/workflows/sdd.yml",
        "docs/dev/design-system/fundamentals/README.md",
        "docs/dev/design-system/motion/README.md",
        "docs/dev/design-system/motion/libraries-dev.md",
        "docs/dev/design-system/motion/transitions-dev.md",
        "docs/dev/reviewers/gui-ux-expert.md",
        "docs/dev/reviewers/accessibility-cognition-auditor.md",
    ):
        assert (tmp_path / expected).is_file(), expected

    handhold = (tmp_path / "docs/dev/workflows/handhold.md").read_text(
        encoding="utf-8"
    )
    assert "## Shortcuts" in handhold
    assert 'append "— reply `d`" only when Input is needed' in handhold
    assert "not needed — awaiting/monitoring a process" in handhold
    # The two workflows are wired to each other; installing one without the
    # hand-off text leaves the build loop unreachable from the compass.
    assert "super-looper.md" in handhold

    looper = (tmp_path / "docs/dev/workflows/super-looper.md").read_text(
        encoding="utf-8"
    )
    assert "CONTEXT PACK" in looper
    assert "PHASE RESULT" in looper
    assert "cannot spawn a fresh worker session, refuse" in looper
