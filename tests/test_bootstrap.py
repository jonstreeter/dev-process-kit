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
    ):
        assert (tmp_path / expected).is_file(), expected


def test_archive_directories_carry_a_gitkeep(tmp_path: Path) -> None:
    """Empty directories do not survive a clone."""
    bootstrap.main([str(tmp_path)])
    for rel in bootstrap.KEEP_DIRS:
        assert (tmp_path / rel / ".gitkeep").is_file(), rel


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    assert bootstrap.main([str(tmp_path), "--dry-run"]) == 0
    assert not (tmp_path / "AGENTS.md").exists()
    assert not (tmp_path / ".dev-process-kit.json").exists()


def test_rerun_skips_existing_files(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    (tmp_path / "AGENTS.md").write_text("# my filled-in version\n", encoding="utf-8")
    bootstrap.main([str(tmp_path)])
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# my filled-in version\n"


def test_force_overwrites_kit_files(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    (tmp_path / "AGENTS.md").write_text("stale\n", encoding="utf-8")
    bootstrap.main([str(tmp_path), "--force"])
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") != "stale\n"


def test_force_never_touches_project_artifacts(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    spec = tmp_path / "docs/dev/specs/2026-08-23-mine-design.md"
    spec.write_text("# mine\n", encoding="utf-8")
    bootstrap.main([str(tmp_path), "--force"])
    assert spec.read_text(encoding="utf-8") == "# mine\n"


def test_claude_settings_merge_preserves_local_config(tmp_path: Path) -> None:
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        json.dumps(
            {
                "permissions": {"allow": ["Bash(npm test)"]},
                "env": {"MY_FLAG": "1"},
                "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": []}]},
            }
        ),
        encoding="utf-8",
    )
    bootstrap.main([str(tmp_path)])
    merged = json.loads(settings.read_text(encoding="utf-8"))
    assert merged["permissions"] == {"allow": ["Bash(npm test)"]}
    assert merged["env"] == {"MY_FLAG": "1"}
    assert "SessionStart" in merged["hooks"]


def test_unparseable_settings_are_left_alone(tmp_path: Path) -> None:
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text("{ broken", encoding="utf-8")
    bootstrap.main([str(tmp_path)])
    assert settings.read_text(encoding="utf-8") == "{ broken"


def test_gitignore_is_extended_not_replaced(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    bootstrap.main([str(tmp_path)])
    content = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert "node_modules/" in content
    assert ".sdd/" in content


def test_gitignore_is_not_duplicated_on_rerun(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    bootstrap.main([str(tmp_path)])
    content = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert content.count(".sdd/") == 1


def test_version_stamp_is_written(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    stamp = json.loads((tmp_path / bootstrap.VERSION_STAMP).read_text(encoding="utf-8"))
    assert stamp["source"] == "dev-process-kit"
    assert stamp["revision"]


def test_refuses_to_install_into_itself() -> None:
    assert bootstrap.main([str(bootstrap.KIT)]) == 1


def test_installer_only_tests_are_not_shipped(tmp_path: Path) -> None:
    """They import bootstrap.py, which the destination does not have.

    Shipping them makes the target repo's very first CI run fail on a
    collection error.
    """
    bootstrap.main([str(tmp_path)])
    assert (tmp_path / "tests/test_check_sdd_docs.py").is_file()
    assert not (tmp_path / "tests/test_bootstrap.py").exists()
