"""Validate the repository's canonical SDD documentation contracts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

SPEC_STATUSES = {
    "Draft",
    "In Review",
    "Approved for implementation",
    "Shipped",
    "Superseded",
}
PLAN_STATUSES = {"Not started", "In progress", "Blocked", "Done"}
NO_PLAN_MARKER = "_(not yet written)_"
STATUS_RE = re.compile(r"^\*\*Status:\*\*\s*(.+?)\s*$")
LINK_RE = re.compile(r"^\*\*(Spec|Plan):\*\*\s*(.+?)\s*$")
BACKTICK_PATH_RE = re.compile(r"`(docs/dev/[^`]+\.md)`")
HEADER_LIMIT = 24
HANDOFF_DIR = "docs/dev/handoffs"
HANDOFF_NAME_RE = re.compile(r"^(\d{4})-(\d{2})-\d{2}-[a-z0-9][a-z0-9-]*\.md$")
MISPLACED_HANDOFF_GLOBS = ("docs/handoff-*.md", "docs/archive/handoff-*.md")
CONTRACT_REGISTRY = "docs/dev/contracts.json"
PREFLIGHT_RECEIPT = ".sdd/preflight-receipt.json"
DOMAIN_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CURRENT_SPEC_STATUSES = {"Draft", "In Review", "Approved for implementation"}
AUTHORITY_ROLES = {"contract", "refines", "context"}


@dataclass(frozen=True, order=True)
class Violation:
    path: str
    line: int
    code: str
    message: str

    def format(self) -> str:
        return f"{self.path}:{self.line}: {self.code}: {self.message}"


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


# Docs that count even before they are committed: a fresh spec or plan must be
# linkable from its partner in the same commit.
UNTRACKED_DOC_DIRS = ("docs/dev/specs", "docs/dev/plans", "docs/dev/handoffs")
# Never walked when git is unavailable: generated or third-party trees.
PRUNED_DIRS = frozenset(
    {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache",
     ".pytest_cache", ".ruff_cache", "dist", "build", ".sdd"}
)


def _tracked_files(root: Path) -> set[str]:
    """Files git tracks under *root*, which must be the repository's top level.

    A *root* nested inside some other repository (a vendored copy, a temp dir
    under a repo at /) is treated as "not a git repository" rather than
    silently reporting that nothing is tracked.
    """
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if Path(top).resolve() != root.resolve():
        raise subprocess.CalledProcessError(1, "git rev-parse", output=top)
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def _walk_files(root: Path, base: Path) -> set[str]:
    """Every file under *base*, as root-relative POSIX paths, skipping PRUNED_DIRS."""
    found: set[str] = set()
    for directory, subdirs, files in os.walk(base):
        subdirs[:] = [d for d in subdirs if d not in PRUNED_DIRS]
        rel_dir = Path(directory).relative_to(root).as_posix()
        prefix = "" if rel_dir == "." else f"{rel_dir}/"
        found.update(prefix + name for name in files)
    return found


def _repository_files(root: Path) -> set[str]:
    """Tracked files plus untracked docs. Cost is O(tracked + docs), never O(tree)."""
    try:
        tracked = _tracked_files(root)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return _walk_files(root, root)
    for rel in UNTRACKED_DOC_DIRS:
        base = root / rel
        if base.is_dir():
            tracked |= _walk_files(root, base)
    return tracked


def _markdown_files(root: Path, category: str) -> list[Path]:
    base = root / "docs" / "dev" / category
    if not base.exists():
        return []
    return sorted(path for path in base.rglob("*.md") if path.name != "_TEMPLATE.md")


def _metadata(
    lines: list[str], pattern: re.Pattern[str]
) -> list[tuple[int, re.Match[str]]]:
    matches: list[tuple[int, re.Match[str]]] = []
    for index, line in enumerate(lines[:HEADER_LIMIT], start=1):
        match = pattern.fullmatch(line.rstrip("\r\n"))
        if match:
            matches.append((index, match))
    return matches


def _validate_status(
    root: Path,
    path: Path,
    allowed: set[str],
    lines: list[str] | None = None,
) -> tuple[list[Violation], str | None]:
    relative = _relative(path, root)
    if lines is None:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    matches = _metadata(lines, STATUS_RE)
    if not matches:
        return [
            Violation(relative, 1, "missing-status", "missing canonical status line")
        ], None
    violations: list[Violation] = []
    if len(matches) > 1:
        violations.append(
            Violation(
                relative, matches[1][0], "duplicate-status", "multiple status lines"
            )
        )
    line_number, match = matches[0]
    status = match.group(1)
    if status not in allowed:
        expected = ", ".join(sorted(allowed))
        violations.append(
            Violation(
                relative,
                line_number,
                "invalid-status",
                f"{status!r} is not one of: {expected}",
            )
        )
    return violations, status


def _validate_link(
    root: Path,
    path: Path,
    kind: str,
    repository_files: set[str],
    lines: list[str] | None = None,
) -> tuple[list[Violation], str | None]:
    relative = _relative(path, root)
    if lines is None:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    matches = [item for item in _metadata(lines, LINK_RE) if item[1].group(1) == kind]
    if not matches:
        return [
            Violation(relative, 1, "missing-link", f"missing **{kind}:** header")
        ], None
    violations: list[Violation] = []
    if len(matches) > 1:
        violations.append(
            Violation(
                relative, matches[1][0], "duplicate-link", f"multiple {kind} headers"
            )
        )
    line_number, match = matches[0]
    value = match.group(2)
    if kind == "Plan" and value == NO_PLAN_MARKER:
        return violations, None
    path_match = BACKTICK_PATH_RE.search(value)
    if not path_match:
        violations.append(
            Violation(
                relative,
                line_number,
                "invalid-link",
                f"**{kind}:** must contain one backticked docs/dev path",
            )
        )
        return violations, None
    target = path_match.group(1)
    if target not in repository_files:
        violations.append(
            Violation(
                relative,
                line_number,
                "missing-target",
                f"{target} does not resolve exactly",
            )
        )
    return violations, target


def _validate_archive_pair(
    root: Path,
    path: Path,
    target: str | None,
) -> list[Violation]:
    if target is None:
        return []
    relative = _relative(path, root)
    source_archived = "/archive/" in relative
    target_archived = "/archive/" in target
    if source_archived != target_archived:
        return [
            Violation(
                relative,
                1,
                "archive-mismatch",
                f"archive location does not match paired artifact {target}",
            )
        ]
    return []


COMPLETED_SPEC_STATUSES = {"Shipped", "Superseded"}
COMPLETED_PLAN_STATUSES = {"Done"}
DECISION_STATUSES = {"PENDING", "BLOCKED", "RATIFIED", "REVISED"}
UNRATIFIED_DECISION_STATUSES = {"PENDING", "BLOCKED"}
DECISION_LEDGER_HEADING_RE = re.compile(r"^##\s+Decision Ledger\s*$")
TABLE_SEP_CELL_RE = re.compile(r"^:?-{2,}:?$")


def _split_markdown_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _parse_decision_ledger(lines: list[str]) -> list[dict[str, Any]]:
    """Parse data rows from a plan's optional ``## Decision Ledger`` table."""
    in_section = False
    header: list[str] | None = None
    in_body = False
    status_idx = -1
    id_idx = 0
    rows: list[dict[str, Any]] = []

    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.rstrip("\r\n").strip()
        if not in_section:
            if DECISION_LEDGER_HEADING_RE.fullmatch(stripped):
                in_section = True
            continue
        if re.match(r"^#{1,2}\s+", stripped):
            break
        if not stripped.startswith("|"):
            if in_body:
                break
            continue
        cells = _split_markdown_row(stripped)
        if header is None:
            header = cells
            lower_headers = [cell.lower() for cell in header]
            status_idx = (
                lower_headers.index("status") if "status" in lower_headers else -1
            )
            id_idx = lower_headers.index("id") if "id" in lower_headers else 0
            continue
        if not in_body:
            if cells and all(TABLE_SEP_CELL_RE.fullmatch(cell) for cell in cells):
                in_body = True
                continue
            in_body = True
        raw_status = cells[status_idx] if (-len(cells) <= status_idx < len(cells)) else ""
        row_id = (
            cells[id_idx]
            if (0 <= id_idx < len(cells) and cells[id_idx])
            else f"row-{line_no}"
        )
        rows.append({"line": line_no, "id": row_id, "status": raw_status})
    return rows


def _validate_decision_ledger(
    root: Path,
    path: Path,
    status: str | None,
    lines: list[str],
) -> list[Violation]:
    if path.name == "_TEMPLATE.md":
        return []
    rows = _parse_decision_ledger(lines)
    if not rows:
        return []
    relative = _relative(path, root)
    violations: list[Violation] = []
    unratified: list[tuple[int, str]] = []
    for row in rows:
        raw_status = str(row["status"])
        normalized = raw_status.upper()
        if normalized not in DECISION_STATUSES:
            expected = ", ".join(sorted(DECISION_STATUSES))
            violations.append(
                Violation(
                    relative,
                    int(row["line"]),
                    "invalid-decision-status",
                    f"decision {row['id']!r} has invalid status {raw_status!r}; "
                    f"expected one of: {expected}",
                )
            )
            continue
        if normalized in UNRATIFIED_DECISION_STATUSES:
            unratified.append((int(row["line"]), str(row["id"])))
    if ((status in COMPLETED_PLAN_STATUSES) or ("/archive/" in relative)) and unratified:
        ids = ", ".join(row_id for _, row_id in unratified)
        violations.append(
            Violation(
                relative,
                unratified[0][0],
                "unratified-decisions",
                f"closed or archived plan has unratified decisions: {ids} "
                "(all rows must be RATIFIED or REVISED)",
            )
        )
    return violations


def _validate_archive_required(
    root: Path,
    path: Path,
    status: str | None,
    completed_statuses: set[str],
) -> list[Violation]:
    if status is None or status not in completed_statuses:
        return []
    relative = _relative(path, root)
    if "/archive/" not in relative:
        expected = ", ".join(sorted(completed_statuses))
        return [
            Violation(
                relative,
                1,
                "archive-required",
                f"completed artifact ({status}) must live under archive/; expected status to be one of: {expected}",
            )
        ]
    return []


def _validate_handoffs(root: Path) -> list[Violation]:
    """Handoffs live only in docs/dev/handoffs/, one active baton per plan."""
    violations: list[Violation] = []

    for pattern in MISPLACED_HANDOFF_GLOBS:
        for path in sorted(root.glob(pattern)):
            violations.append(
                Violation(
                    _relative(path, root),
                    1,
                    "handoff-location",
                    f"handoff must live under {HANDOFF_DIR}/ "
                    f"(active) or {HANDOFF_DIR}/archive/YYYY-MM/ (closed)",
                )
            )

    base = root / "docs" / "dev" / "handoffs"
    if not base.exists():
        return violations

    active_plans: dict[str, str] = {}
    for path in sorted(base.rglob("*.md")):
        relative = _relative(path, root)
        if path.parent == base:
            if path.name in {"README.md", "_TEMPLATE.md"}:
                continue
            if not HANDOFF_NAME_RE.fullmatch(path.name):
                violations.append(
                    Violation(
                        relative,
                        1,
                        "handoff-name",
                        "handoff filename must be YYYY-MM-DD-<slug>.md",
                    )
                )
                continue
            for plan in _handoff_plan_paths(path):
                if plan in active_plans:
                    violations.append(
                        Violation(
                            relative,
                            1,
                            "handoff-superseded",
                            "second active handoff for "
                            f"{plan}; archive {active_plans[plan]} "
                            "- one active baton per plan",
                        )
                    )
                else:
                    active_plans[plan] = relative
            continue

        parts = path.relative_to(base).parts
        match = HANDOFF_NAME_RE.fullmatch(path.name)
        if parts[0] != "archive" or len(parts) != 3 or match is None:
            violations.append(
                Violation(
                    relative,
                    1,
                    "handoff-name",
                    "archived handoff must be archive/YYYY-MM/YYYY-MM-DD-<slug>.md",
                )
            )
            continue
        expected = f"{match.group(1)}-{match.group(2)}"
        if parts[1] != expected:
            violations.append(
                Violation(
                    relative,
                    1,
                    "handoff-archive-month",
                    f"archive month folder must match the filename date ({expected})",
                )
            )
    return violations


def _handoff_plan_paths(path: Path) -> set[str]:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()[:HEADER_LIMIT]
    except OSError:
        return set()
    return {
        candidate
        for line in lines
        for candidate in BACKTICK_PATH_RE.findall(line)
        if candidate.startswith("docs/dev/plans/")
    }


def _validate_harnesses(root: Path, repository_files: set[str]) -> list[Violation]:
    violations: list[Violation] = []
    # Harness directories may hold pointers, never copies of the process.
    # See docs/dev/harnesses/README.md for the layering rule this enforces.
    forbidden_parts = {
        ".kilo/agents",
        ".kilocode/agents",
        ".roo/agents",
        ".claude/agents",
        ".claude/skills",
        ".codex/skills",
    }
    for relative in sorted(repository_files):
        # Cheap string tests first; touch the disk only for real candidates.
        if not relative.endswith(".md") or not any(
            relative == part or relative.startswith(f"{part}/")
            for part in forbidden_parts
        ):
            continue
        path = root / relative
        if not path.is_file():
            continue
        targets = POINTER_MARKER.findall(path.read_text(encoding="utf-8-sig"))
        if len(targets) == 1:
            target = targets[0]
            if not target.startswith("docs/dev/project/") and target in repository_files:
                continue
        violations.append(
            Violation(
                relative,
                1,
                "copied-harness-doc",
                "harness file must be a pointer carrying exactly one marker line "
                "`<!-- dev-process-kit:pointer docs/dev/<path>.md -->` naming an "
                "existing docs/dev file outside docs/dev/project/",
            )
        )
    return violations


POINTER_MARKER = re.compile(
    r"^<!-- dev-process-kit:pointer (docs/dev/\S+\.md) -->[ \t]*$", re.MULTILINE
)
OVERLAY_DIR = "docs/dev/project/"


def _validate_overlays(repository_files: set[str]) -> list[Violation]:
    """Every docs/dev/project/<path> must extend a kit file at docs/dev/<path>."""
    return [
        Violation(
            relative,
            1,
            "orphan-overlay",
            f"overlay has no kit file to extend at docs/dev/{relative[len(OVERLAY_DIR):]}",
        )
        for relative in sorted(repository_files)
        if relative.startswith(OVERLAY_DIR)
        and relative.endswith(".md")
        and relative != "docs/dev/project/learned-rules.md"
        and f"docs/dev/{relative[len(OVERLAY_DIR):]}" not in repository_files
    ]


KIT_STAMP = ".dev-process-kit.json"


def _validate_kit_drift(root: Path) -> list[Violation]:
    """Pure kit files edited in place.

    The next update replaces them, so a local edit is lost silently. Change
    it upstream, or move the rule into a file the kit treats as yours.
    """
    try:
        stamp = json.loads((root / KIT_STAMP).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    files = stamp.get("files") if isinstance(stamp, dict) else None
    if not isinstance(files, dict):
        return []
    violations: list[Violation] = []
    for relative, expected in sorted(files.items()):
        path = root / relative
        if not isinstance(expected, str) or not path.is_file():
            continue
        # CRLF normalised to LF, as in bootstrap's stamp: a checkout's
        # line-ending setting must not read as drift.
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != expected:
            violations.append(
                Violation(
                    relative,
                    1,
                    "kit-file-drift",
                    "edited since bootstrap; the next kit update will overwrite it "
                    "(change it upstream, or re-run bootstrap to restore it)",
                )
            )
    return violations


def load_contract_registry(root: Path) -> tuple[dict[str, Any] | None, list[Violation]]:
    path = root / CONTRACT_REGISTRY
    if not path.exists():
        return None, []
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        line = getattr(error, "lineno", 1)
        return None, [
            Violation(
                CONTRACT_REGISTRY, line, "invalid-contract-registry-json", str(error)
            )
        ]
    if not isinstance(value, dict):
        return None, [
            Violation(
                CONTRACT_REGISTRY,
                1,
                "invalid-contract-registry-fields",
                "top level must be an object with exactly version and domains",
            )
        ]
    return value, []


def _authority_status(path: Path) -> str | None:
    for line in path.read_text(encoding="utf-8-sig").splitlines()[:HEADER_LIMIT]:
        match = re.match(r"^-?\s*\*\*Status:\*\*\s*(.+)$", line)
        if match:
            return match.group(1).strip().strip("*")
    return None


@cache
def _glob_regex(pattern: str) -> re.Pattern[str]:
    """Compile a repo-relative glob into an anchored regex.

    ``**`` is recursive (crosses ``/``), ``*`` and ``?`` are not. Python's
    ``PurePosixPath.match`` treats ``**`` as a single segment, which silently
    unmapped every nested file under a governed domain; this does not.
    """
    out: list[str] = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif char == "*":
            out.append("[^/]*")
            index += 1
        elif char == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(char))
            index += 1
    return re.compile(f"^{''.join(out)}$")


def path_matches(candidate: str, pattern: str) -> bool:
    """True when repo-relative *candidate* is governed by *pattern*."""
    return bool(_glob_regex(pattern).fullmatch(candidate.strip("/")))


def _pattern_samples(pattern: str) -> set[str]:
    """Concrete probe paths a pattern could plausibly govern."""
    samples = set()
    for deep in ("sample/item", "sample", ""):
        candidate = pattern.replace("**", deep).replace("*", "sample")
        candidate = re.sub(r"/{2,}", "/", candidate).strip("/")
        if candidate:
            samples.add(candidate)
    return samples


def _patterns_overlap(left: str, right: str) -> bool:
    """Heuristic: two globs overlap if either's probe paths match the other."""
    for candidate in _pattern_samples(left) | _pattern_samples(right):
        if path_matches(candidate, left) and path_matches(candidate, right):
            return True
    return False


def validate_contract_registry(
    root: Path, registry: dict[str, Any], repository_files: set[str] | None = None
) -> list[Violation]:
    violations: list[Violation] = []
    if repository_files is None:
        repository_files = _repository_files(root)
    if set(registry) != {"version", "domains"}:
        violations.append(
            Violation(
                CONTRACT_REGISTRY,
                1,
                "invalid-contract-registry-fields",
                "top level must contain exactly version and domains",
            )
        )
    if registry.get("version") != 1:
        violations.append(
            Violation(
                CONTRACT_REGISTRY,
                1,
                "unsupported-contract-registry-version",
                f"expected version 1, got {registry.get('version')!r}",
            )
        )
    domains = registry.get("domains")
    if not isinstance(domains, list) or not domains:
        violations.append(
            Violation(
                CONTRACT_REGISTRY,
                1,
                "invalid-contract-domains",
                "domains must be a non-empty array",
            )
        )
        return violations

    seen_ids: set[str] = set()
    seen_globs: dict[str, str] = {}
    valid_globs: list[tuple[str, str]] = []
    for index, domain in enumerate(domains, start=1):
        if not isinstance(domain, dict) or set(domain) != {
            "id",
            "summary",
            "paths",
            "authorities",
        }:
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    index,
                    "invalid-contract-domain-fields",
                    "domain must contain exactly id, summary, paths, and authorities",
                )
            )
            continue
        domain_id = domain.get("id")
        if not isinstance(domain_id, str) or not DOMAIN_ID_RE.fullmatch(domain_id):
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    index,
                    "invalid-contract-domain-id",
                    f"invalid lowercase kebab-case id {domain_id!r}",
                )
            )
        if domain_id in seen_ids:
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    index,
                    "duplicate-contract-domain",
                    f"duplicate domain id {domain_id!r}",
                )
            )
        if isinstance(domain_id, str):
            seen_ids.add(domain_id)
        if not isinstance(domain.get("summary"), str) or not domain["summary"].strip():
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    index,
                    "invalid-contract-domain-summary",
                    f"domain {domain_id!r} summary must be non-empty",
                )
            )
        paths = domain.get("paths")
        if (
            not isinstance(paths, list)
            or not paths
            or not all(isinstance(item, str) and item for item in paths)
        ):
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    index,
                    "invalid-contract-paths",
                    f"domain {domain_id!r} paths must be a non-empty string array",
                )
            )
        else:
            for pattern in paths:
                owner = seen_globs.get(pattern)
                if owner is not None:
                    violations.append(
                        Violation(
                            CONTRACT_REGISTRY,
                            index,
                            "duplicate-contract-glob",
                            f"glob {pattern!r} is repeated by {owner!r} and {domain_id!r}",
                        )
                    )
                else:
                    seen_globs[pattern] = str(domain_id)
                    valid_globs.append((str(domain_id), pattern))

        authorities = domain.get("authorities")
        if not isinstance(authorities, list) or not authorities:
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    index,
                    "invalid-contract-authorities",
                    f"domain {domain_id!r} authorities must be a non-empty array",
                )
            )
            continue
        for authority in authorities:
            if not isinstance(authority, dict) or set(authority) != {"path", "role"}:
                violations.append(
                    Violation(
                        CONTRACT_REGISTRY,
                        index,
                        "invalid-contract-authority-fields",
                        "authority must contain exactly path and role",
                    )
                )
                continue
            authority_path = authority.get("path")
            role = authority.get("role")
            if role not in AUTHORITY_ROLES:
                violations.append(
                    Violation(
                        CONTRACT_REGISTRY,
                        index,
                        "invalid-contract-authority-role",
                        f"unknown authority role {role!r}",
                    )
                )
                continue
            if (
                not isinstance(authority_path, str)
                or authority_path not in repository_files
            ):
                violations.append(
                    Violation(
                        CONTRACT_REGISTRY,
                        index,
                        "missing-contract-authority",
                        f"{authority_path!r} does not resolve exactly",
                    )
                )
                continue
            if role == "context":
                continue
            status = _authority_status(root / authority_path)
            active_spec = (
                authority_path.startswith("docs/dev/specs/")
                and "/archive/" not in authority_path
                and status in CURRENT_SPEC_STATUSES
            )
            accepted_adr = authority_path.startswith("docs/dev/adr/") and bool(
                status and status.upper().startswith("ACCEPTED")
            )
            if not (active_spec or accepted_adr):
                violations.append(
                    Violation(
                        CONTRACT_REGISTRY,
                        index,
                        "invalid-current-contract-authority",
                        f"{authority_path} is not an active spec or accepted ADR",
                    )
                )

    for left_index, (left_domain, left_pattern) in enumerate(valid_globs):
        for right_domain, right_pattern in valid_globs[left_index + 1 :]:
            if left_domain == right_domain or not _patterns_overlap(
                left_pattern, right_pattern
            ):
                continue
            violations.append(
                Violation(
                    CONTRACT_REGISTRY,
                    1,
                    "overlapping-contract-glob",
                    f"{left_domain}:{left_pattern} overlaps {right_domain}:{right_pattern}",
                )
            )
    return violations


def _normalize_candidate(root: Path, value: str | Path) -> str:
    text = str(value).replace("\\", "/")
    root_text = root.resolve().as_posix().rstrip("/")
    if text.lower().startswith(f"{root_text.lower()}/"):
        text = text[len(root_text) + 1 :]
    return text.removeprefix("./")


class ContractRegistryError(RuntimeError):
    """The registry exists but cannot be trusted to answer a preflight query.

    Callers must fail closed on this. Returning "no mapped contract" for a
    malformed registry silently disables every gate built on top of it.
    """

    def __init__(self, violations: list[Violation]) -> None:
        super().__init__("; ".join(v.format() for v in violations))
        self.violations = violations


def preflight_paths(root: Path, paths: Sequence[str | Path]) -> list[dict[str, Any]]:
    """Return the contract domains governing *paths*.

    Raises ContractRegistryError if the registry is present but invalid.
    An absent registry is a legitimate "not adopted yet" state and returns [].
    """
    registry, violations = load_contract_registry(root)
    if violations:
        raise ContractRegistryError(violations)
    if registry is None:
        return []
    structural = validate_contract_registry(root, registry)
    if structural:
        raise ContractRegistryError(structural)
    normalized = list(dict.fromkeys(_normalize_candidate(root, path) for path in paths))
    matches: list[dict[str, Any]] = []
    for domain in registry["domains"]:
        matched = [
            candidate
            for candidate in normalized
            if any(path_matches(candidate, pattern) for pattern in domain["paths"])
        ]
        if matched:
            matches.append(
                {
                    "id": domain["id"],
                    "summary": domain["summary"],
                    "matched_paths": matched,
                    "authorities": domain["authorities"],
                }
            )
    return matches


def _authority_digest(root: Path, authority_path: str) -> str:
    """Content hash of an authority, so edits to it invalidate old receipts."""
    try:
        data = (root / authority_path).read_bytes()
    except OSError:
        return "missing"
    return hashlib.sha256(data).hexdigest()[:16]


def required_authorities(domains: list[dict[str, Any]]) -> list[str]:
    """Authority paths a mapped edit must have surfaced, in registry order."""
    seen: dict[str, None] = {}
    for domain in domains:
        for authority in domain["authorities"]:
            if authority["role"] in {"contract", "refines"}:
                seen.setdefault(authority["path"], None)
    return list(seen)


def record_preflight(root: Path, domains: list[dict[str, Any]]) -> None:
    """Write the receipt proving these authorities were surfaced to the agent.

    Harness-neutral by construction: the receipt is produced by running the
    preflight command, which every harness and every human can run.
    """
    if not domains:
        return
    path = root / PREFLIGHT_RECEIPT
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            existing = {}
    except (OSError, json.JSONDecodeError):
        existing = {}
    for authority in required_authorities(domains):
        existing[authority] = _authority_digest(root, authority)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(existing, indent=2, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


def outstanding_authorities(root: Path, domains: list[dict[str, Any]]) -> list[str]:
    """Required authorities with no current receipt (never read, or changed since)."""
    required = required_authorities(domains)
    if not required:
        return []
    try:
        receipt = json.loads((root / PREFLIGHT_RECEIPT).read_text(encoding="utf-8"))
        if not isinstance(receipt, dict):
            receipt = {}
    except (OSError, json.JSONDecodeError):
        receipt = {}
    return [
        authority
        for authority in required
        if receipt.get(authority) != _authority_digest(root, authority)
    ]


def _print_preflight(domains: list[dict[str, Any]]) -> None:
    if not domains:
        print("No mapped architectural contract.")
        return
    for index, domain in enumerate(domains):
        if index:
            print()
        print(f"DOMAIN {domain['id']}")
        print(domain["summary"])
        for authority in domain["authorities"]:
            print(f"READ {authority['role']} {authority['path']}")


def changed_contract_domains(
    root: Path, base: str, head: str = "HEAD"
) -> list[dict[str, Any]]:
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...{head}"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return preflight_paths(root, result.stdout.splitlines())


def impact_repository(
    root: Path, base: str, head: str, acknowledgement: str
) -> tuple[list[dict[str, Any]], list[Violation]]:
    domains = changed_contract_domains(root, base, head)
    if not domains:
        return [], []
    lines = [line.strip() for line in acknowledgement.splitlines()]
    values = [
        line.removeprefix("Contract impact:").strip()
        for line in lines
        if line.startswith("Contract impact:")
    ]
    if not values:
        return domains, [
            Violation(
                "<contract-impact>",
                1,
                "missing-contract-impact-ack",
                "mapped changes require a Contract impact acknowledgement",
            )
        ]
    value = values[0]
    if re.fullmatch(r"none\s+[—-]\s+\S.+", value):
        return domains, []
    valid_paths = {
        authority["path"]
        for domain in domains
        for authority in domain["authorities"]
        if authority["role"] in {"contract", "refines"}
    }
    referenced = [part.strip() for part in value.split(",") if part.strip()]
    invalid = [path for path in referenced if path not in valid_paths]
    if not referenced or invalid:
        return domains, [
            Violation(
                "<contract-impact>",
                1,
                "invalid-contract-impact-path",
                f"unknown affected authority path(s): {', '.join(invalid or referenced)}",
            )
        ]
    return domains, []


# --------------------------------------------------------------------------
# status / progress / accept-gate — harness-neutral session state and gates.
# Any harness (or a human) runs these; nothing here is tool-specific.
# --------------------------------------------------------------------------

TRACKER_ROW_RE = re.compile(r"^\|\s*\d+\s*\|.*\|\s*([^|]+?)\s*\|\s*$")
TRACKER_TASK_RE = re.compile(r"^\|\s*(\d+)\s*\|.*\|\s*([^|]+?)\s*\|\s*$")
STATUS_SYMBOLS = {"todo": "☐", "wip": "▶", "done": "✅", "blocked": "⛔"}
PHASE_STATUS_SYMBOLS = {
    "DONE": "✅",
    "SOFT_HOLD": "✅",
    "HARD_BLOCK": "⛔",
    "INCOMPLETE": "▶",
}
SESSION_STATE = ".sdd/session.json"
SESSION_MAX_AGE_SECONDS = 8 * 3600
AGENTS_TOKEN_ADVISORY = 3000
ALWAYS_LOADED_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    ".cursor/rules/sdd.mdc",
    ".kilocode/rules/sdd.md",
    ".roo/rules/sdd.md",
)
MCP_CONFIG_FILES = (
    ".mcp.json",
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".cursor/mcp.json",
    ".kilocode/mcp.json",
    ".roo/mcp.json",
)
HEAVY_MCP_PATTERNS = ("browser", "playwright", "puppeteer", "devtools", "chrome")


def _estimate_tokens(data: bytes) -> int:
    normalized = data.replace(b"\r\n", b"\n")
    return (len(normalized) + 3) // 4 if normalized else 0


def _context_footprint(root: Path) -> dict[str, Any]:
    """Measure always-loaded instruction files so per-turn bloat is visible."""
    files: list[dict[str, Any]] = []
    agents_tokens = 0
    total_tokens = 0
    for relative in ALWAYS_LOADED_FILES:
        path = root / relative
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        tokens = _estimate_tokens(data)
        if relative == "AGENTS.md":
            agents_tokens = tokens
        total_tokens += tokens
        files.append({"path": relative, "bytes": len(data), "tokens": tokens})
    return {
        "agents_md_tokens": agents_tokens,
        "total_tokens": total_tokens,
        "files": files,
    }


def _validate_instruction_budget(root: Path) -> list[Violation]:
    """Enforce an owner-configured AGENTS.md token ceiling when set in the stamp."""
    try:
        stamp = json.loads((root / KIT_STAMP).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    limit = stamp.get("max_agents_md_tokens") if isinstance(stamp, dict) else None
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        return []
    agents_path = root / "AGENTS.md"
    if not agents_path.is_file():
        return []
    try:
        tokens = _estimate_tokens(agents_path.read_bytes())
    except OSError:
        return []
    if tokens <= limit:
        return []
    return [
        Violation(
            "AGENTS.md",
            1,
            "agents-md-budget",
            f"AGENTS.md is ~{tokens} tokens (owner limit {limit}); move domain "
            "reference prose to docs/dev/project/ overlays so it is not billed every turn",
        )
    ]


def _active_mcp_servers(root: Path) -> tuple[list[str], list[str]]:
    """Discover enabled MCP servers and flag high-overhead browser/DOM servers."""
    active: dict[str, str] = {}
    for relative in MCP_CONFIG_FILES:
        path = root / relative
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        servers = payload.get("mcpServers")
        if not isinstance(servers, dict):
            continue
        for name, config in servers.items():
            if not isinstance(name, str) or not name:
                continue
            if isinstance(config, dict) and config.get("disabled") is True:
                continue
            serialized = json.dumps(config).lower() if isinstance(config, dict) else ""
            active.setdefault(name, f"{name.lower()} {serialized}")
    names = sorted(active)
    heavy = [
        name
        for name in names
        if any(pattern in active[name] for pattern in HEAVY_MCP_PATTERNS)
    ]
    return names, heavy


def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return ""
    return result.stdout


def _worktrees(root: Path) -> list[dict[str, str]]:
    """Parse `git worktree list --porcelain` into path + branch pairs."""
    out = _git(root, "worktree", "list", "--porcelain")
    if not out:
        return []
    entries: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in out.splitlines():
        if not line.strip():
            if current:
                entries.append(current)
                current = {}
            continue
        if line.startswith("worktree "):
            current["path"] = line.removeprefix("worktree ").strip()
        elif line.startswith("branch "):
            ref = line.removeprefix("branch ").strip()
            current["branch"] = ref.removeprefix("refs/heads/")
    if current:
        entries.append(current)
    return entries


def _default_base_ref(root: Path) -> str:
    for candidate in ("main", "master"):
        if _git(root, "rev-parse", "--verify", candidate).strip():
            return candidate
    return "HEAD"


def _parked_branches(
    root: Path, worktrees: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Inspect `park/*` branches in one pass for Handhold."""
    raw = _git(root, "branch", "--list", "park/*", "--format=%(refname:short)")
    if not raw.strip():
        return []
    root_resolved = root.resolve()
    other_worktree_branches = {
        wt.get("branch", "")
        for wt in worktrees
        if wt.get("branch")
        and wt.get("path")
        and Path(wt["path"]).resolve() != root_resolved
    }
    base = _default_base_ref(root)
    parked: list[dict[str, Any]] = []
    for branch in sorted(line.strip() for line in raw.splitlines() if line.strip()):
        active_elsewhere = branch in other_worktree_branches
        commits = [
            line.strip()
            for line in _git(root, "log", "--oneline", f"{base}..{branch}").splitlines()
            if line.strip()
        ]
        cherry_lines = [
            line.strip()
            for line in _git(root, "cherry", base, branch).splitlines()
            if line.strip()
        ]
        has_unmerged = any(line.startswith("+") for line in cherry_lines)
        stale = not commits or (bool(cherry_lines) and not has_unmerged)
        parked.append(
            {
                "branch": branch,
                "commits": commits,
                "active_in_worktree": active_elsewhere,
                "stale": stale,
            }
        )
    return parked


def check_session_hygiene(
    root: Path,
    branch: str,
    in_progress_plans: Sequence[str],
    *,
    reset: bool = False,
    record: bool = False,
    now: float | None = None,
) -> list[str]:
    """Detect task/branch switches or >=8h sessions using local .sdd/session.json."""
    timestamp = time.time() if now is None else now
    state_path = root / SESSION_STATE
    current_plans = sorted(in_progress_plans)
    existing: dict[str, Any] | None = None
    if not reset and state_path.is_file():
        try:
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, json.JSONDecodeError):
            existing = None

    advisories: list[str] = []
    started_at = timestamp
    if existing is not None:
        old_branch = existing.get("branch")
        old_plans = existing.get("active_plans")
        raw_started = existing.get("started_at")
        if isinstance(raw_started, (int, float)):
            started_at = float(raw_started)
        branch_switched = (
            isinstance(old_branch, str)
            and bool(old_branch)
            and bool(branch)
            and old_branch != branch
        )
        plans_switched = (
            isinstance(old_plans, list)
            and bool(old_plans)
            and bool(current_plans)
            and sorted(str(p) for p in old_plans) != current_plans
        )
        if branch_switched:
            advisories.append(
                f"Branch changed since session start ({old_branch} -> {branch}). "
                "Start a fresh session (/clear) so prior task context is not billed every turn."
            )
            started_at = timestamp
        elif plans_switched:
            advisories.append(
                f"Active plan changed ({', '.join(str(p) for p in old_plans or [])} -> "
                f"{', '.join(current_plans)}). Start a fresh session (/clear) to shed prior context."
            )
            started_at = timestamp
        elif timestamp - started_at >= SESSION_MAX_AGE_SECONDS:
            hours = int((timestamp - started_at) // 3600)
            advisories.append(
                f"Session state is {hours}h old (>=8h). Stop or /clear long-running sessions, "
                "then run `python3 scripts/check_sdd_docs.py status --reset-session`."
            )

    if record or reset:
        payload = {
            "branch": branch,
            "active_plans": current_plans,
            "started_at": timestamp if reset else started_at,
            "updated_at": timestamp,
        }
        try:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(
                json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
            )
        except OSError:
            pass
    return advisories


def plan_progress(path: Path) -> dict[str, int]:
    """Count task-tracker rows by status symbol."""
    counts = {key: 0 for key in STATUS_SYMBOLS}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = TRACKER_ROW_RE.match(line.rstrip())
        if not match:
            continue
        cell = match.group(1)
        for key, symbol in STATUS_SYMBOLS.items():
            if symbol in cell:
                counts[key] += 1
                break
    return counts


def _handoff_notes(root: Path) -> list[str]:
    notes = [
        _relative(path, root)
        for path in sorted((root / "docs" / "dev" / "handoffs").glob("*.md"))
        if path.name not in {"_TEMPLATE.md", "README.md"}
    ]
    notes += [
        _relative(path, root) for path in sorted((root / "docs").glob("handoff-*.md"))
    ]
    return sorted(notes)


def repository_status(
    root: Path, *, reset_session: bool = False, record_session: bool = False
) -> dict[str, Any]:
    """Everything a fresh session or Handhold turn needs in one CLI call."""
    root = root.resolve()
    active_specs = []
    for path in _markdown_files(root, "specs"):
        if "/archive/" in _relative(path, root):
            continue
        _, status = _validate_status(root, path, SPEC_STATUSES)
        active_specs.append({"path": _relative(path, root), "status": status})
    active_plans = []
    for path in _markdown_files(root, "plans"):
        if "/archive/" in _relative(path, root):
            continue
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        _, status = _validate_status(root, path, PLAN_STATUSES, lines)
        ledger_rows = _parse_decision_ledger(lines)
        pending_decisions = sum(
            1 for row in ledger_rows if str(row["status"]).upper() == "PENDING"
        )
        blocked_decisions = sum(
            1 for row in ledger_rows if str(row["status"]).upper() == "BLOCKED"
        )
        active_plans.append(
            {
                "path": _relative(path, root),
                "status": status,
                "tasks": plan_progress(path),
                "pending_decisions": pending_decisions,
                "blocked_decisions": blocked_decisions,
            }
        )
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    dirty = [line[3:] for line in _git(root, "status", "--porcelain").splitlines()]
    recent_commits = [
        line.strip()
        for line in _git(root, "log", "--oneline", "-3").splitlines()
        if line.strip()
    ]
    stashes = [
        line.strip()
        for line in _git(root, "stash", "list").splitlines()
        if line.strip()
    ]
    worktrees = _worktrees(root)
    parked = _parked_branches(root, worktrees)
    footprint = _context_footprint(root)
    mcp_servers, heavy_mcp = _active_mcp_servers(root)
    in_progress = [
        str(plan["path"]) for plan in active_plans if plan["status"] == "In progress"
    ]
    advisories = check_session_hygiene(
        root,
        branch,
        in_progress,
        reset=reset_session,
        record=record_session,
    )
    return {
        "branch": branch,
        "specs": active_specs,
        "plans": active_plans,
        "handoffs": _handoff_notes(root),
        "uncommitted": dirty,
        "recent_commits": recent_commits,
        "stash_count": len(stashes),
        "worktrees": worktrees,
        "parked": parked,
        "context_footprint": footprint,
        "active_mcp_servers": mcp_servers,
        "heavy_mcp_servers": heavy_mcp,
        "session_advisories": advisories,
    }


def _print_status(state: dict[str, Any]) -> None:
    print(f"BRANCH {state['branch'] or '(unknown)'}")
    if state.get("recent_commits"):
        print(f"HEAD   {state['recent_commits'][0]}")
    if state["handoffs"]:
        print("\nHANDOFF NOTES (read the newest first)")
        for note in state["handoffs"][-3:]:
            print(f"  {note}")
    if state["plans"]:
        print("\nACTIVE PLANS (the tracker is the source of truth for progress)")
        for plan in state["plans"]:
            tasks = plan["tasks"]
            total = sum(tasks.values())
            summary = f"{tasks['done']}/{total} done" if total else "no tracker rows"
            extra = f", {tasks['blocked']} blocked" if tasks["blocked"] else ""
            print(f"  [{plan['status']}] {plan['path']} - {summary}{extra}")
            pending = plan.get("pending_decisions", 0)
            blocked = plan.get("blocked_decisions", 0)
            if pending or blocked:
                parts = []
                if pending:
                    parts.append(f"{pending} pending ratification")
                if blocked:
                    parts.append(f"{blocked} blocked")
                print(f"    Decisions: {', '.join(parts)}")
    if state["specs"]:
        print("\nACTIVE SPECS")
        for spec in state["specs"]:
            print(f"  [{spec['status']}] {spec['path']}")
    if not (state["plans"] or state["specs"] or state["handoffs"]):
        print("\nNo active SDD artifacts. Small change? Build and verify directly.")
    if state["uncommitted"]:
        print(f"\nUNCOMMITTED {len(state['uncommitted'])} path(s)")
        for entry in state["uncommitted"][:10]:
            print(f"  {entry}")
        if len(state["uncommitted"]) > 10:
            print(f"  ... {len(state['uncommitted']) - 10} more")
    if state.get("stash_count"):
        print(f"\nSTASHES {state['stash_count']}")
    if state.get("parked"):
        print("\nPARKED BRANCHES")
        for item in state["parked"]:
            if item["active_in_worktree"]:
                tag = "active in another worktree"
            elif item["stale"]:
                tag = "stale (patch-equivalent to base)"
            else:
                head_summary = item["commits"][0] if item["commits"] else "no commits"
                tag = f"{len(item['commits'])} commit(s) — {head_summary}"
            print(f"  {item['branch']}: {tag}")
    footprint = state.get("context_footprint") or {}
    agents_tokens = footprint.get("agents_md_tokens", 0)
    if agents_tokens >= AGENTS_TOKEN_ADVISORY:
        print(
            f"\nCONTEXT FOOTPRINT: AGENTS.md is ~{agents_tokens} tokens — move domain "
            "reference prose to docs/dev/project/ overlays so it is not billed every turn."
        )
    heavy_mcp = state.get("heavy_mcp_servers") or []
    if heavy_mcp:
        print(
            f"\nMCP HYGIENE: active heavy MCP server(s): {', '.join(heavy_mcp)} — "
            "turn off when not needed; prefer CLI runners (e.g. playwright test) for verification."
        )
    for advisory in state.get("session_advisories") or []:
        print(f"\nSESSION HYGIENE: {advisory}")


def accept_gate(
    root: Path,
    plan_path: str | Path,
    commit: str,
    handoff_path: str | Path,
    files: Sequence[str | Path],
    tasks: Sequence[int] = (),
    phase_status: str = "DONE",
    archived_handoff: str | Path | None = None,
) -> list[Violation]:
    """Run the Super Looper mechanical artifact accept-gate in one call."""
    root = root.resolve()
    plan_rel = _normalize_candidate(root, plan_path)
    handoff_rel = _normalize_candidate(root, handoff_path)
    normalized_files = [_normalize_candidate(root, item) for item in files]
    archived_rel = (
        _normalize_candidate(root, archived_handoff)
        if archived_handoff and str(archived_handoff).lower() != "none"
        else None
    )
    violations: list[Violation] = []

    resolved_commit = _git(root, "rev-parse", "--verify", f"{commit}^{{commit}}").strip()
    if not resolved_commit:
        violations.append(
            Violation(
                plan_rel,
                1,
                "missing-phase-commit",
                f"claimed commit {commit!r} does not exist in git",
            )
        )
        return violations

    short_commit = resolved_commit[:7]
    changed_paths = [
        line.strip()
        for line in _git(
            root, "diff-tree", "--no-commit-id", "--name-only", "-r", resolved_commit
        ).splitlines()
        if line.strip()
    ]
    handoff_file = root / handoff_rel
    if (
        not handoff_file.is_file()
        or not handoff_rel.startswith("docs/dev/handoffs/")
        or "/archive/" in handoff_rel
    ):
        violations.append(
            Violation(
                handoff_rel,
                1,
                "missing-phase-handoff",
                "active handoff baton must exist under docs/dev/handoffs/",
            )
        )
    else:
        handoff_text = handoff_file.read_text(encoding="utf-8-sig")
        if (
            handoff_rel not in changed_paths
            and commit not in handoff_text
            and short_commit not in handoff_text
        ):
            violations.append(
                Violation(
                    handoff_rel,
                    1,
                    "handoff-commit-mismatch",
                    f"handoff was not committed in {short_commit} and does not reference it",
                )
            )

    if archived_rel:
        archived_file = root / archived_rel
        prior_active = root / "docs/dev/handoffs" / Path(archived_rel).name
        if not archived_file.is_file() or prior_active.exists():
            violations.append(
                Violation(
                    archived_rel,
                    1,
                    "unarchived-prior-handoff",
                    "prior handoff baton was not moved to docs/dev/handoffs/archive/",
                )
            )

    plan_file = root / plan_rel
    if not plan_file.is_file():
        violations.append(
            Violation(plan_rel, 1, "missing-plan", f"plan {plan_rel} does not exist")
        )
    else:
        plan_text = plan_file.read_text(encoding="utf-8-sig")
        expected_symbol = PHASE_STATUS_SYMBOLS.get(phase_status.upper(), "✅")
        rows: dict[int, str] = {}
        for line in plan_text.splitlines():
            match = TRACKER_TASK_RE.match(line.rstrip())
            if match:
                rows[int(match.group(1))] = match.group(2)
        for task_num in tasks:
            cell = rows.get(task_num)
            if cell is None or expected_symbol not in cell:
                violations.append(
                    Violation(
                        plan_rel,
                        1,
                        "tracker-status-mismatch",
                        f"task {task_num} status does not match {phase_status} "
                        f"(expected {expected_symbol})",
                    )
                )
        if phase_status.upper() in {"DONE", "SOFT_HOLD"}:
            parts = plan_text.split("## Verification log", maxsplit=1)
            if len(parts) < 2 or "PASS" not in parts[1]:
                violations.append(
                    Violation(
                        plan_rel,
                        1,
                        "missing-verification-log",
                        "plan Verification log has no PASS entry",
                    )
                )

    allowed_exact = {plan_rel, handoff_rel, *normalized_files}
    if archived_rel:
        allowed_exact.add(archived_rel)
        allowed_exact.add(f"docs/dev/handoffs/{Path(archived_rel).name}")

    def _is_allowed(candidate: str) -> bool:
        if candidate in allowed_exact:
            return True
        return any(
            path_matches(candidate, pattern)
            or candidate.startswith(pattern.rstrip("/") + "/")
            for pattern in normalized_files
        )

    for changed in changed_paths:
        if not _is_allowed(changed):
            violations.append(
                Violation(
                    changed,
                    1,
                    "unauthorized-phase-file",
                    f"commit {short_commit} modified {changed} outside packed files allowlist",
                )
            )

    if phase_status.upper() in {"DONE", "SOFT_HOLD"}:
        dirty_paths = [
            line[3:].strip()
            for line in _git(root, "status", "--porcelain").splitlines()
            if len(line) > 3
        ]
        for dirty in dirty_paths:
            if _is_allowed(dirty):
                violations.append(
                    Violation(
                        dirty,
                        1,
                        "uncommitted-phase-file",
                        f"packed path {dirty} has uncommitted changes after {phase_status}",
                    )
                )

    return sorted(set(violations))


def progress_gate(root: Path, strict: bool) -> tuple[list[str], list[Violation]]:
    """Remind (or require) that an in-progress plan is updated alongside code.

    Advisory by default: a blocking gate that misfires teaches people to bypass
    the hook, and bypassing is the thing this kit exists to prevent.
    """
    root = root.resolve()
    staged = [
        line.strip()
        for line in _git(root, "diff", "--cached", "--name-only").splitlines()
        if line.strip()
    ]
    if not staged:
        return [], []
    code_changes = [
        path
        for path in staged
        if not path.startswith("docs/") and not path.endswith(".md")
    ]
    if not code_changes:
        return [], []
    stale: list[str] = []
    for path in _markdown_files(root, "plans"):
        relative = _relative(path, root)
        if "/archive/" in relative:
            continue
        _, status = _validate_status(root, path, PLAN_STATUSES)
        if status == "In progress" and relative not in staged:
            stale.append(relative)
    if not stale or not strict:
        return stale, []
    return stale, [
        Violation(
            plan,
            1,
            "stale-plan-tracker",
            "in-progress plan not updated alongside staged code changes",
        )
        for plan in stale
    ]


def validate_repository(root: Path) -> list[Violation]:
    root = root.resolve()
    repository_files = _repository_files(root)
    violations: list[Violation] = []
    for path in _markdown_files(root, "specs"):
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        status_violations, status = _validate_status(root, path, SPEC_STATUSES, lines)
        violations.extend(status_violations)
        violations.extend(
            _validate_archive_required(root, path, status, COMPLETED_SPEC_STATUSES)
        )
        link_violations, target = _validate_link(
            root, path, "Plan", repository_files, lines
        )
        violations.extend(link_violations)
        violations.extend(_validate_archive_pair(root, path, target))
    for path in _markdown_files(root, "plans"):
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        status_violations, status = _validate_status(root, path, PLAN_STATUSES, lines)
        violations.extend(status_violations)
        violations.extend(
            _validate_archive_required(root, path, status, COMPLETED_PLAN_STATUSES)
        )
        link_violations, target = _validate_link(
            root, path, "Spec", repository_files, lines
        )
        violations.extend(link_violations)
        violations.extend(_validate_archive_pair(root, path, target))
        violations.extend(_validate_decision_ledger(root, path, status, lines))
    violations.extend(_validate_handoffs(root))
    violations.extend(_validate_harnesses(root, repository_files))
    violations.extend(_validate_overlays(repository_files))
    violations.extend(_validate_kit_drift(root))
    violations.extend(_validate_instruction_budget(root))
    registry, registry_violations = load_contract_registry(root)
    violations.extend(registry_violations)
    if registry is not None:
        violations.extend(validate_contract_registry(root, registry, repository_files))
    return sorted(set(violations))


@dataclass(frozen=True)
class FrictionResult:
    entry: str
    overlay_path: Path
    written: bool
    duplicate: bool
    message: str


def format_friction_rule(
    trigger: str,
    rule: str,
    rationale: str = "",
    compile_hook: str | None = None,
) -> str:
    summary = rule.strip().splitlines()[0].rstrip(".")
    if len(summary) > 70:
        summary = summary[:67] + "..."
    rat = (
        rationale.strip()
        if rationale and rationale.strip()
        else "User-directed corrective feedback"
    )
    lines = [
        f"### Rule: {summary}",
        f"- **Trigger:** {trigger.strip()}",
        f"- **Constraint:** {rule.strip()}",
        f"- **Rationale:** {rat}",
    ]
    if compile_hook and compile_hook.strip():
        lines.append(f"- **Compile Hook:** {compile_hook.strip()}")
    return "\n".join(lines)


def is_duplicate_friction_rule(content: str, trigger: str, rule: str) -> bool:
    if not content.strip():
        return False
    t_clean = trigger.strip().lower()
    r_clean = rule.strip().lower()

    # Rule-structured trigger & constraint matching
    trigger_matches = re.findall(
        r"-\s+\*\*Trigger:\*\*\s*(.+)", content, re.IGNORECASE
    )
    for existing_t in trigger_matches:
        et = existing_t.strip().lower()
        if et and (et in t_clean or t_clean in et):
            return True

    constraint_matches = re.findall(
        r"-\s+\*\*Constraint:\*\*\s*(.+)", content, re.IGNORECASE
    )
    for existing_c in constraint_matches:
        ec = existing_c.strip().lower()
        if ec and (ec in r_clean or r_clean in ec):
            return True

    # Fallback to direct substring matching in content
    if t_clean in content.lower() or r_clean in content.lower():
        return True

    return False


def _relative_or_str(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, RuntimeError):
        return path.as_posix()


def record_friction(
    root: Path,
    trigger: str,
    rule: str,
    rationale: str = "",
    overlay: str | Path | None = None,
    compile_hook: str | None = None,
    write: bool = False,
) -> FrictionResult:
    if not trigger.strip() or not rule.strip():
        raise ValueError("Both --trigger and --rule must be non-empty strings.")

    target_str = str(overlay or "docs/dev/project/learned-rules.md")
    target_path = Path(target_str)
    if not target_path.is_absolute():
        target_path = root / target_path

    # Refuse if user attempts to point directly to AGENTS.md
    target_name = target_path.name.lower()
    if (
        target_name in ("agents.md", "claude.md")
        or "agents.md" in target_path.as_posix().lower()
    ):
        raise ValueError(
            "Refusing to write to AGENTS.md: global instructions must remain thin. "
            "Use a scoped overlay under docs/dev/project/."
        )

    entry = format_friction_rule(trigger, rule, rationale, compile_hook)
    duplicate = False

    if target_path.exists():
        existing_content = target_path.read_text(encoding="utf-8")
        duplicate = is_duplicate_friction_rule(existing_content, trigger, rule)

    rel_display = _relative_or_str(target_path, root)

    if duplicate:
        if write:
            msg = (
                f"Warning: Rule matching trigger or constraint already exists in "
                f"{rel_display}. Skipping duplicate insertion."
            )
        else:
            msg = (
                f"Warning: Rule matching trigger or constraint already exists in "
                f"{rel_display}."
            )
        return FrictionResult(
            entry=entry,
            overlay_path=target_path,
            written=False,
            duplicate=True,
            message=msg,
        )

    if write:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if target_path.exists():
            existing = target_path.read_text(encoding="utf-8")
            if not existing.endswith("\n\n"):
                if existing.endswith("\n"):
                    new_content = existing + "\n" + entry + "\n"
                elif existing:
                    new_content = existing + "\n\n" + entry + "\n"
                else:
                    new_content = entry + "\n"
            else:
                new_content = existing + entry + "\n"
        else:
            stem_title = target_path.stem.replace("-", " ").replace("_", " ").title()
            new_content = f"# {stem_title}\n\n{entry}\n"

        target_path.write_text(new_content, encoding="utf-8")
        return FrictionResult(
            entry=entry,
            overlay_path=target_path,
            written=True,
            duplicate=False,
            message=f"Recorded friction rule in {rel_display}.",
        )

    return FrictionResult(
        entry=entry,
        overlay_path=target_path,
        written=False,
        duplicate=False,
        message="Preview only (use --write to append to overlay file).",
    )


def record_friction_cli(
    root: Path,
    trigger: str,
    rule: str,
    rationale: str = "",
    overlay: str | Path | None = None,
    compile_hook: str | None = None,
    write: bool = False,
) -> int:
    result = record_friction(
        root=root,
        trigger=trigger,
        rule=rule,
        rationale=rationale,
        overlay=overlay,
        compile_hook=compile_hook,
        write=write,
    )
    if not write:
        print(result.entry)
        if result.duplicate:
            print(result.message, file=sys.stderr)
        return 0

    print(result.message)
    return 0


def _parse_task_numbers(raw: str) -> list[int]:
    tasks: list[int] = []
    for token in re.split(r"[,\s]+", raw.strip()):
        if not token:
            continue
        if "-" in token:
            start_s, end_s = token.split("-", maxsplit=1)
            tasks.extend(range(int(start_s), int(end_s) + 1))
        else:
            tasks.append(int(token))
    return tasks


@dataclass
class LoopAuditReport:
    target: str
    target_type: str  # "handoff" or "transcript"
    status: str  # "HEALTHY" or "BOTTLENECKS DETECTED"
    phase_result: str | None = None
    tasks: list[int] = field(default_factory=list)
    verify: str | None = None
    msw_audit: str | None = None
    escalation_tripwires: str | None = None
    telemetry: str | None = None
    tool_calls: int | None = None
    search_ops: int | None = None
    bottlenecks: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    hard_block: bool = False
    tripwire_fired: bool = False

    def exit_code(self) -> int:
        return 1 if (self.hard_block or self.tripwire_fired) else 0

    def format_text(self) -> str:
        lines = [
            f"=== SDD Loop Audit: {self.target} ===",
            f"Status: {self.status}",
            f"Target Type: {self.target_type}",
            "",
            "Baton Telemetry:",
            f"  - Phase Result: {self.phase_result or '(not reported)'}",
            f"  - Tasks: {self.tasks if self.tasks else '(none)'}",
            f"  - Verify: {self.verify or '(missing)'}",
            f"  - MSW Audit: {self.msw_audit or '(none)'}",
            f"  - Escalation Tripwires: {self.escalation_tripwires or 'NONE'}",
            f"  - Telemetry: {self.telemetry or '(none)'}",
        ]
        if self.tool_calls is not None or self.search_ops is not None:
            lines.extend(
                [
                    "",
                    "Transcript Metrics:",
                    f"  - Total Tool Calls: {self.tool_calls if self.tool_calls is not None else 0}",
                    f"  - Search / Grep Operations: {self.search_ops if self.search_ops is not None else 0}",
                ]
            )

        if self.status == "HEALTHY":
            lines.extend(
                [
                    "",
                    "No bottlenecks detected. Phase execution conforms to Super Looper standards.",
                ]
            )
        else:
            if self.bottlenecks:
                lines.extend(
                    [
                        "",
                        "Identified Bottlenecks & Warnings:",
                    ]
                )
                for idx, b in enumerate(self.bottlenecks, 1):
                    lines.append(f"  {idx}. {b}")
            if self.recommendations:
                lines.extend(
                    [
                        "",
                        "Actionable Recommendations:",
                    ]
                )
                for idx, r in enumerate(self.recommendations, 1):
                    lines.append(f"  {idx}. {r}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "target_type": self.target_type,
            "status": self.status,
            "phase_result": self.phase_result,
            "tasks": self.tasks,
            "verify": self.verify,
            "msw_audit": self.msw_audit,
            "escalation_tripwires": self.escalation_tripwires,
            "telemetry": self.telemetry,
            "tool_calls": self.tool_calls,
            "search_ops": self.search_ops,
            "bottlenecks": list(self.bottlenecks),
            "recommendations": list(self.recommendations),
            "hard_block": self.hard_block,
            "tripwire_fired": self.tripwire_fired,
            "exit_code": self.exit_code(),
        }


def _parse_baton_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    patterns = {
        "phase_result": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?PHASE RESULT(?:\*\*)?:\s*([^\r\n]+)",
        "tasks": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Tasks?(?:\*\*)?:\s*([^\r\n]+)",
        "verify": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Verify(?:\*\*)?:\s*([^\r\n]+)",
        "msw_audit": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?MSW Audit(?:\*\*)?:\s*([^\r\n]+)",
        "escalation_tripwires": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Escalation Tripwires?(?:\*\*)?:\s*([^\r\n]+)",
        "decisions": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Decisions?(?:\*\*)?:\s*([^\r\n]+)",
        "telemetry": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Telemetry(?:\*\*)?:\s*([^\r\n]+)",
        "starvation": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Starvation(?:\*\*)?:\s*([^\r\n]+)",
        "commit": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Commit(?:\*\*)?:\s*([^\r\n]+)",
        "handoff": r"(?:^|[\r\n])\s*(?:[-*]\s*)?(?:\*\*)?Handoff(?:\*\*)?:\s*([^\r\n]+)",
    }
    for field_name, pat in patterns.items():
        match = re.search(pat, text, re.IGNORECASE)
        if match:
            val = match.group(1).strip()
            val = val.strip("*_`")
            fields[field_name] = val

    if "starvation" not in fields and "telemetry" in fields:
        starv_match = re.search(r"(?i)Starvation:\s*([^|]+)", fields["telemetry"])
        if starv_match:
            fields["starvation"] = starv_match.group(1).strip().strip("*_`")

    if "tool_calls" not in fields and "telemetry" in fields:
        tc_match = re.search(r"(?i)ToolCalls:\s*(\d+)", fields["telemetry"])
        if tc_match:
            fields["tool_calls"] = tc_match.group(1).strip()

    return fields


def _is_search_operation(t_name: str, t_args: Any) -> bool:
    name_lower = (t_name or "").lower()
    if name_lower in {
        "search_files",
        "file_search",
        "grep",
        "find_in_files",
        "directory_search",
        "code_search",
        "search_codebase",
    }:
        return True
    if name_lower == "run_command":
        cmd = ""
        if isinstance(t_args, dict):
            cmd = str(
                t_args.get("CommandLine")
                or t_args.get("command")
                or t_args.get("cmd")
                or ""
            )
        elif isinstance(t_args, str):
            cmd = t_args
        if re.search(r"\b(rg|ripgrep|grep|findstr|Select-String)\b", cmd, re.IGNORECASE):
            return True
    return False


def _inspect_transcript(file_path: Path) -> tuple[int, int, str]:
    total_tool_calls = 0
    search_ops = 0
    baton_text_lines: list[str] = []

    with file_path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line_str = line.strip()
            if not line_str:
                continue

            parsed_json = None
            if line_str.startswith("{") and line_str.endswith("}"):
                try:
                    parsed_json = json.loads(line_str)
                except (json.JSONDecodeError, ValueError):
                    pass

            if isinstance(parsed_json, dict):
                calls = parsed_json.get("tool_calls")
                if isinstance(calls, list):
                    total_tool_calls += len(calls)
                    for call in calls:
                        if isinstance(call, dict):
                            t_name = (
                                call.get("name")
                                or call.get("function", {}).get("name")
                                or ""
                            )
                            t_args = (
                                call.get("args")
                                or call.get("arguments")
                                or call.get("parameters")
                                or {}
                            )
                            if isinstance(t_args, str):
                                try:
                                    t_args = json.loads(t_args)
                                except (json.JSONDecodeError, ValueError):
                                    pass
                            if _is_search_operation(t_name, t_args):
                                search_ops += 1
                elif (
                    parsed_json.get("type") in ("TOOL_CALL", "tool_call")
                    or "tool_name" in parsed_json
                ):
                    total_tool_calls += 1
                    t_name = parsed_json.get("tool_name") or parsed_json.get("name") or ""
                    t_args = parsed_json.get("args") or parsed_json.get("arguments") or {}
                    if _is_search_operation(t_name, t_args):
                        search_ops += 1

                content = parsed_json.get("content")
                if isinstance(content, str) and "PHASE RESULT" in content:
                    baton_text_lines.append(content)
                elif isinstance(content, list):
                    for part in content:
                        if (
                            isinstance(part, dict)
                            and "text" in part
                            and "PHASE RESULT" in part["text"]
                        ):
                            baton_text_lines.append(part["text"])
            else:
                if "PHASE RESULT" in line_str:
                    baton_text_lines.append(line)
                elif baton_text_lines and any(
                    line_str.lstrip(" -*").startswith(prefix)
                    for prefix in (
                        "Tasks",
                        "Verify",
                        "MSW",
                        "Escalation",
                        "Telemetry",
                        "Commit",
                        "Handoff",
                    )
                ):
                    baton_text_lines.append(line)

                if re.search(
                    r"\b(call_tool|tool_call|invoking tool|run_command)\b",
                    line_str,
                    re.IGNORECASE,
                ):
                    total_tool_calls += 1
                if re.search(
                    r"\b(rg|ripgrep|grep|findstr|Select-String)\b",
                    line_str,
                    re.IGNORECASE,
                ):
                    search_ops += 1

    return total_tool_calls, search_ops, "\n".join(baton_text_lines)


def audit_loop(
    root: Path, target_path: str | Path | None = None
) -> LoopAuditReport:
    """Audit a phase handoff baton or transcript for execution bottlenecks."""
    root = root.resolve()
    if target_path is None:
        handoffs = [
            path
            for path in (root / "docs" / "dev" / "handoffs").glob("*.md")
            if path.name not in {"_TEMPLATE.md", "README.md"}
            and not path.name.startswith(".")
        ]
        if not handoffs:
            raise FileNotFoundError(
                "No active handoff found under docs/dev/handoffs/ to audit."
            )
        target = sorted(handoffs, key=lambda p: (p.name, p.stat().st_mtime))[-1]
    else:
        p = Path(target_path)
        if not p.is_absolute():
            cand = root / p
            if cand.exists():
                p = cand
            elif not p.exists():
                raise FileNotFoundError(f"Target path does not exist: {target_path}")
        elif not p.exists():
            raise FileNotFoundError(f"Target path does not exist: {target_path}")
        target = p

    target_display = _relative_or_str(target, root)

    target_type = "handoff"
    if target.suffix.lower() in {".jsonl", ".log"}:
        target_type = "transcript"
    else:
        try:
            with target.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    s = line.strip()
                    if s:
                        if s.startswith("{") and s.endswith("}"):
                            try:
                                json.loads(s)
                                target_type = "transcript"
                            except (json.JSONDecodeError, ValueError):
                                pass
                        break
        except OSError:
            pass

    bottlenecks: list[str] = []
    recommendations: list[str] = []
    hard_block = False
    tripwire_fired = False

    tool_calls: int | None = None
    search_ops: int | None = None
    baton_text = ""

    if target_type == "transcript":
        total_calls, searches, extracted_baton = _inspect_transcript(target)
        tool_calls = total_calls
        search_ops = searches
        baton_text = extracted_baton

        if tool_calls > 25:
            bottlenecks.append(
                f"High tool call count ({tool_calls} > threshold of 25). Possible tool spinning or unconstrained phase."
            )
            recommendations.append(
                "Narrow phase scope or break down tasks into smaller single-goal phases."
            )

        if search_ops >= 3:
            bottlenecks.append(
                f"Repeated repository searches detected ({search_ops} search/grep operations). Signal of context starvation."
            )
            recommendations.append(
                "Pre-populate `authorities:` and specific `files:` in the context pack to prevent broad repo searching."
            )
    else:
        baton_text = target.read_text(encoding="utf-8-sig")

    fields = _parse_baton_fields(baton_text)

    phase_result = fields.get("phase_result")
    tasks_raw = fields.get("tasks")
    tasks: list[int] = []
    if tasks_raw:
        try:
            tasks = _parse_task_numbers(re.sub(r"[\[\]]", "", tasks_raw))
        except ValueError:
            pass

    verify = fields.get("verify")
    msw_audit = fields.get("msw_audit")
    escalation_tripwires = fields.get("escalation_tripwires")
    telemetry = fields.get("telemetry")
    starvation = fields.get("starvation")

    if telemetry and tool_calls is None:
        tc_match = re.search(r"(?i)ToolCalls:\s*(\d+)", telemetry)
        if tc_match:
            tool_calls = int(tc_match.group(1))
            if tool_calls > 25:
                bottlenecks.append(
                    f"High tool call count ({tool_calls} > threshold of 25) reported in telemetry."
                )
                recommendations.append(
                    "Narrow phase scope or break down tasks into smaller single-goal phases."
                )

    if not phase_result:
        if target_type == "handoff":
            bottlenecks.append("Missing `PHASE RESULT:` status in handoff baton.")
            recommendations.append(
                "Ensure phase worker reports standardized `PHASE RESULT` baton block."
            )
    else:
        pr_upper = phase_result.strip().upper()
        if pr_upper in {"HARD_BLOCK", "HARD-BLOCK", "FAIL", "FAILED"}:
            hard_block = True
            bottlenecks.append(f"Phase reported {phase_result.strip()}.")
            recommendations.append(
                "Halt automated loop. Address blocking dependency or unmapped requirement."
            )
        elif pr_upper == "INCOMPLETE":
            bottlenecks.append("Phase reported INCOMPLETE.")
            recommendations.append(
                "Resume phase worker to complete pending tasks before advancing."
            )

    if verify is None:
        if phase_result:
            bottlenecks.append("Missing `Verify:` command in phase baton.")
            recommendations.append(
                "Provide a concrete verification command matching plan acceptance criteria."
            )
    else:
        v_clean = verify.strip().strip("<>\"'").lower()
        vague_tokens = {
            "none",
            "n/a",
            "na",
            "todo",
            "tbd",
            "unknown",
            "pass",
            "passed",
            "true",
            "manual",
            "no verification",
            "none provided",
            "concrete command",
            "command",
        }
        if (
            not v_clean
            or v_clean in vague_tokens
            or (verify.strip().startswith("<") and verify.strip().endswith(">"))
        ):
            bottlenecks.append(
                f"Vague or non-actionable `Verify:` command: {verify.strip()!r}."
            )
            recommendations.append(
                "Specify an exact, executable test command (e.g. pytest tests/... -q)."
            )

    if escalation_tripwires:
        t_clean = escalation_tripwires.strip().upper()
        is_clean = t_clean in {"NONE", "NONE.", "N/A", "NO", "FALSE", "CLEAN", ""}
        if not is_clean:
            tripwire_fired = True
            bottlenecks.append(
                f"Escalation tripwire fired: {escalation_tripwires.strip()}."
            )
            recommendations.append(
                "Halt automated loop. Escalate to human operator for architectural or contract decision."
            )

    if starvation:
        s_clean = starvation.strip().upper()
        if s_clean not in {"NONE", "NONE.", "N/A", "NO", "FALSE", "CLEAN", ""}:
            bottlenecks.append(f"Context starvation reported: {starvation.strip()}.")
            recommendations.append(
                "Add missing authority contracts, types, or signatures to the context pack."
            )
    elif telemetry and any(
        w in telemetry.lower()
        for w in ("starved", "missing context", "missing authority")
    ):
        bottlenecks.append(
            f"Context starvation noted in telemetry: {telemetry.strip()}."
        )
        recommendations.append(
            "Add missing authority contracts or specific file paths to context pack."
        )

    status = "BOTTLENECKS DETECTED" if bottlenecks else "HEALTHY"

    return LoopAuditReport(
        target=target_display,
        target_type=target_type,
        status=status,
        phase_result=phase_result,
        tasks=tasks,
        verify=verify,
        msw_audit=msw_audit,
        escalation_tripwires=escalation_tripwires,
        telemetry=telemetry,
        tool_calls=tool_calls,
        search_ops=search_ops,
        bottlenecks=bottlenecks,
        recommendations=recommendations,
        hard_block=hard_block,
        tripwire_fired=tripwire_fired,
    )


@dataclass
class AutoAdvanceResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    plan: str | None = None
    handoff: str | None = None
    commit: str | None = None

    def exit_code(self) -> int:
        return 0 if self.ok else 1

    def format_text(self) -> str:
        if self.ok:
            return "AUTO_ADVANCE: OK"
        if not self.reasons:
            return "HALT: Unknown reason"
        lines = [f"HALT: {self.reasons[0]}"]
        for reason in self.reasons[1:]:
            lines.append(f"  - {reason}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": "OK" if self.ok else "HALT",
            "auto_advance": self.ok,
            "reasons": self.reasons,
            "plan": self.plan,
            "handoff": self.handoff,
            "commit": self.commit,
            "exit_code": self.exit_code(),
        }


def can_auto_advance(
    root: Path,
    plan_path: str | Path | None = None,
    commit: str | None = None,
    handoff_path: str | Path | None = None,
) -> AutoAdvanceResult:
    """Evaluate whether the phase meets all criteria for automated progression."""
    root = root.resolve()
    reasons: list[str] = []

    # 1. Clean worktree check
    try:
        dirty_lines = [
            line[3:].strip()
            for line in _git(root, "status", "--porcelain").splitlines()
            if len(line) >= 3 and line[3:].strip()
        ]
        if dirty_lines:
            reasons.append(
                f"Worktree is dirty: {len(dirty_lines)} uncommitted file(s) ({', '.join(dirty_lines[:3])}{'...' if len(dirty_lines) > 3 else ''})."
            )
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        reasons.append(f"Git status check failed: {exc}")

    # 2. Plan resolution
    plan_file: Path | None = None
    if plan_path:
        cand = root / _normalize_candidate(root, plan_path)
        if cand.is_file():
            plan_file = cand
        else:
            reasons.append(f"Specified plan file not found: {plan_path}.")
    else:
        active_plans = []
        for p in _markdown_files(root, "plans"):
            if "/archive/" in _relative(p, root):
                continue
            _, p_status = _validate_status(root, p, PLAN_STATUSES)
            if p_status == "In progress":
                active_plans.append(p)
        if active_plans:
            plan_file = sorted(active_plans, key=lambda p: (p.name, p.stat().st_mtime))[-1]
        else:
            all_plans = [
                p
                for p in _markdown_files(root, "plans")
                if "/archive/" not in _relative(p, root)
                and p.name not in {"_TEMPLATE.md", "README.md"}
            ]
            if all_plans:
                plan_file = sorted(all_plans, key=lambda p: (p.name, p.stat().st_mtime))[-1]
            else:
                reasons.append("No active plan found under docs/dev/plans/.")

    # 3. Handoff resolution
    handoff_file: Path | None = None
    if handoff_path:
        cand = root / _normalize_candidate(root, handoff_path)
        if cand.is_file():
            handoff_file = cand
        else:
            reasons.append(f"Specified handoff file not found: {handoff_path}.")
    else:
        handoff_dir = root / "docs" / "dev" / "handoffs"
        if handoff_dir.is_dir():
            handoffs = [
                p
                for p in handoff_dir.glob("*.md")
                if p.name not in {"_TEMPLATE.md", "README.md"}
                and not p.name.startswith(".")
                and "/archive/" not in _relative(p, root)
            ]
            if handoffs:
                handoff_file = sorted(handoffs, key=lambda p: (p.name, p.stat().st_mtime))[-1]
            else:
                reasons.append("No active handoff found under docs/dev/handoffs/.")
        else:
            reasons.append("No active handoff found under docs/dev/handoffs/.")

    # 4. Baton validation (phase_result, verify, escalation_tripwires)
    fields: dict[str, str] = {}
    if handoff_file and handoff_file.is_file():
        handoff_text = handoff_file.read_text(encoding="utf-8-sig")
        fields = _parse_baton_fields(handoff_text)

        phase_result = fields.get("phase_result")
        if not phase_result:
            reasons.append("Missing `PHASE RESULT:` status in phase baton.")
        else:
            pr_clean = phase_result.strip().upper()
            if pr_clean not in {"PASS", "DONE", "SOFT_HOLD"}:
                reasons.append(
                    f"Phase result is {phase_result.strip()} (expected PASS, DONE, or SOFT_HOLD)."
                )

        verify = fields.get("verify")
        if not verify:
            reasons.append("Missing `Verify:` command in phase baton.")
        else:
            v_clean = verify.strip().strip("<>\"'").lower()
            vague_tokens = {
                "none",
                "n/a",
                "na",
                "todo",
                "tbd",
                "unknown",
                "pass",
                "passed",
                "true",
                "manual",
                "no verification",
                "none provided",
                "concrete command",
                "command",
            }
            if (
                not v_clean
                or v_clean in vague_tokens
                or (verify.strip().startswith("<") and verify.strip().endswith(">"))
            ):
                reasons.append(
                    f"Vague or non-actionable `Verify:` command: {verify.strip()!r}."
                )

        tripwires = fields.get("escalation_tripwires")
        if not tripwires:
            reasons.append(
                "Missing `Escalation Tripwires:` in phase baton (expected NONE)."
            )
        else:
            t_clean = tripwires.strip().upper()
            if t_clean not in {"NONE", "NONE.", "N/A", "NO", "FALSE", "CLEAN", ""}:
                reasons.append(f"Escalation tripwire fired: {tripwires.strip()}.")

    # 5. Commit resolution & contract safety
    resolved_commit = ""
    if commit:
        try:
            resolved_commit = _git(root, "rev-parse", "--verify", f"{commit}^{{commit}}").strip()
        except (OSError, RuntimeError, subprocess.SubprocessError):
            pass
    elif fields.get("commit"):
        baton_commit = fields["commit"]
        if (
            not (baton_commit.startswith("<") and baton_commit.endswith(">"))
            and baton_commit.lower() not in {"none", "n/a", ""}
        ):
            try:
                resolved_commit = _git(
                    root, "rev-parse", "--verify", f"{baton_commit}^{{commit}}"
                ).strip()
            except (OSError, RuntimeError, subprocess.SubprocessError):
                pass
    if not resolved_commit:
        try:
            resolved_commit = _git(root, "rev-parse", "--verify", "HEAD^{commit}").strip()
        except (OSError, RuntimeError, subprocess.SubprocessError):
            pass

    if not resolved_commit:
        reasons.append(f"Cannot resolve git commit ({commit or 'HEAD'}).")
    else:
        try:
            changed_paths = [
                line.strip()
                for line in _git(
                    root,
                    "diff-tree",
                    "--no-commit-id",
                    "--name-only",
                    "-r",
                    resolved_commit,
                ).splitlines()
                if line.strip()
            ]
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            changed_paths = []
            reasons.append(f"Failed to inspect commit {resolved_commit[:7]}: {exc}")

        try:
            registry, registry_violations = load_contract_registry(root)
        except (OSError, ValueError, RuntimeError) as exc:
            registry, registry_violations = None, [
                Violation(
                    "docs/dev/contracts.json",
                    1,
                    "invalid-contracts-registry",
                    str(exc),
                )
            ]

        if registry_violations:
            reasons.append(
                f"Contract registry is invalid: {'; '.join(v.format() for v in registry_violations)}."
            )
        elif registry:
            contract_authorities: dict[str, str] = {}
            for domain in registry.get("domains", []):
                for auth in domain.get("authorities", []):
                    contract_authorities[auth.get("path")] = auth.get(
                        "role", "contract"
                    )

            for changed in changed_paths:
                if changed == "docs/dev/contracts.json":
                    reasons.append(
                        f"Contract registry docs/dev/contracts.json modified in commit {resolved_commit[:7]}; requires human review."
                    )
                elif changed in contract_authorities:
                    role = contract_authorities[changed]
                    reasons.append(
                        f"Tier 3 contract authority {changed} ({role}) modified in commit {resolved_commit[:7]}; requires human review."
                    )

            try:
                domains = preflight_paths(root, changed_paths)
                outstanding = outstanding_authorities(root, domains)
                if outstanding:
                    reasons.append(
                        f"Unsurfaced contract authorities: {', '.join(outstanding)}. Run preflight before advancing."
                    )
            except ContractRegistryError as exc:
                reasons.append(f"Contract preflight error: {exc}")

    # 6. SDD documentation validation
    sdd_violations = validate_repository(root)
    if sdd_violations:
        reasons.append(
            f"SDD documentation validation failed: {len(sdd_violations)} violation(s)."
        )

    ok = len(reasons) == 0
    return AutoAdvanceResult(
        ok=ok,
        reasons=reasons,
        plan=_relative_or_str(plan_file, root) if plan_file else None,
        handoff=_relative_or_str(handoff_file, root) if handoff_file else None,
        commit=resolved_commit or commit,
    )


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        choices=[
            "validate",
            "preflight",
            "impact",
            "status",
            "progress",
            "accept-gate",
            "record-friction",
            "audit-loop",
            "can-auto-advance",
        ],
        default="validate",
    )
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--ack-file", type=Path)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="progress: fail instead of reminding when a tracker looks stale",
    )
    parser.add_argument(
        "--reset-session",
        action="store_true",
        help="status: reset local .sdd/session.json baseline after /clear or task switch",
    )
    parser.add_argument("--plan", help="accept-gate: plan path")
    parser.add_argument("--commit", help="accept-gate: claimed commit hash")
    parser.add_argument("--handoff", help="accept-gate: active handoff path")
    parser.add_argument(
        "--archived-handoff",
        help="accept-gate: prior handoff path expected under archive/",
    )
    parser.add_argument(
        "--tasks",
        default="",
        help="accept-gate: comma-separated task numbers (e.g. 1,2)",
    )
    parser.add_argument(
        "--status",
        dest="phase_status",
        default="DONE",
        choices=["DONE", "SOFT_HOLD", "HARD_BLOCK", "INCOMPLETE"],
        help="accept-gate: claimed PHASE RESULT status",
    )
    parser.add_argument(
        "--files",
        nargs="*",
        default=(),
        help="accept-gate: packed files allowlist",
    )
    parser.add_argument(
        "--trigger",
        help="record-friction: trigger condition or context where rule applies",
    )
    parser.add_argument(
        "--rule",
        help="record-friction: invariant or constraint to enforce",
    )
    parser.add_argument(
        "--rationale",
        help="record-friction: root cause, failure mode, or why this rule exists",
    )
    parser.add_argument(
        "--overlay",
        help="record-friction: target overlay path under docs/dev/project/ (default: docs/dev/project/learned-rules.md)",
    )
    parser.add_argument(
        "--compile-hook",
        help="record-friction: path or recommendation for compiled hook/assertion",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="record-friction: write or append rule to overlay file",
    )
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()

    if args.command == "record-friction":
        if not args.trigger or not args.rule:
            parser.error("record-friction requires --trigger and --rule")
        overlay_target = args.overlay or "docs/dev/project/learned-rules.md"
        try:
            return record_friction_cli(
                root,
                trigger=args.trigger,
                rule=args.rule,
                rationale=args.rationale or "",
                overlay=overlay_target,
                compile_hook=args.compile_hook,
                write=args.write,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if args.command == "audit-loop":
        target = args.paths[0] if args.paths else None
        try:
            report = audit_loop(root, target)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(report.format_text())
        return report.exit_code()

    if args.command == "can-auto-advance":
        plan_arg = args.plan or (
            args.paths[0] if args.paths and "plans" in args.paths[0] else None
        )
        handoff_arg = args.handoff or (
            args.paths[0] if args.paths and "handoffs" in args.paths[0] else None
        )
        try:
            result = can_auto_advance(
                root,
                plan_path=plan_arg,
                commit=args.commit,
                handoff_path=handoff_arg,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(result.to_dict(), indent=2))
        else:
            print(result.format_text())
        return result.exit_code()

    if args.command == "status":
        state = repository_status(
            root, reset_session=args.reset_session, record_session=True
        )
        if args.json:
            print(json.dumps(state, sort_keys=True))
        else:
            _print_status(state)
        return 0

    if args.command == "accept-gate":
        if not args.plan or not args.commit or not args.handoff:
            parser.error("accept-gate requires --plan, --commit, and --handoff")
        try:
            task_nums = _parse_task_numbers(args.tasks)
        except ValueError:
            parser.error("--tasks must be comma-separated integers or ranges (e.g. 1,2)")
        allowed_files = [*args.files, *args.paths]
        gate_violations = accept_gate(
            root,
            plan_path=args.plan,
            commit=args.commit,
            handoff_path=args.handoff,
            files=allowed_files,
            tasks=task_nums,
            phase_status=args.phase_status,
            archived_handoff=args.archived_handoff,
        )
        for violation in gate_violations:
            print(violation.format())
        if gate_violations:
            print(f"Accept-gate failed: {len(gate_violations)} violation(s).")
            return 1
        print("Accept-gate passed.")
        return 0

    if args.command == "progress":
        stale, violations = progress_gate(root, args.strict)
        for plan in stale:
            label = "STALE" if violations else "REMINDER"
            print(f"{label} {plan}: in progress, but not updated with this commit.")
        for violation in violations:
            print(violation.format())
        return 1 if violations else 0

    if args.command == "preflight":
        if not args.paths:
            parser.error("preflight requires at least one path")
        try:
            domains = preflight_paths(root, args.paths)
        except ContractRegistryError as error:
            for violation in error.violations:
                print(violation.format())
            print("Contract registry is unusable; fix it before editing mapped code.")
            return 1
        record_preflight(root, domains)
        if args.json:
            print(json.dumps({"domains": domains}, sort_keys=True))
        else:
            _print_preflight(domains)
        return 0

    if args.command == "impact":
        if not args.base:
            parser.error("impact requires --base REF")
        acknowledgement = ""
        if args.ack_file and args.ack_file.exists():
            acknowledgement = args.ack_file.read_text(encoding="utf-8-sig")
        try:
            domains, violations = impact_repository(
                root, args.base, args.head, acknowledgement
            )
        except ContractRegistryError as error:
            for violation in error.violations:
                print(violation.format())
            return 1
        _print_preflight(domains)
        for violation in violations:
            print(violation.format())
        return 1 if violations else 0

    violations = validate_repository(root)
    for violation in violations:
        print(violation.format())
    if violations:
        print(f"SDD documentation validation failed: {len(violations)} violation(s).")
        return 1
    print("SDD documentation validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
