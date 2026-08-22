"""Validate the repository's canonical SDD documentation contracts."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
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
CONTRACT_REGISTRY = "docs/dev/contracts.json"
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


def _tracked_files(root: Path) -> set[str]:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def _repository_files(root: Path) -> set[str]:
    try:
        tracked = _tracked_files(root)
        return tracked | {
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file()
            and path.relative_to(root)
            .as_posix()
            .startswith(("docs/dev/specs/", "docs/dev/plans/"))
        }
    except (FileNotFoundError, subprocess.CalledProcessError):
        return {
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file()
        }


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
) -> tuple[list[Violation], str | None]:
    relative = _relative(path, root)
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
) -> tuple[list[Violation], str | None]:
    relative = _relative(path, root)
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


def _validate_archive_required(
    root: Path,
    path: Path,
    status: str,
    completed_statuses: set[str],
) -> list[Violation]:
    if status not in completed_statuses:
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


def _validate_harnesses(root: Path, repository_files: set[str]) -> list[Violation]:
    violations: list[Violation] = []
    forbidden_parts = {
        ".kilo/agents",
    }
    for relative in sorted(repository_files):
        if not (root / relative).is_file():
            continue
        if not relative.endswith(".md"):
            continue
        if any(
            relative == part or relative.startswith(f"{part}/")
            for part in forbidden_parts
        ):
            violations.append(
                Violation(
                    relative,
                    1,
                    "copied-harness-doc",
                    "harness must point to docs/dev instead of copying canonical content",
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


def _pattern_samples(pattern: str) -> set[str]:
    samples = {pattern.replace("**", "sample/item").replace("*", "sample")}
    if "*" in pattern:
        samples.add(pattern.replace("**", "sample").replace("*", "connected_sample"))
    return samples


def _patterns_overlap(left: str, right: str) -> bool:
    candidates = _pattern_samples(left) | _pattern_samples(right)
    return any(
        PurePosixPath(candidate).match(left) and PurePosixPath(candidate).match(right)
        for candidate in candidates
    )


def validate_contract_registry(
    root: Path, registry: dict[str, Any], repository_files: set[str] | None = None
) -> list[Violation]:
    violations: list[Violation] = []
    repository_files = repository_files or _repository_files(root)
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


def preflight_paths(root: Path, paths: list[str | Path]) -> list[dict[str, Any]]:
    registry, violations = load_contract_registry(root)
    if violations or registry is None:
        return []
    normalized = list(dict.fromkeys(_normalize_candidate(root, path) for path in paths))
    matches: list[dict[str, Any]] = []
    for domain in registry["domains"]:
        matched = [
            candidate
            for candidate in normalized
            if any(
                PurePosixPath(candidate).match(pattern) for pattern in domain["paths"]
            )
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


def validate_repository(root: Path) -> list[Violation]:
    root = root.resolve()
    repository_files = _repository_files(root)
    violations: list[Violation] = []
    for path in _markdown_files(root, "specs"):
        status_violations, status = _validate_status(root, path, SPEC_STATUSES)
        violations.extend(status_violations)
        violations.extend(
            _validate_archive_required(root, path, status, COMPLETED_SPEC_STATUSES)
        )
        link_violations, target = _validate_link(root, path, "Plan", repository_files)
        violations.extend(link_violations)
        violations.extend(_validate_archive_pair(root, path, target))
    for path in _markdown_files(root, "plans"):
        status_violations, status = _validate_status(root, path, PLAN_STATUSES)
        violations.extend(status_violations)
        violations.extend(
            _validate_archive_required(root, path, status, COMPLETED_PLAN_STATUSES)
        )
        link_violations, target = _validate_link(root, path, "Spec", repository_files)
        violations.extend(link_violations)
        violations.extend(_validate_archive_pair(root, path, target))
    violations.extend(_validate_harnesses(root, repository_files))
    registry, registry_violations = load_contract_registry(root)
    violations.extend(registry_violations)
    if registry is not None:
        violations.extend(validate_contract_registry(root, registry, repository_files))
    return sorted(set(violations))


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        choices=["validate", "preflight", "impact"],
        default="validate",
    )
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--ack-file", type=Path)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args(argv)
    if args.command == "preflight":
        if not args.paths:
            parser.error("preflight requires at least one path")
        registry, registry_violations = load_contract_registry(args.root.resolve())
        if registry is None or registry_violations:
            for violation in registry_violations:
                print(violation.format())
            return 1
        violations = validate_contract_registry(args.root.resolve(), registry)
        if violations:
            for violation in sorted(set(violations)):
                print(violation.format())
            return 1
        domains = preflight_paths(args.root.resolve(), args.paths)
        if args.json:
            print(json.dumps({"domains": domains}, sort_keys=True))
        else:
            _print_preflight(domains)
        return 0
    if args.command == "impact":
        if not args.base:
            parser.error("impact requires --base REF")
        acknowledgement = ""
        if args.ack_file:
            acknowledgement = args.ack_file.read_text(encoding="utf-8-sig")
        domains, violations = impact_repository(
            args.root.resolve(), args.base, args.head, acknowledgement
        )
        _print_preflight(domains)
        for violation in violations:
            print(violation.format())
        return 1 if violations else 0
    violations = validate_repository(args.root)
    for violation in violations:
        print(violation.format())
    if violations:
        print(f"SDD documentation validation failed: {len(violations)} violation(s).")
        return 1
    print("SDD documentation validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
