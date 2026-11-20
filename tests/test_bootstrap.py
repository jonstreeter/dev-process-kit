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
        "docs/dev/workflows/phase-worker.md",
        "docs/dev/harnesses/README.md",
        "docs/dev/adr/_TEMPLATE.md",
        "docs/dev/handoffs/_TEMPLATE.md",
        "scripts/check_sdd_docs.py",
        "scripts/sdd_bypass_guard.py",
        "scripts/sdd_subagent_guard.py",
        ".claude/settings.json",
        ".kilocode/rules/sdd.md",
        ".roo/rules/sdd.md",
        ".cursor/rules/sdd.mdc",
        ".pre-commit-config.yaml",
        ".github/workflows/sdd.yml",
    ):
        assert (tmp_path / expected).is_file(), expected

    handhold = (tmp_path / "docs/dev/workflows/handhold.md").read_text(
        encoding="utf-8"
    )
    assert "## Shortcuts" in handhold
    assert "- **Map:** ✅ <done> → 🔵 **<current>** → ⚪ <upcoming> ┃" in handhold
    assert "- **Do next (`d`):** `<keyword>` — <exact command>" in handhold
    assert "- **Or reply:**" in handhold
    assert "`to <step>`" in handhold
    assert (
        "- **Decision:** <🔴 needed — exact owner choice | 🟢 none — <background work>"
        " continues | 🟢 none — workflow complete>"
    ) in handhold
    assert "`nothing` is valid only with" in handhold
    assert "super-looper.md" in handhold

    looper = (tmp_path / "docs/dev/workflows/super-looper.md").read_text(
        encoding="utf-8"
    )
    assert "CONTEXT PACK" in looper
    assert "PHASE RESULT" in looper
    assert "cannot spawn a fresh worker session, refuse" in looper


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
    """Pure kit files -- ones with nothing of yours in them -- do get replaced."""
    bootstrap.main([str(tmp_path)])
    process_doc = tmp_path / "docs/dev/README.md"
    process_doc.write_text("stale\n", encoding="utf-8")
    bootstrap.main([str(tmp_path), "--force"])
    assert process_doc.read_text(encoding="utf-8") != "stale\n"
    assert not process_doc.with_name("README.md.kit-new").exists()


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


def _commands(settings: Path, event: str) -> list[str]:
    data = json.loads(settings.read_text(encoding="utf-8"))
    return [
        hook["command"]
        for group in data["hooks"].get(event, [])
        for hook in group["hooks"]
    ]


def test_hook_merge_is_additive_and_idempotent(tmp_path: Path) -> None:
    """Project hooks survive; kit hooks are added once and never duplicated."""
    settings = tmp_path / ".claude/settings.json"
    bootstrap.main([str(tmp_path)])
    kit_bypass = next(
        c for c in _commands(settings, "PreToolUse") if "sdd_bypass_guard" in c
    )
    settings.write_text(
        json.dumps(
            {
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Bash",
                            "hooks": [
                                {"type": "command", "command": "mine-bash"},
                                {"type": "command", "command": kit_bypass},
                            ],
                        }
                    ],
                    "Stop": [{"hooks": [{"type": "command", "command": "mine-stop"}]}],
                }
            }
        ),
        encoding="utf-8",
    )
    bootstrap.main([str(tmp_path)])
    first = settings.read_text(encoding="utf-8")
    pre = _commands(settings, "PreToolUse")
    assert "mine-bash" in pre
    assert pre.count(kit_bypass) == 1
    assert any("sdd_contract_hook" in c for c in pre)
    assert _commands(settings, "Stop") == ["mine-stop"]
    assert len(_commands(settings, "SessionStart")) == 1
    bash_groups = [
        g
        for g in json.loads(first)["hooks"]["PreToolUse"]
        if g.get("matcher") == "Bash"
    ]
    assert len(bash_groups) == 1
    bootstrap.main([str(tmp_path)])
    assert settings.read_text(encoding="utf-8") == first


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


UI_SURFACE = (
    "docs/dev/design-system/fundamentals/README.md",
    "docs/dev/design-system/motion/README.md",
    "docs/dev/design-system/motion/libraries-dev.md",
    "docs/dev/design-system/motion/transitions-dev.md",
    "docs/dev/reviewers/gui-ux-expert.md",
    "docs/dev/reviewers/accessibility-cognition-auditor.md",
)


def test_kit_tests_are_not_shipped(tmp_path: Path) -> None:
    """The kit's tests stay upstream; a project's test suite is its own."""
    bootstrap.main([str(tmp_path)])
    assert not (tmp_path / "tests").exists()


def test_ui_material_is_opt_in(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    for rel in UI_SURFACE:
        assert not (tmp_path / rel).exists(), rel
    agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Interface Work" not in agents
    assert "design-system" not in agents
    assert "ui:start" not in agents


def test_with_ui_installs_it_and_is_remembered(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path), "--with-ui"])
    for rel in UI_SURFACE:
        assert (tmp_path / rel).is_file(), rel
    assert "## Interface Work" in (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    (tmp_path / "docs/dev/reviewers/gui-ux-expert.md").unlink()
    bootstrap.main([str(tmp_path), "--force"])  # no flag: the stamp decides
    assert (tmp_path / "docs/dev/reviewers/gui-ux-expert.md").is_file()


def test_stamps_from_before_optional_ui_keep_ui(tmp_path: Path) -> None:
    (tmp_path / bootstrap.VERSION_STAMP).write_text(
        json.dumps({"source": "dev-process-kit", "revision": "abc"}), encoding="utf-8"
    )
    bootstrap.main([str(tmp_path)])
    assert (tmp_path / "docs/dev/design-system/fundamentals/README.md").is_file()


def test_hooks_call_an_interpreter_that_exists(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    settings = (tmp_path / ".claude/settings.json").read_text(encoding="utf-8")
    assert "{{PYTHON}}" not in settings
    assert f'"{bootstrap.default_python()} \\"$CLAUDE_PROJECT_DIR' in settings


def test_python_override_is_remembered(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path), "--python", "py -3"])
    bootstrap.main([str(tmp_path), "--force"])
    settings = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    commands = [
        hook["command"]
        for groups in settings["hooks"].values()
        for group in groups
        for hook in group["hooks"]
    ]
    assert commands and all(command.startswith("py -3 ") for command in commands)


def test_stamp_records_version_and_pure_file_hashes(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    stamp = json.loads((tmp_path / bootstrap.VERSION_STAMP).read_text(encoding="utf-8"))
    assert stamp["version"] == bootstrap.VERSION
    assert "scripts/check_sdd_docs.py" in stamp["files"]
    assert "AGENTS.md" not in stamp["files"]  # customized files are the user's


def test_validate_flags_edits_to_pure_kit_files(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    validator_path = tmp_path / "scripts/check_sdd_docs.py"
    spec = importlib.util.spec_from_file_location("installed_validator", validator_path)
    assert spec and spec.loader
    validator = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = validator
    spec.loader.exec_module(validator)
    assert validator._validate_kit_drift(tmp_path) == []
    reviewer = tmp_path / "docs/dev/reviewers/architect.md"
    reviewer.write_text(reviewer.read_text(encoding="utf-8") + "\nlocal tweak\n", encoding="utf-8")
    codes = [v.code for v in validator._validate_kit_drift(tmp_path)]
    assert codes == ["kit-file-drift"]


def test_stamp_ignores_line_endings(tmp_path: Path) -> None:
    """core.autocrlf must not fake drift: LF and CRLF copies both match."""
    bootstrap.main([str(tmp_path)])
    validator_path = tmp_path / "scripts/check_sdd_docs.py"
    spec = importlib.util.spec_from_file_location("installed_validator_eol", validator_path)
    assert spec and spec.loader
    validator = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = validator
    spec.loader.exec_module(validator)
    reviewer = tmp_path / "docs/dev/reviewers/architect.md"
    lf = reviewer.read_bytes().replace(b"\r\n", b"\n")
    for data in (lf, lf.replace(b"\n", b"\r\n")):
        reviewer.write_bytes(data)
        assert validator._validate_kit_drift(tmp_path) == []
        installer = bootstrap.Installer(tmp_path, force=True, dry_run=False)
        installer.copy("docs/dev/reviewers/architect.md", "docs/dev/reviewers/architect.md")
        assert installer.actions == ["SAME"]
        assert reviewer.read_bytes() == data  # an unchanged file is not rewritten
    reviewer.write_bytes(lf + b"local tweak\r\n")
    assert [v.code for v in validator._validate_kit_drift(tmp_path)] == ["kit-file-drift"]


def _shipped_sources() -> list[Path]:
    """Every kit file bootstrap.py installs, derived from its own lists."""
    kit = bootstrap.KIT
    paths = {kit / source for source, _ in bootstrap.COPY}
    for tree in bootstrap.COPY_TREES + bootstrap.UI_TREES:
        paths.update(
            p
            for p in (kit / tree).rglob("*")
            if p.is_file() and p.suffix in {".md", ".py", ".json", ".mdc"}
        )
    paths.update(p for p in (kit / "template").rglob("*") if p.is_file())
    return sorted(p for p in paths if p.is_file())


def test_shipped_files_pass_the_kits_own_fixers() -> None:
    """end-of-file-fixer and trailing-whitespace, so consumers need no excludes."""
    bad = []
    for path in _shipped_sources():
        text = path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        rel = path.relative_to(bootstrap.KIT).as_posix()
        if text and (not text.endswith("\n") or text.endswith("\n\n")):
            bad.append(f"{rel}: end-of-file")
        for number, line in enumerate(text.split("\n"), 1):
            if line != line.rstrip():
                bad.append(f"{rel}:{number}: trailing whitespace")
    assert bad == []


def test_force_preserves_customized_files(tmp_path: Path) -> None:
    """--force is the documented update path; it must not eat your setup.

    AGENTS.md, the tripwire's GUARDED list, the project CI job, and the lint
    hooks are all filled in by the user during setup.
    """
    bootstrap.main([str(tmp_path)])
    for rel in bootstrap.CUSTOMIZED:
        target = tmp_path / rel
        if target.exists():
            target.write_text("mine\n", encoding="utf-8")
    bootstrap.main([str(tmp_path), "--force"])
    for rel in bootstrap.CUSTOMIZED:
        target = tmp_path / rel
        if target.exists():
            assert target.read_text(encoding="utf-8") == "mine\n", rel
            assert target.with_name(target.name + ".kit-new").is_file(), rel


def test_customized_file_untouched_when_kit_version_is_identical(tmp_path: Path) -> None:
    """No .kit-new noise when nothing actually changed upstream."""
    bootstrap.main([str(tmp_path)])
    bootstrap.main([str(tmp_path), "--force"])
    assert not (tmp_path / "AGENTS.md.kit-new").exists()


def test_pending_merges_are_reported(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path)])
    (tmp_path / "AGENTS.md").write_text("mine\n", encoding="utf-8")
    installer = bootstrap.Installer(tmp_path, force=True, dry_run=False)
    installer.copy("template/AGENTS.md", "AGENTS.md")
    assert installer.pending_merges == ["AGENTS.md"]


def test_max_agents_tokens_is_recorded_and_remembered(tmp_path: Path) -> None:
    bootstrap.main([str(tmp_path), "--max-agents-tokens", "2500"])
    stamp = json.loads((tmp_path / bootstrap.VERSION_STAMP).read_text(encoding="utf-8"))
    assert stamp["max_agents_md_tokens"] == 2500
    bootstrap.main([str(tmp_path), "--force"])
    stamp_after = json.loads(
        (tmp_path / bootstrap.VERSION_STAMP).read_text(encoding="utf-8")
    )
    assert stamp_after["max_agents_md_tokens"] == 2500

