"""Focused contract tests for scripts/check_sdd_docs.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "check_sdd_docs.py"
SPEC = importlib.util.spec_from_file_location("check_sdd_docs", SCRIPT_PATH)
assert SPEC and SPEC.loader
check_sdd_docs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = check_sdd_docs
SPEC.loader.exec_module(check_sdd_docs)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _valid_pair(root: Path, *, newline: str = "\n") -> None:
    spec_path = "docs/dev/specs/2026-08-09-example-design.md"
    plan_path = "docs/dev/plans/2026-08-09-example.md"
    _write(
        root / spec_path,
        newline.join(
            [
                "# Example",
                "",
                "**Status:** Approved for implementation",
                f"**Plan:** `{plan_path}`",
                "",
                "Body **Status:** ignored.",
            ]
        ),
    )
    _write(
        root / plan_path,
        newline.join(
            [
                "# Example Plan",
                "",
                "**Status:** In progress",
                f"**Spec:** `{spec_path}`",
            ]
        ),
    )


def _authority(
    root: Path, path: str, status: str = "Approved for implementation"
) -> None:
    if "/adr/" in path:
        text = f"# ADR\n\n- **Status:** {status}\n"
    else:
        text = f"# Contract\n\n**Status:** {status}\n**Plan:** _(not yet written)_\n"
    _write(root / path, text)


def _registry(root: Path, domains: list[dict] | None = None) -> None:
    authority = "docs/dev/specs/2026-08-09-contract-design.md"
    _authority(root, authority)
    payload = {
        "version": 1,
        "domains": domains
        or [
            {
                "id": "example-domain",
                "summary": "Example contract.",
                "paths": ["backend/example/**"],
                "authorities": [{"path": authority, "role": "contract"}],
            }
        ],
    }
    _write(root / "docs/dev/contracts.json", json.dumps(payload))


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    )


def _git_fixture(root: Path) -> str:
    _registry(root)
    _write(root / "backend/example/item.py", "before\n")
    _write(root / "README.md", "before\n")
    _git(root, "init")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _git(root, "add", ".")
    _git(root, "commit", "-m", "base")
    return _git(root, "rev-parse", "HEAD").stdout.strip()


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_valid_pair_accepts_lf_and_crlf(tmp_path: Path, newline: str):
    _valid_pair(tmp_path, newline=newline)
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_reports_invalid_duplicate_and_missing_statuses_together(tmp_path: Path):
    _valid_pair(tmp_path)
    spec = tmp_path / "docs/dev/specs/2026-08-09-example-design.md"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace(
            "**Status:** Approved for implementation",
            "**Status:** Approved\n**Status:** Shipped",
        ),
        encoding="utf-8",
    )
    plan = tmp_path / "docs/dev/plans/2026-08-09-example.md"
    plan.write_text(
        plan.read_text(encoding="utf-8").replace("**Status:** In progress\n", ""),
        encoding="utf-8",
    )
    codes = sorted(
        violation.code for violation in check_sdd_docs.validate_repository(tmp_path)
    )
    assert codes == ["duplicate-status", "invalid-status", "missing-status"]


def test_draft_spec_accepts_exact_no_plan_marker(tmp_path: Path):
    _write(
        tmp_path / "docs/dev/specs/2026-08-09-draft-design.md",
        "# Draft\n\n**Status:** Draft\n**Plan:** _(not yet written)_\n",
    )
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_link_requires_exact_repository_case(tmp_path: Path):
    _valid_pair(tmp_path)
    spec = tmp_path / "docs/dev/specs/2026-08-09-example-design.md"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace("plans/2026", "Plans/2026"),
        encoding="utf-8",
    )
    violations = check_sdd_docs.validate_repository(tmp_path)
    assert [(item.code, item.line) for item in violations] == [("missing-target", 4)]


def test_archived_pair_must_link_to_archived_counterpart(tmp_path: Path):
    _valid_pair(tmp_path)
    active_spec = tmp_path / "docs/dev/specs/2026-08-09-example-design.md"
    archived_spec = tmp_path / "docs/dev/specs/archive/2026-08-09-example-design.md"
    archived_spec.parent.mkdir(parents=True)
    active_spec.replace(archived_spec)
    violations = check_sdd_docs.validate_repository(tmp_path)
    assert any(item.code == "archive-mismatch" for item in violations)


def test_diagnostics_are_sorted_and_include_path_line(tmp_path: Path):
    _write(tmp_path / "docs/dev/plans/z.md", "# Z\n")
    _write(tmp_path / "docs/dev/specs/a.md", "# A\n")
    formatted = [item.format() for item in check_sdd_docs.validate_repository(tmp_path)]
    assert formatted == sorted(formatted)
    assert formatted[0].startswith("docs/dev/plans/z.md:1:")


def test_copied_harness_references_are_rejected_but_pointer_is_allowed(tmp_path: Path):
    _write(
        tmp_path / ".kilo/command/pointer.md",
        "Read docs/dev/README.md and canonical reviewers directly.\n",
    )
    assert check_sdd_docs.validate_repository(tmp_path) == []

    _write(
        tmp_path / ".kilo/agents/architect.md",
        "copied reviewer\n",
    )
    violations = check_sdd_docs.validate_repository(tmp_path)
    assert [item.code for item in violations] == ["copied-harness-doc"]


def _pointer(target: str) -> str:
    return f"---\nname: verify\n---\n<!-- dev-process-kit:pointer {target} -->\nRead {target}.\n"


@pytest.mark.parametrize(
    ("text", "ok"),
    [
        (_pointer("docs/dev/workflows/verify.md"), True),
        ("Read docs/dev/workflows/verify.md and follow it.\n", False),
        (_pointer("docs/dev/workflows/missing.md"), False),
        (_pointer("docs/dev/project/workflows/verify.md"), False),
        (_pointer("docs/dev/workflows/verify.md") * 2, False),
    ],
    ids=["marked", "unmarked", "missing-target", "overlay-target", "two-markers"],
)
def test_harness_pointer_marker(tmp_path: Path, text: str, ok: bool):
    _write(tmp_path / "docs/dev/workflows/verify.md", "# Verify\n")
    _write(tmp_path / "docs/dev/project/workflows/verify.md", "# Ours\n")
    _write(tmp_path / ".claude/skills/verify/SKILL.md", text)
    codes = [item.code for item in check_sdd_docs.validate_repository(tmp_path)]
    assert codes == ([] if ok else ["copied-harness-doc"])


@pytest.mark.parametrize(
    ("text", "ok"),
    [(_pointer("docs/dev/workflows/verify.md"), True), ("copied skill\n", False)],
    ids=["marked", "unmarked"],
)
def test_codex_skills_are_harness_pointers(tmp_path: Path, text: str, ok: bool):
    _write(tmp_path / "docs/dev/workflows/verify.md", "# Verify\n")
    _write(tmp_path / ".codex/skills/verify/SKILL.md", text)
    codes = [item.code for item in check_sdd_docs.validate_repository(tmp_path)]
    assert codes == ([] if ok else ["copied-harness-doc"])


def test_overlay_must_extend_a_kit_file(tmp_path: Path):
    assert check_sdd_docs.validate_repository(tmp_path) == []
    _write(tmp_path / "docs/dev/workflows/handhold.md", "# Handhold\n")
    _write(tmp_path / "docs/dev/project/workflows/handhold.md", "# Ours\n")
    assert check_sdd_docs.validate_repository(tmp_path) == []
    _write(tmp_path / "docs/dev/project/workflows/orphan.md", "# Orphan\n")
    violations = check_sdd_docs.validate_repository(tmp_path)
    assert [(v.path, v.code) for v in violations] == [
        ("docs/dev/project/workflows/orphan.md", "orphan-overlay")
    ]


def test_cli_accepts_untracked_active_pair(tmp_path: Path):
    _valid_pair(tmp_path)
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--root", str(tmp_path)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "SDD documentation validation passed."


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ("{", "invalid-contract-registry-json"),
        ({"version": 2, "domains": []}, "unsupported-contract-registry-version"),
        ({"version": 1}, "invalid-contract-registry-fields"),
        (
            {"version": 1, "domains": [], "extra": True},
            "invalid-contract-registry-fields",
        ),
    ],
)
def test_registry_rejects_malformed_version_and_fields(
    tmp_path: Path, payload, code: str
):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    _write(tmp_path / "docs/dev/contracts.json", text)
    assert code in {item.code for item in check_sdd_docs.validate_repository(tmp_path)}


def test_registry_rejects_duplicate_ids_globs_and_invalid_domain_values(tmp_path: Path):
    authority = "docs/dev/specs/2026-08-09-contract-design.md"
    _authority(tmp_path, authority)
    domains = [
        {
            "id": "Bad_ID",
            "summary": "",
            "paths": ["backend/shared/**", "backend/shared/**"],
            "authorities": [{"path": authority, "role": "unknown"}],
        },
        {
            "id": "Bad_ID",
            "summary": "Duplicate.",
            "paths": ["backend/shared/**"],
            "authorities": [],
        },
    ]
    _registry(tmp_path, domains)
    codes = {item.code for item in check_sdd_docs.validate_repository(tmp_path)}
    assert {
        "duplicate-contract-domain",
        "duplicate-contract-glob",
        "invalid-contract-domain-id",
        "invalid-contract-domain-summary",
        "invalid-contract-authorities",
        "invalid-contract-authority-role",
    } <= codes


def test_registry_requires_exact_case_authority_path(tmp_path: Path):
    """Only the mixed-case file exists; the lowercase reference must not resolve.

    The registry is written directly rather than through `_registry`, which
    always creates its own lowercase authority as a side effect. With that file
    present the lowercase path resolves legitimately and the test proves
    nothing -- it only passed on Windows, where the case-insensitive filesystem
    made the two names the same file.
    """
    path = "docs/dev/specs/2026-08-09-Contract-design.md"
    _authority(tmp_path, path)
    _write(
        tmp_path / "docs/dev/contracts.json",
        json.dumps(
            {
                "version": 1,
                "domains": [
                    {
                        "id": "example-domain",
                        "summary": "Example.",
                        "paths": ["backend/example/**"],
                        "authorities": [{"path": path.lower(), "role": "contract"}],
                    }
                ],
            }
        ),
    )
    assert "missing-contract-authority" in {
        item.code for item in check_sdd_docs.validate_repository(tmp_path)
    }


@pytest.mark.parametrize("role", ["contract", "refines"])
def test_registry_rejects_archived_or_terminal_current_authority(
    tmp_path: Path, role: str
):
    path = "docs/dev/specs/archive/2026-08-09-old-design.md"
    _authority(tmp_path, path, "Superseded")
    _registry(
        tmp_path,
        [
            {
                "id": "example-domain",
                "summary": "Example.",
                "paths": ["backend/example/**"],
                "authorities": [{"path": path, "role": role}],
            }
        ],
    )
    assert "invalid-current-contract-authority" in {
        item.code for item in check_sdd_docs.validate_repository(tmp_path)
    }


def test_registry_accepts_archived_context_and_accepted_adr(tmp_path: Path):
    archived = "docs/dev/specs/archive/2026-08-09-old-design.md"
    adr = "docs/dev/adr/ADR-0001-example.md"
    _authority(tmp_path, archived, "Superseded")
    _authority(tmp_path, adr, "ACCEPTED - 2026-08-09")
    _registry(
        tmp_path,
        [
            {
                "id": "example-domain",
                "summary": "Example.",
                "paths": ["backend/example/**"],
                "authorities": [
                    {"path": adr, "role": "refines"},
                    {"path": archived, "role": "context"},
                ],
            }
        ],
    )
    assert not {
        item.code
        for item in check_sdd_docs.validate_repository(tmp_path)
        if item.code.startswith("invalid-current-contract")
    }


def test_registry_overlap_diagnostic_names_both_domains_and_patterns(tmp_path: Path):
    authority = "docs/dev/specs/2026-08-09-contract-design.md"
    domains = [
        {
            "id": "broad-domain",
            "summary": "Broad.",
            "paths": ["backend/services/**"],
            "authorities": [{"path": authority, "role": "contract"}],
        },
        {
            "id": "specific-domain",
            "summary": "Specific.",
            "paths": ["backend/services/connected_*"],
            "authorities": [{"path": authority, "role": "contract"}],
        },
    ]
    _registry(tmp_path, domains)
    overlap = next(
        item
        for item in check_sdd_docs.validate_repository(tmp_path)
        if item.code == "overlapping-contract-glob"
    )
    assert all(
        value in overlap.message
        for value in (
            "broad-domain",
            "backend/services/**",
            "specific-domain",
            "backend/services/connected_*",
        )
    )


def test_preflight_normalizes_relative_absolute_windows_and_nonexistent_paths(
    tmp_path: Path,
):
    _registry(tmp_path)
    paths = [
        "backend/example/new.py",
        tmp_path / "backend/example/absolute.py",
        "backend\\example\\windows.py",
    ]
    result = check_sdd_docs.preflight_paths(tmp_path, paths)
    assert result[0]["matched_paths"] == [
        "backend/example/new.py",
        "backend/example/absolute.py",
        "backend/example/windows.py",
    ]


def test_preflight_deduplicates_domains_and_paths_and_ignores_unmatched(tmp_path: Path):
    _registry(tmp_path)
    result = check_sdd_docs.preflight_paths(
        tmp_path,
        ["backend/example/a.py", "backend/example/a.py", "README.md"],
    )
    assert len(result) == 1
    assert result[0]["id"] == "example-domain"
    assert result[0]["matched_paths"] == ["backend/example/a.py"]


def test_preflight_cli_text_json_and_unmatched_output(tmp_path: Path):
    _registry(tmp_path)
    text = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "preflight",
            "backend/example/new.py",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert text.returncode == 0
    assert "DOMAIN example-domain" in text.stdout
    assert "READ contract docs/dev/specs/2026-08-09-contract-design.md" in text.stdout

    machine = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "preflight",
            "backend/example/new.py",
            "--json",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert machine.returncode == 0
    assert json.loads(machine.stdout)["domains"][0]["id"] == "example-domain"

    unmatched = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "preflight",
            "README.md",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert unmatched.returncode == 0
    assert unmatched.stdout.strip() == "No mapped architectural contract."


def test_impact_passes_when_no_mapped_paths_changed(tmp_path: Path):
    base = _git_fixture(tmp_path)
    _write(tmp_path / "README.md", "after\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "unmapped")
    result = check_sdd_docs.impact_repository(tmp_path, base, "HEAD", "")
    assert result == ([], [])


def test_impact_requires_ack_and_reports_each_domain_once(tmp_path: Path):
    base = _git_fixture(tmp_path)
    _write(tmp_path / "backend/example/item.py", "after\n")
    _write(tmp_path / "backend/example/second.py", "after\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "mapped")
    domains, violations = check_sdd_docs.impact_repository(tmp_path, base, "HEAD", "")
    assert [domain["id"] for domain in domains] == ["example-domain"]
    assert [item.code for item in violations] == ["missing-contract-impact-ack"]


def test_impact_accepts_none_reason_and_exact_authority_paths(tmp_path: Path):
    base = _git_fixture(tmp_path)
    _write(tmp_path / "backend/example/item.py", "after\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "mapped")
    none = "Contract impact: none — implementation preserves the mapped contract"
    assert check_sdd_docs.impact_repository(tmp_path, base, "HEAD", none)[1] == []
    exact = "Contract impact: docs/dev/specs/2026-08-09-contract-design.md"
    assert check_sdd_docs.impact_repository(tmp_path, base, "HEAD", exact)[1] == []


def test_impact_rejects_unknown_or_wrong_case_authority_path(tmp_path: Path):
    base = _git_fixture(tmp_path)
    _write(tmp_path / "backend/example/item.py", "after\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "mapped")
    ack = "Contract impact: docs/dev/specs/2026-08-09-Contract-design.md"
    violations = check_sdd_docs.impact_repository(tmp_path, base, "HEAD", ack)[1]
    assert [item.code for item in violations] == ["invalid-contract-impact-path"]


def test_unknown_harness_is_enforced_only_by_git_registry_and_pr_body(tmp_path: Path):
    base = _git_fixture(tmp_path)
    assert not (tmp_path / "AGENTS.md").exists()
    assert not (tmp_path / ".claude").exists()
    assert not (tmp_path / ".codex").exists()
    _write(tmp_path / "backend/example/item.py", "unknown harness edit\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "unknown harness")

    missing = check_sdd_docs.impact_repository(tmp_path, base, "HEAD", "")[1]
    assert [item.code for item in missing] == ["missing-contract-impact-ack"]
    acknowledged = check_sdd_docs.impact_repository(
        tmp_path,
        base,
        "HEAD",
        "Contract impact: none — unknown harness preserved the authority",
    )[1]
    assert acknowledged == []


# ---------------------------------------------------------------------------
# Glob semantics, status, and the fail-closed registry contract.
# ---------------------------------------------------------------------------


def _registry_repo(tmp_path):
    authority = tmp_path / "docs/dev/specs/2026-08-23-widget-design.md"
    authority.parent.mkdir(parents=True)
    authority.write_text(
        "# Widget\n\n**Status:** Draft\n**Plan:** _(not yet written)_\n",
        encoding="utf-8",
    )
    (tmp_path / "docs/dev/contracts.json").write_text(
        json.dumps(
            {
                "version": 1,
                "domains": [
                    {
                        "id": "widget",
                        "summary": "Widget service.",
                        "paths": ["src/widget/**"],
                        "authorities": [
                            {
                                "path": "docs/dev/specs/2026-08-23-widget-design.md",
                                "role": "contract",
                            }
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return tmp_path


def test_double_star_is_recursive():
    """`PurePosixPath.match` treats `**` as one segment; the registry must not."""
    assert check_sdd_docs.path_matches("src/widget/api.py", "src/widget/**")
    assert check_sdd_docs.path_matches("src/widget/routes/deep/api.py", "src/widget/**")
    assert not check_sdd_docs.path_matches("src/other/api.py", "src/widget/**")


def test_single_star_does_not_cross_directories():
    assert check_sdd_docs.path_matches("src/a/b.py", "src/*/b.py")
    assert not check_sdd_docs.path_matches("src/a/x/b.py", "src/*/b.py")


def test_leading_double_star_matches_at_any_depth():
    assert check_sdd_docs.path_matches("c.py", "**/c.py")
    assert check_sdd_docs.path_matches("a/b/c.py", "**/c.py")


def test_nested_path_preflights_to_its_domain(tmp_path):
    root = _registry_repo(tmp_path)
    domains = check_sdd_docs.preflight_paths(root, ["src/widget/routes/deep/api.py"])
    assert [domain["id"] for domain in domains] == ["widget"]


def test_absent_registry_is_not_an_error(tmp_path):
    assert check_sdd_docs.preflight_paths(tmp_path, ["src/widget/api.py"]) == []


def test_invalid_registry_raises_rather_than_returning_nothing(tmp_path):
    root = _registry_repo(tmp_path)
    (root / "docs/dev/contracts.json").write_text("{ broken", encoding="utf-8")
    with pytest.raises(check_sdd_docs.ContractRegistryError):
        check_sdd_docs.preflight_paths(root, ["src/widget/api.py"])


def test_structurally_invalid_registry_raises(tmp_path):
    root = _registry_repo(tmp_path)
    (root / "docs/dev/contracts.json").write_text(
        json.dumps({"version": 2, "domains": []}), encoding="utf-8"
    )
    with pytest.raises(check_sdd_docs.ContractRegistryError):
        check_sdd_docs.preflight_paths(root, ["src/widget/api.py"])


def test_receipt_round_trip(tmp_path):
    root = _registry_repo(tmp_path)
    domains = check_sdd_docs.preflight_paths(root, ["src/widget/api.py"])
    assert check_sdd_docs.outstanding_authorities(root, domains)
    check_sdd_docs.record_preflight(root, domains)
    assert check_sdd_docs.outstanding_authorities(root, domains) == []


def test_receipt_expires_when_the_authority_changes(tmp_path):
    root = _registry_repo(tmp_path)
    domains = check_sdd_docs.preflight_paths(root, ["src/widget/api.py"])
    check_sdd_docs.record_preflight(root, domains)
    authority = root / "docs/dev/specs/2026-08-23-widget-design.md"
    authority.write_text(
        authority.read_text(encoding="utf-8") + "\nNew rule.\n", encoding="utf-8"
    )
    assert check_sdd_docs.outstanding_authorities(root, domains) == [
        "docs/dev/specs/2026-08-23-widget-design.md"
    ]


def test_plan_progress_counts_tracker_rows(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text(
        "| # | Task | Files | Size | Status |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| 1 | a | `x` | S | ✅ done |\n"
        "| 2 | b | `y` | M | ▶ in progress |\n"
        "| 3 | c | `z` | L | ☐ todo |\n"
        "| 4 | d | `w` | S | ⛔ blocked |\n",
        encoding="utf-8",
    )
    assert check_sdd_docs.plan_progress(plan) == {
        "done": 1,
        "wip": 1,
        "todo": 1,
        "blocked": 1,
    }


def test_status_reports_active_artifacts(tmp_path):
    root = _registry_repo(tmp_path)
    plan = root / "docs/dev/plans/2026-08-23-widget.md"
    plan.parent.mkdir(parents=True)
    plan.write_text(
        "# Widget\n\n**Status:** In progress\n"
        "**Spec:** `docs/dev/specs/2026-08-23-widget-design.md`\n",
        encoding="utf-8",
    )
    state = check_sdd_docs.repository_status(root)
    assert [item["path"] for item in state["plans"]] == [
        "docs/dev/plans/2026-08-23-widget.md"
    ]
    assert state["plans"][0]["status"] == "In progress"
    assert [item["path"] for item in state["specs"]] == [
        "docs/dev/specs/2026-08-23-widget-design.md"
    ]


def test_status_skips_archived_artifacts(tmp_path):
    root = _registry_repo(tmp_path)
    archived = root / "docs/dev/specs/archive/2026-01-01-old-design.md"
    archived.parent.mkdir(parents=True)
    archived.write_text(
        "# Old\n\n**Status:** Shipped\n**Plan:** _(not yet written)_\n",
        encoding="utf-8",
    )
    paths = [item["path"] for item in check_sdd_docs.repository_status(root)["specs"]]
    assert all("archive" not in path for path in paths)


def _handoff(root: Path, relative: str, plan: str = "") -> None:
    plan_line = f"**Plan:** `{plan}`\n" if plan else ""
    _write(
        root / relative,
        f"# Handoff: example\n\n**Date:** 2026-08-24\n{plan_line}\n## Status\n\nMid-flight.\n",
    )


def test_accepts_active_and_archived_handoffs(tmp_path: Path):
    _valid_pair(tmp_path)
    _handoff(tmp_path, "docs/dev/handoffs/2026-08-24-example.md", "docs/dev/plans/a.md")
    _handoff(
        tmp_path,
        "docs/dev/handoffs/archive/2026-07/2026-07-19-example.md",
        "docs/dev/plans/a.md",
    )
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_rejects_handoff_outside_the_handoff_directory(tmp_path: Path):
    _valid_pair(tmp_path)
    _write(tmp_path / "docs/handoff-example.md", "# Handoff\n")
    rules = {v.code for v in check_sdd_docs.validate_repository(tmp_path)}
    assert "handoff-location" in rules


def test_rejects_undated_handoff_filename(tmp_path: Path):
    _valid_pair(tmp_path)
    _handoff(tmp_path, "docs/dev/handoffs/example.md")
    rules = {v.code for v in check_sdd_docs.validate_repository(tmp_path)}
    assert "handoff-name" in rules


def test_rejects_archive_month_that_disagrees_with_the_filename(tmp_path: Path):
    _valid_pair(tmp_path)
    _handoff(tmp_path, "docs/dev/handoffs/archive/2026-08/2026-07-19-example.md")
    rules = {v.code for v in check_sdd_docs.validate_repository(tmp_path)}
    assert "handoff-archive-month" in rules


def test_rejects_two_active_handoffs_for_one_plan(tmp_path: Path):
    _valid_pair(tmp_path)
    _handoff(tmp_path, "docs/dev/handoffs/2026-08-20-first.md", "docs/dev/plans/a.md")
    _handoff(tmp_path, "docs/dev/handoffs/2026-08-24-second.md", "docs/dev/plans/a.md")
    rules = {v.code for v in check_sdd_docs.validate_repository(tmp_path)}
    assert "handoff-superseded" in rules


def test_readme_and_template_are_not_treated_as_handoffs(tmp_path: Path):
    _valid_pair(tmp_path)
    _write(tmp_path / "docs/dev/handoffs/README.md", "# Handoffs\n")
    _write(
        tmp_path / "docs/dev/handoffs/_TEMPLATE.md",
        "# Handoff\n\n**Plan:** `docs/dev/plans/YYYY-MM-DD-<slug>.md`\n",
    )
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_status_does_not_list_the_handoffs_readme(tmp_path: Path) -> None:
    _write(tmp_path / "docs/dev/handoffs/README.md", "# Handoffs\n")
    _write(tmp_path / "docs/dev/handoffs/_TEMPLATE.md", "# Handoff: <topic>\n")
    _write(tmp_path / "docs/dev/handoffs/2026-10-19-thing.md", "# Handoff: thing\n")
    assert check_sdd_docs._handoff_notes(tmp_path) == ["docs/dev/handoffs/2026-10-19-thing.md"]


def test_status_includes_parked_branches_stashes_and_recent_commits(tmp_path: Path) -> None:
    _git_fixture(tmp_path)
    base_branch = _git(tmp_path, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if base_branch != "main":
        _git(tmp_path, "branch", "-m", "main")
    _git(tmp_path, "switch", "-c", "park/finished-slice", "main")
    _write(tmp_path / "README.md", "parked change\n")
    _git(tmp_path, "add", "README.md")
    _git(tmp_path, "commit", "-m", "feat: parked slice")
    _git(tmp_path, "switch", "main")
    _write(tmp_path / "README.md", "stashed wip\n")
    _git(tmp_path, "stash", "push", "-m", "wip")

    state = check_sdd_docs.repository_status(tmp_path)
    assert state["recent_commits"]
    assert state["stash_count"] == 1
    assert len(state["parked"]) == 1
    assert state["parked"][0]["branch"] == "park/finished-slice"
    assert state["parked"][0]["stale"] is False
    assert state["parked"][0]["active_in_worktree"] is False
    assert len(state["parked"][0]["commits"]) == 1


def test_status_detects_context_footprint_and_heavy_mcp_servers(tmp_path: Path) -> None:
    _write(tmp_path / "AGENTS.md", "x" * 16000)
    _write(
        tmp_path / ".mcp.json",
        json.dumps(
            {
                "mcpServers": {
                    "browsermcp": {"command": "npx", "args": ["@browsermcp/mcp"]},
                    "disabled-browser": {"command": "npx", "disabled": True},
                    "sqlite": {"command": "uvx", "args": ["mcp-server-sqlite"]},
                }
            }
        ),
    )
    state = check_sdd_docs.repository_status(tmp_path)
    assert state["context_footprint"]["agents_md_tokens"] == 4000
    assert state["active_mcp_servers"] == ["browsermcp", "sqlite"]
    assert state["heavy_mcp_servers"] == ["browsermcp"]


def test_session_hygiene_detects_branch_switch_and_long_running_session(tmp_path: Path) -> None:
    assert (
        check_sdd_docs.check_session_hygiene(
            tmp_path, "feat/one", ["docs/dev/plans/a.md"], record=True, now=1000.0
        )
        == []
    )
    # Same branch, 1 hour later: clean.
    assert (
        check_sdd_docs.check_session_hygiene(
            tmp_path, "feat/one", ["docs/dev/plans/a.md"], record=True, now=4600.0
        )
        == []
    )
    # Same branch, 9 hours after start: flags >=8h session.
    aged = check_sdd_docs.check_session_hygiene(
        tmp_path, "feat/one", ["docs/dev/plans/a.md"], record=True, now=1000.0 + 9 * 3600
    )
    assert len(aged) == 1 and ">=8h" in aged[0]

    # Switching branch emits task-switch advisory once and resets baseline.
    switched = check_sdd_docs.check_session_hygiene(
        tmp_path, "fix/two", ["docs/dev/plans/a.md"], record=True, now=50000.0
    )
    assert len(switched) == 1 and "feat/one -> fix/two" in switched[0]
    assert (
        check_sdd_docs.check_session_hygiene(
            tmp_path, "fix/two", ["docs/dev/plans/a.md"], record=True, now=50100.0
        )
        == []
    )


def test_validate_enforces_owner_configured_agents_md_budget(tmp_path: Path) -> None:
    _valid_pair(tmp_path)
    _write(tmp_path / "AGENTS.md", "a" * 4000)  # ~1000 tokens
    # Without owner limit in .dev-process-kit.json, no unauthoritative limit is applied.
    assert check_sdd_docs.validate_repository(tmp_path) == []

    _write(
        tmp_path / ".dev-process-kit.json",
        json.dumps({"source": "dev-process-kit", "max_agents_md_tokens": 500}),
    )
    codes = [v.code for v in check_sdd_docs.validate_repository(tmp_path)]
    assert codes == ["agents-md-budget"]


def test_accept_gate_passes_valid_phase_and_catches_violations(tmp_path: Path) -> None:
    _git_fixture(tmp_path)
    spec_rel = "docs/dev/specs/2026-08-09-example-design.md"
    plan_rel = "docs/dev/plans/2026-08-09-example.md"
    prior_handoff = "docs/dev/handoffs/2026-08-09-example-p0.md"
    archived_prior = "docs/dev/handoffs/archive/2026-08/2026-08-09-example-p0.md"
    handoff_rel = "docs/dev/handoffs/2026-08-09-example-p1.md"

    _write(
        tmp_path / spec_rel,
        f"# Spec\n\n**Status:** Approved for implementation\n**Plan:** `{plan_rel}`\n",
    )
    _git(tmp_path, "add", spec_rel)
    _git(tmp_path, "commit", "-m", "docs: approve spec")
    _write(
        tmp_path / plan_rel,
        f"# Plan\n\n**Status:** In progress\n**Spec:** `{spec_rel}`\n\n"
        "| # | Task | Files | Size | Status |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| 1 | Slice 1 | `backend/example/item.py` | S | ✅ done |\n"
        "| 2 | Slice 2 | `backend/example/other.py` | S | ☐ todo |\n\n"
        "## Verification log\n\n- 2026-08-09: pytest -> PASS\n",
    )
    _write(tmp_path / "backend/example/item.py", "phase 1 implementation\n")
    _write(tmp_path / archived_prior, "# Archived\n")
    _write(
        tmp_path / handoff_rel,
        f"# Handoff\n\n**Plan:** `{plan_rel}`\n\n## Status\n\nPhase 1 complete.\n",
    )
    _git(
        tmp_path,
        "add",
        plan_rel,
        "backend/example/item.py",
        archived_prior,
        handoff_rel,
    )
    _git(tmp_path, "commit", "-m", "feat: phase 1")
    commit_hash = _git(tmp_path, "rev-parse", "HEAD").stdout.strip()

    assert (
        check_sdd_docs.accept_gate(
            tmp_path,
            plan_path=plan_rel,
            commit=commit_hash,
            handoff_path=handoff_rel,
            files=["backend/example/item.py"],
            tasks=[1],
            phase_status="DONE",
            archived_handoff=archived_prior,
        )
        == []
    )

    # Task 2 is still todo -> tracker-status-mismatch
    mismatch = check_sdd_docs.accept_gate(
        tmp_path,
        plan_path=plan_rel,
        commit=commit_hash,
        handoff_path=handoff_rel,
        files=["backend/example/item.py"],
        tasks=[2],
        phase_status="DONE",
        archived_handoff=archived_prior,
    )
    assert [v.code for v in mismatch] == ["tracker-status-mismatch"]

    # Unauthorized file in commit -> unauthorized-phase-file
    unauth = check_sdd_docs.accept_gate(
        tmp_path,
        plan_path=plan_rel,
        commit=commit_hash,
        handoff_path=handoff_rel,
        files=["backend/example/other.py"],
        tasks=[1],
        phase_status="DONE",
        archived_handoff=archived_prior,
    )
    assert "unauthorized-phase-file" in {v.code for v in unauth}

    # Unarchived prior handoff still in active folder -> unarchived-prior-handoff
    _write(tmp_path / prior_handoff, "# Leftover active baton\n")
    unarchived = check_sdd_docs.accept_gate(
        tmp_path,
        plan_path=plan_rel,
        commit=commit_hash,
        handoff_path=handoff_rel,
        files=["backend/example/item.py"],
        tasks=[1],
        phase_status="DONE",
        archived_handoff=archived_prior,
    )
    assert "unarchived-prior-handoff" in {v.code for v in unarchived}
    (tmp_path / prior_handoff).unlink()

    # Dirty packed file after DONE -> uncommitted-phase-file
    _write(tmp_path / "backend/example/item.py", "dirty after commit\n")
    dirty = check_sdd_docs.accept_gate(
        tmp_path,
        plan_path=plan_rel,
        commit=commit_hash,
        handoff_path=handoff_rel,
        files=["backend/example/item.py"],
        tasks=[1],
        phase_status="DONE",
        archived_handoff=archived_prior,
    )
    assert [v.code for v in dirty] == ["uncommitted-phase-file"]

def test_record_friction_preview_without_write(tmp_path: Path):
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Editing frontend components",
            "--rule",
            "Do not import from private internals; use public API",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "### Rule: Do not import from private internals; use public API" in result.stdout
    assert "- **Trigger:** Editing frontend components" in result.stdout
    assert "- **Constraint:** Do not import from private internals; use public API" in result.stdout
    assert "- **Rationale:** User-directed corrective feedback" in result.stdout

    overlay_file = tmp_path / "docs/dev/project/learned-rules.md"
    assert not overlay_file.exists()

    # Test with rationale and compile-hook
    result2 = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Editing frontend components",
            "--rule",
            "Do not import from private internals; use public API",
            "--rationale",
            "Preserves component boundaries",
            "--compile-hook",
            "tests/test_encapsulation.py",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result2.returncode == 0
    assert "- **Rationale:** Preserves component boundaries" in result2.stdout
    assert "- **Compile Hook:** tests/test_encapsulation.py" in result2.stdout

    # Test module-level function
    res = check_sdd_docs.record_friction(
        tmp_path,
        trigger="When testing",
        rule="Use quiet flags",
        write=False,
    )
    assert not res.written
    assert not res.duplicate
    assert "### Rule: Use quiet flags" in res.entry


def test_record_friction_file_creation_and_append(tmp_path: Path):
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Editing frontend components",
            "--rule",
            "Do not import from private internals; use public API",
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "Recorded friction rule in docs/dev/project/learned-rules.md" in result.stdout

    overlay_file = tmp_path / "docs/dev/project/learned-rules.md"
    assert overlay_file.exists()
    content = overlay_file.read_text(encoding="utf-8")
    assert content.startswith("# Learned Rules\n\n")
    assert "### Rule: Do not import from private internals; use public API" in content
    assert content.endswith("\n")
    for line in content.splitlines():
        assert line == line.rstrip()

    # Append second distinct rule
    result2 = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "When running db migrations",
            "--rule",
            "Always include a rollback step",
            "--rationale",
            "Prevents stuck migration states",
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result2.returncode == 0
    updated = overlay_file.read_text(encoding="utf-8")
    assert "### Rule: Do not import from private internals; use public API" in updated
    assert "### Rule: Always include a rollback step" in updated
    assert "- **Rationale:** Prevents stuck migration states" in updated
    assert updated.count("### Rule:") == 2
    assert updated.endswith("\n")

    # Custom overlay under docs/dev/project/
    custom_overlay = "docs/dev/project/db-rules.md"
    result3 = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Writing raw SQL",
            "--rule",
            "Use parameterized queries",
            "--overlay",
            custom_overlay,
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result3.returncode == 0
    custom_file = tmp_path / custom_overlay
    assert custom_file.exists()
    assert custom_file.read_text(encoding="utf-8").startswith("# Db Rules\n\n")


def test_record_friction_rejection_agents_md(tmp_path: Path):
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Editing prompts",
            "--rule",
            "Keep instructions thin",
            "--overlay",
            "AGENTS.md",
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "Refusing to write to AGENTS.md" in (result.stderr + result.stdout)

    result2 = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Editing prompts",
            "--rule",
            "Keep instructions thin",
            "--overlay",
            "template/AGENTS.md",
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result2.returncode == 1
    assert "Refusing to write to AGENTS.md" in (result2.stderr + result2.stdout)

    with pytest.raises(ValueError, match="Refusing to write to AGENTS.md"):
        check_sdd_docs.record_friction(
            tmp_path,
            trigger="Any trigger",
            rule="Any rule",
            overlay="AGENTS.md",
            write=True,
        )


def test_record_friction_deduplication(tmp_path: Path):
    # First write
    check_sdd_docs.record_friction(
        tmp_path,
        trigger="Editing frontend components",
        rule="Do not import from private internals; use public API",
        write=True,
    )
    overlay_file = tmp_path / "docs/dev/project/learned-rules.md"
    assert overlay_file.exists()
    assert overlay_file.read_text(encoding="utf-8").count("### Rule:") == 1

    # Exact duplicate via CLI
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "Editing frontend components",
            "--rule",
            "Do not import from private internals; use public API",
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "Warning: Rule matching trigger or constraint already exists" in result.stdout
    assert "Skipping duplicate insertion" in result.stdout
    assert overlay_file.read_text(encoding="utf-8").count("### Rule:") == 1

    # Substring duplicate via CLI
    result2 = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "record-friction",
            "--trigger",
            "frontend components",
            "--rule",
            "Some completely different rule phrasing",
            "--write",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result2.returncode == 0
    assert "Warning: Rule matching trigger or constraint already exists" in result2.stdout
    assert overlay_file.read_text(encoding="utf-8").count("### Rule:") == 1

    # Substring constraint via module function
    res = check_sdd_docs.record_friction(
        tmp_path,
        trigger="Unrelated trigger",
        rule="use public API",
        write=True,
    )
    assert res.duplicate is True
    assert res.written is False
    assert overlay_file.read_text(encoding="utf-8").count("### Rule:") == 1


def test_record_friction_overlay_validation_exempt(tmp_path: Path):
    _valid_pair(tmp_path)
    _write(tmp_path / "docs/dev/workflows/handhold.md", "# Handhold\n")
    check_sdd_docs.record_friction(
        tmp_path,
        trigger="Exemption check trigger",
        rule="Exemption check constraint",
        write=True,
    )
    overlay_file = tmp_path / "docs/dev/project/learned-rules.md"
    assert overlay_file.exists()

    violations = check_sdd_docs.validate_repository(tmp_path)
    # Ensure no orphan-overlay violation for learned-rules.md
    orphan_codes = [v.code for v in violations if "learned-rules.md" in v.path]
    assert orphan_codes == []


def test_audit_loop_healthy_baton(tmp_path: Path):
    handoff_dir = tmp_path / "docs/dev/handoffs"
    handoff_dir.mkdir(parents=True)
    handoff_file = handoff_dir / "2026-11-06-task-4.md"
    handoff_content = """# Handoff: Task 4

PHASE RESULT: PASS
Tasks: [4]
Verify: pytest tests/test_check_sdd_docs.py -k test_audit_loop -q
MSW Audit: PASS
Escalation Tripwires: NONE
Telemetry: ToolCalls: 10 | Starvation: NONE
Commit: a1b2c3d
"""
    handoff_file.write_text(handoff_content, encoding="utf-8")

    report = check_sdd_docs.audit_loop(tmp_path, handoff_file)
    assert report.status == "HEALTHY"
    assert report.phase_result == "PASS"
    assert report.tasks == [4]
    assert report.verify == "pytest tests/test_check_sdd_docs.py -k test_audit_loop -q"
    assert report.tool_calls == 10
    assert report.search_ops is None
    assert report.bottlenecks == []
    assert report.hard_block is False
    assert report.tripwire_fired is False
    assert report.exit_code() == 0

    # CLI test
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "audit-loop",
            "docs/dev/handoffs/2026-11-06-task-4.md",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "Status: HEALTHY" in result.stdout
    assert "No bottlenecks detected" in result.stdout


def test_audit_loop_missing_or_vague_verify(tmp_path: Path):
    handoff_dir = tmp_path / "docs/dev/handoffs"
    handoff_dir.mkdir(parents=True)
    vague_file = handoff_dir / "2026-11-06-vague.md"
    vague_file.write_text(
        """PHASE RESULT: PASS
Tasks: [1]
Verify: TODO
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )

    report = check_sdd_docs.audit_loop(tmp_path, vague_file)
    assert report.status == "BOTTLENECKS DETECTED"
    assert report.exit_code() == 0  # Info-only warning, not hard block
    assert any("Vague or non-actionable" in b for b in report.bottlenecks)

    missing_file = handoff_dir / "2026-11-06-missing.md"
    missing_file.write_text(
        """PHASE RESULT: PASS
Tasks: [2]
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )
    report2 = check_sdd_docs.audit_loop(tmp_path, missing_file)
    assert report2.status == "BOTTLENECKS DETECTED"
    assert any("Missing `Verify:` command" in b for b in report2.bottlenecks)


def test_audit_loop_tripwire_fired_and_hard_block(tmp_path: Path):
    handoff_dir = tmp_path / "docs/dev/handoffs"
    handoff_dir.mkdir(parents=True)
    tripwire_file = handoff_dir / "2026-11-06-tripwire.md"
    tripwire_file.write_text(
        """PHASE RESULT: HARD_BLOCK
Tasks: [3]
Verify: pytest tests/ -q
MSW Audit: PASS
Escalation Tripwires: FIRED: root cause in different subsystem
""",
        encoding="utf-8",
    )

    report = check_sdd_docs.audit_loop(tmp_path, tripwire_file)
    assert report.status == "BOTTLENECKS DETECTED"
    assert report.hard_block is True
    assert report.tripwire_fired is True
    assert report.exit_code() == 1
    assert any("Escalation tripwire fired" in b for b in report.bottlenecks)
    assert any("Phase reported HARD_BLOCK" in b for b in report.bottlenecks)

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "audit-loop",
            str(tripwire_file),
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "Status: BOTTLENECKS DETECTED" in result.stdout
    assert "Escalation tripwire fired" in result.stdout


def test_audit_loop_transcript_starvation_and_high_tool_count(tmp_path: Path):
    transcript_file = tmp_path / "transcript.jsonl"
    lines = []
    # 26 tool calls, 4 rg searches
    for i in range(22):
        lines.append(
            json.dumps(
                {
                    "step_index": i,
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [
                        {
                            "name": "read_file",
                            "args": {"Path": f"src/file_{i}.py"},
                        }
                    ],
                }
            )
        )
    for i in range(4):
        lines.append(
            json.dumps(
                {
                    "step_index": 22 + i,
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [
                        {
                            "name": "run_command",
                            "args": {"CommandLine": f"rg 'pattern_{i}' src/"},
                        }
                    ],
                }
            )
        )
    # Add final message containing baton with context starvation
    lines.append(
        json.dumps(
            {
                "step_index": 26,
                "type": "PLANNER_RESPONSE",
                "content": """Completed task.
PHASE RESULT: PASS
Tasks: [4]
Verify: pytest tests/test_foo.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
Telemetry: ToolCalls: 26 | Starvation: missing contracts.json mapping
""",
            }
        )
    )
    transcript_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    report = check_sdd_docs.audit_loop(tmp_path, transcript_file)
    assert report.target_type == "transcript"
    assert report.status == "BOTTLENECKS DETECTED"
    assert report.tool_calls == 26
    assert report.search_ops == 4
    assert any("High tool call count" in b for b in report.bottlenecks)
    assert any("Repeated repository searches" in b for b in report.bottlenecks)
    assert any("Context starvation reported" in b for b in report.bottlenecks)
    assert report.exit_code() == 0  # Info-only warning without tripwire/hard_block


def test_audit_loop_default_finds_newest_handoff_and_json_flag(tmp_path: Path):
    handoff_dir = tmp_path / "docs/dev/handoffs"
    handoff_dir.mkdir(parents=True)
    older = handoff_dir / "2026-11-01-phase-1.md"
    older.write_text(
        """PHASE RESULT: PASS
Tasks: [1]
Verify: pytest tests/test_1.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )
    newer = handoff_dir / "2026-11-05-phase-2.md"
    newer.write_text(
        """PHASE RESULT: PASS
Tasks: [2]
Verify: pytest tests/test_2.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )

    report = check_sdd_docs.audit_loop(tmp_path)
    assert "2026-11-05-phase-2.md" in report.target
    assert report.tasks == [2]

    # CLI --json test
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "audit-loop",
            "--json",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["status"] == "HEALTHY"
    assert data["tasks"] == [2]
    assert data["verify"] == "pytest tests/test_2.py -q"
    assert "2026-11-05-phase-2.md" in data["target"]


def _setup_can_auto_advance_repo(tmp_path: Path) -> Path:
    _valid_pair(tmp_path)
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")

    handoff_dir = tmp_path / "docs" / "dev" / "handoffs"
    handoff_dir.mkdir(parents=True, exist_ok=True)
    handoff_file = handoff_dir / "2026-08-24-example.md"
    handoff_file.write_text(
        """# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

## Status

Mid-flight.

PHASE RESULT: PASS
Tasks: [1]
Verify: pytest tests/test_foo.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
Commit: <hash>
""",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "add handoff")
    return handoff_file


def test_can_auto_advance_succeeds_on_clean_verified_phase(tmp_path: Path):
    _setup_can_auto_advance_repo(tmp_path)

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is True
    assert result.exit_code() == 0
    assert result.format_text() == "AUTO_ADVANCE: OK"

    # Test CLI invocation
    cli_result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "can-auto-advance",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert cli_result.returncode == 0
    assert "AUTO_ADVANCE: OK" in cli_result.stdout

    # Test CLI --json output
    cli_json = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "can-auto-advance",
            "--json",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert cli_json.returncode == 0
    data = json.loads(cli_json.stdout)
    assert data["status"] == "OK"
    assert data["auto_advance"] is True
    assert data["reasons"] == []


def test_can_auto_advance_blocks_on_dirty_worktree(tmp_path: Path):
    _setup_can_auto_advance_repo(tmp_path)

    # Introduce uncommitted dirty file
    (tmp_path / "dirty.txt").write_text("uncommitted changes\n", encoding="utf-8")

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is False
    assert result.exit_code() == 1
    assert any("Worktree is dirty" in r for r in result.reasons)

    cli_result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "can-auto-advance",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert cli_result.returncode == 1
    assert "HALT: Worktree is dirty" in cli_result.stdout


def test_can_auto_advance_blocks_when_tripwire_fired(tmp_path: Path):
    handoff_file = _setup_can_auto_advance_repo(tmp_path)
    handoff_file.write_text(
        """# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

PHASE RESULT: PASS
Tasks: [1]
Verify: pytest tests/test_foo.py -q
MSW Audit: PASS
Escalation Tripwires: FIRED: root cause in different subsystem
""",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "update tripwire")

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is False
    assert result.exit_code() == 1
    assert any("Escalation tripwire fired" in r for r in result.reasons)

    cli_result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "can-auto-advance",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert cli_result.returncode == 1
    assert "HALT: Escalation tripwire fired" in cli_result.stdout


def test_can_auto_advance_blocks_when_baton_status_is_hard_block_or_incomplete(tmp_path: Path):
    handoff_file = _setup_can_auto_advance_repo(tmp_path)

    # Test HARD_BLOCK
    handoff_file.write_text(
        """# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

PHASE RESULT: HARD_BLOCK
Tasks: [1]
Verify: pytest tests/test_foo.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "hard block")

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is False
    assert any("Phase result is HARD_BLOCK" in r for r in result.reasons)

    # Test INCOMPLETE
    handoff_file.write_text(
        """# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

PHASE RESULT: INCOMPLETE
Tasks: [1]
Verify: pytest tests/test_foo.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "incomplete")

    result2 = check_sdd_docs.can_auto_advance(tmp_path)
    assert result2.ok is False
    assert any("Phase result is INCOMPLETE" in r for r in result2.reasons)
    assert result2.format_text().startswith("HALT:")


def test_parse_baton_fields_parses_decisions():
    text_none = "PHASE RESULT: DONE\nDecisions: NONE\n"
    assert check_sdd_docs._parse_baton_fields(text_none)["decisions"] == "NONE"

    text_ids = "PHASE RESULT: SOFT_HOLD\nDecisions: D1, D2\n"
    assert check_sdd_docs._parse_baton_fields(text_ids)["decisions"] == "D1, D2"

    text_md = "PHASE RESULT: SOFT_HOLD\n- **Decisions**: `D1, D2`\n"
    assert check_sdd_docs._parse_baton_fields(text_md)["decisions"] == "D1, D2"


def test_can_auto_advance_accepts_done_and_soft_hold_with_decisions(tmp_path: Path):
    handoff_file = _setup_can_auto_advance_repo(tmp_path)

    for status_val, decisions_val in [("DONE", "NONE"), ("SOFT_HOLD", "D1")]:
        handoff_file.write_text(
            f"""# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

PHASE RESULT: {status_val}
Tasks: [2]
Verify: pytest tests/test_foo.py -q
MSW Audit: PASS
Escalation Tripwires: NONE
Decisions: {decisions_val}
""",
            encoding="utf-8",
        )
        _git(tmp_path, "add", ".")
        _git(tmp_path, "commit", "-m", f"baton {status_val}")

        result = check_sdd_docs.can_auto_advance(tmp_path)
        assert result.ok is True
        assert result.exit_code() == 0
        assert result.format_text() == "AUTO_ADVANCE: OK"


def test_can_auto_advance_blocks_on_missing_or_vague_verify_command(tmp_path: Path):
    handoff_file = _setup_can_auto_advance_repo(tmp_path)

    # Missing Verify command
    handoff_file.write_text(
        """# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

PHASE RESULT: PASS
Tasks: [1]
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "missing verify")

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is False
    assert any("Missing `Verify:` command" in r for r in result.reasons)

    # Vague Verify command
    handoff_file.write_text(
        """# Handoff: example

**Date:** 2026-08-24
**Plan:** `docs/dev/plans/2026-08-09-example.md`

PHASE RESULT: PASS
Tasks: [1]
Verify: todo
MSW Audit: PASS
Escalation Tripwires: NONE
""",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "vague verify")

    result2 = check_sdd_docs.can_auto_advance(tmp_path)
    assert result2.ok is False
    assert any("Vague or non-actionable `Verify:` command" in r for r in result2.reasons)


def test_can_auto_advance_blocks_on_contract_authority_change(tmp_path: Path):
    _setup_can_auto_advance_repo(tmp_path)
    _registry(tmp_path)
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "add registry")

    # Modifying contracts.json in a phase commit requires human review
    contracts_file = tmp_path / "docs/dev/contracts.json"
    contracts_file.write_text(contracts_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "modify contracts registry")

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is False
    assert any("Contract registry docs/dev/contracts.json modified" in r for r in result.reasons)


def _ledger_pair(
    root: Path,
    *,
    archived: bool = False,
    plan_status: str = "In progress",
    spec_status: str = "Approved for implementation",
    ledger_body: str = "",
) -> None:
    prefix = "archive/2026-11/" if archived else ""
    spec_path = f"docs/dev/specs/{prefix}2026-11-25-ledger-design.md"
    plan_path = f"docs/dev/plans/{prefix}2026-11-25-ledger.md"
    _write(
        root / spec_path,
        f"# Ledger Spec\n\n**Status:** {spec_status}\n**Plan:** `{plan_path}`\n",
    )
    _write(
        root / plan_path,
        f"# Ledger Plan\n\n**Status:** {plan_status}\n**Spec:** `{spec_path}`\n{ledger_body}",
    )


def test_decision_ledger_active_plan_allows_pending_and_blocked(tmp_path: Path):
    ledger = (
        "\n## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| D1 | 1 | abc1234 | Cache TTL | 5m | 1m, 15m | Easy | PENDING |\n"
        "| D2 | 2 | def5678 | Auth provider | OAuth | SAML | Hard | blocked |\n"
    )
    _ledger_pair(tmp_path, plan_status="In progress", ledger_body=ledger)
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_decision_ledger_done_and_archived_reject_unratified(tmp_path: Path):
    ledger = (
        "\n## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| D1 | 1 | abc1234 | Cache TTL | 5m | 1m | Easy | PENDING |\n"
        "| D2 | 2 | def5678 | Auth provider | OAuth | SAML | Hard | BLOCKED |\n"
    )
    _ledger_pair(
        tmp_path,
        archived=True,
        plan_status="Done",
        spec_status="Shipped",
        ledger_body=ledger,
    )
    violations = check_sdd_docs.validate_repository(tmp_path)
    codes = [v.code for v in violations]
    assert codes == ["unratified-decisions"]
    assert "D1" in violations[0].message
    assert "D2" in violations[0].message


def test_decision_ledger_done_unarchived_rejects_unratified(tmp_path: Path):
    ledger = (
        "\n## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| D1 | 1 | abc1234 | Cache TTL | 5m | 1m | Easy | pending |\n"
    )
    _ledger_pair(
        tmp_path,
        archived=False,
        plan_status="Done",
        spec_status="Approved for implementation",
        ledger_body=ledger,
    )
    violations = check_sdd_docs.validate_repository(tmp_path)
    assert any(
        v.code == "unratified-decisions" and "D1" in v.message for v in violations
    )


def test_decision_ledger_done_archived_ratified_and_revised_pass(tmp_path: Path):
    ledger = (
        "\n## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| D1 | 1 | abc1234 | Cache TTL | 5m | 1m | Easy | RATIFIED |\n"
        "| D2 | 2 | def5678 | Auth provider | OAuth | SAML | Easy | revised |\n"
    )
    _ledger_pair(
        tmp_path,
        archived=True,
        plan_status="Done",
        spec_status="Shipped",
        ledger_body=ledger,
    )
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_decision_ledger_rejects_invalid_status(tmp_path: Path):
    ledger = (
        "\n## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| D1 | 1 | abc1234 | Cache TTL | 5m | 1m | Easy | MAYBE |\n"
    )
    _ledger_pair(tmp_path, plan_status="In progress", ledger_body=ledger)
    violations = check_sdd_docs.validate_repository(tmp_path)
    assert [v.code for v in violations] == ["invalid-decision-status"]
    assert "MAYBE" in violations[0].message


def test_decision_ledger_absent_or_empty_table_passes(tmp_path: Path):
    _ledger_pair(tmp_path, plan_status="In progress", ledger_body="")
    assert check_sdd_docs.validate_repository(tmp_path) == []

    empty_ledger = (
        "\n## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )
    _ledger_pair(
        tmp_path,
        archived=True,
        plan_status="Done",
        spec_status="Shipped",
        ledger_body=empty_ledger,
    )
    assert check_sdd_docs.validate_repository(tmp_path) == []


def test_status_reports_decision_counts_in_json_and_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    root = _registry_repo(tmp_path)
    plan_with = root / "docs/dev/plans/2026-11-25-with-ledger.md"
    _write(
        plan_with,
        "# With Ledger\n\n"
        "**Status:** In progress\n"
        "**Spec:** `docs/dev/specs/2026-08-23-widget-design.md`\n\n"
        "## Decision Ledger\n\n"
        "| ID | Task | Commit | Decision / Ambiguity | Choice Taken | Alternatives | Reversibility | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| D1 | 1 | abc | A | B | C | Easy | PENDING |\n"
        "| D2 | 1 | abc | D | E | F | Easy | pending |\n"
        "| D3 | 2 | def | G | H | I | Hard | BLOCKED |\n"
        "| D4 | 3 | ghi | J | K | L | Easy | RATIFIED |\n",
    )
    plan_zero = root / "docs/dev/plans/2026-11-25-no-ledger.md"
    _write(
        plan_zero,
        "# No Ledger\n\n"
        "**Status:** In progress\n"
        "**Spec:** `docs/dev/specs/2026-08-23-widget-design.md`\n",
    )

    state = check_sdd_docs.repository_status(root)
    plans_by_path = {p["path"]: p for p in state["plans"]}
    assert plans_by_path["docs/dev/plans/2026-11-25-with-ledger.md"]["pending_decisions"] == 2
    assert plans_by_path["docs/dev/plans/2026-11-25-with-ledger.md"]["blocked_decisions"] == 1
    assert plans_by_path["docs/dev/plans/2026-11-25-no-ledger.md"]["pending_decisions"] == 0
    assert plans_by_path["docs/dev/plans/2026-11-25-no-ledger.md"]["blocked_decisions"] == 0

    check_sdd_docs._print_status(state)
    out = capsys.readouterr().out
    assert "Decisions: 2 pending ratification, 1 blocked" in out
    assert out.count("Decisions:") == 1


def test_phase_worker_sample_baton_parses_and_passes_can_auto_advance(tmp_path: Path):
    phase_worker = (
        Path(__file__).parents[1] / "docs" / "dev" / "workflows" / "phase-worker.md"
    )
    text = phase_worker.read_text(encoding="utf-8")
    _, _, output_section = text.partition("## Output format")
    assert output_section, "phase-worker.md missing ## Output format section"
    _, _, fenced = output_section.partition("```markdown\n")
    sample_block, sep, _ = fenced.partition("\n```")
    assert sep, "phase-worker.md missing fenced markdown baton sample"

    expected_keys = {
        "phase_result",
        "tasks",
        "verify",
        "msw_audit",
        "escalation_tripwires",
        "decisions",
        "telemetry",
        "commit",
        "handoff",
    }
    parsed_sample = check_sdd_docs._parse_baton_fields(sample_block)
    assert expected_keys <= set(parsed_sample)

    concrete = sample_block
    replacements = [
        ("DONE | SOFT_HOLD | HARD_BLOCK | INCOMPLETE", "DONE"),
        ("[numbers]", "[1]"),
        ("<concrete command>", "pytest tests/test_foo.py -q"),
        ("<details or PASS>", "PASS"),
        ("NONE | FIRED: <trigger>", "NONE"),
        ("NONE | D1, D2", "D1"),
        ("ToolCalls: <N> | Starvation: NONE | <note>", "ToolCalls: 12 | Starvation: NONE"),
        ("<hash or none>", "HEAD"),
        ("<path>", "docs/dev/handoffs/2026-08-24-example.md"),
    ]
    for placeholder, value in replacements:
        assert placeholder in concrete, f"Missing expected placeholder: {placeholder}"
        concrete = concrete.replace(placeholder, value, 1)

    parsed_concrete = check_sdd_docs._parse_baton_fields(concrete)
    assert expected_keys <= set(parsed_concrete)
    assert parsed_concrete["phase_result"] == "DONE"
    assert parsed_concrete["decisions"] == "D1"
    assert parsed_concrete["tool_calls"] == "12"
    assert parsed_concrete["starvation"] == "NONE"

    handoff_file = _setup_can_auto_advance_repo(tmp_path)
    handoff_file.write_text(
        "# Handoff: example\n\n"
        "**Date:** 2026-08-24\n"
        "**Plan:** `docs/dev/plans/2026-08-09-example.md`\n\n"
        f"{concrete}\n",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "phase worker sample baton")

    result = check_sdd_docs.can_auto_advance(tmp_path)
    assert result.ok is True
    assert result.exit_code() == 0
    assert result.format_text() == "AUTO_ADVANCE: OK"
