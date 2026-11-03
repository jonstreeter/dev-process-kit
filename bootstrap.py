#!/usr/bin/env python3
"""Install the dev-process-kit into a repository.

Portable on purpose: the kit is harness-agnostic, so its installer must not
assume PowerShell, a shell, or an OS. If bootstrap only runs on one platform,
"works with any tool" is not true.

    python3 bootstrap.py [DESTINATION] [--force] [--dry-run] [--with-ui | --without-ui]
                         [--python NAME]

Existing files are skipped unless --force. `.claude/settings.json` is always
merged rather than overwritten, because it also holds the user's permissions
and environment.

UI/UX material (design-system docs, the GUI and accessibility lenses, the
"Interface Work" section of AGENTS.md) is installed only with --with-ui. The
choice is remembered in the version stamp, so updates keep it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
VERSION_STAMP = ".dev-process-kit.json"
VERSION = (KIT / "VERSION").read_text(encoding="utf-8").strip() if (KIT / "VERSION").is_file() else "unknown"

# Files copied verbatim: (source relative to kit, destination relative to repo)
COPY: tuple[tuple[str, str], ...] = (
    ("docs/dev/README.md", "docs/dev/README.md"),
    ("docs/dev/principles.md", "docs/dev/principles.md"),
    ("docs/dev/contracts.example.json", "docs/dev/contracts.example.json"),
    ("docs/dev/specs/_TEMPLATE.md", "docs/dev/specs/_TEMPLATE.md"),
    ("docs/dev/plans/_TEMPLATE.md", "docs/dev/plans/_TEMPLATE.md"),
    ("docs/dev/adr/_TEMPLATE.md", "docs/dev/adr/_TEMPLATE.md"),
    ("docs/dev/handoffs/README.md", "docs/dev/handoffs/README.md"),
    ("docs/dev/handoffs/_TEMPLATE.md", "docs/dev/handoffs/_TEMPLATE.md"),
    ("scripts/check_sdd_docs.py", "scripts/check_sdd_docs.py"),
    ("scripts/sdd_contract_hook.py", "scripts/sdd_contract_hook.py"),
    ("scripts/sdd_tripwire.py", "scripts/sdd_tripwire.py"),
    ("scripts/sdd_bypass_guard.py", "scripts/sdd_bypass_guard.py"),
    ("scripts/sdd_subagent_guard.py", "scripts/sdd_subagent_guard.py"),
    ("template/AGENTS.md", "AGENTS.md"),
    ("template/CLAUDE.md", "CLAUDE.md"),
    ("template/.pre-commit-config.yaml", ".pre-commit-config.yaml"),
    ("template/.github/workflows/sdd.yml", ".github/workflows/sdd.yml"),
    ("template/.kilocode/rules/sdd.md", ".kilocode/rules/sdd.md"),
    ("template/.roo/rules/sdd.md", ".roo/rules/sdd.md"),
    ("template/.cursor/rules/sdd.mdc", ".cursor/rules/sdd.mdc"),
    ("template/.claude/commands/are-we-done.md", ".claude/commands/are-we-done.md"),
    ("template/.kilocode/command/are-we-done.md", ".kilocode/command/are-we-done.md"),
    ("template/.kilo/command/are-we-done.md", ".kilo/command/are-we-done.md"),
)

# Whole directories copied file-by-file.
COPY_TREES: tuple[str, ...] = (
    "docs/dev/workflows",
    "docs/dev/reviewers",
    "docs/dev/harnesses",
)

# Installed only with --with-ui: a project with no interface should not carry,
# or load every turn, guidance about one.
UI_TREES: tuple[str, ...] = (
    "docs/dev/design-system/fundamentals",
    "docs/dev/design-system/motion",
)
UI_FILES: frozenset[str] = frozenset(
    {
        "docs/dev/reviewers/gui-ux-expert.md",
        "docs/dev/reviewers/accessibility-cognition-auditor.md",
    }
)
UI_BLOCK = re.compile(r"[ \t]*<!-- ui:start -->.*?<!-- ui:end -->[ \t]*\n?", re.DOTALL)

# The kit's own tests stay in the kit. They test the scripts at the pinned
# version upstream; copying them into a project mixes them into its suite.

# Files the setup instructions tell you to customize. --force must not eat
# them: the documented update path would otherwise destroy the repo map, the
# guarded-surface list, the project's CI job, and its lint hooks. When one of
# these changes upstream, the new version is written alongside as
# "<path>.kit-new" and the merge is left to a human.
CUSTOMIZED: frozenset[str] = frozenset(
    {
        "AGENTS.md",
        "scripts/sdd_tripwire.py",
        ".pre-commit-config.yaml",
        ".github/workflows/sdd.yml",
        "docs/dev/workflows/verify.md",
    }
)


def default_python() -> str:
    """Interpreter name for hook commands. macOS and most Linux ship only
    `python3`; Windows installs `python` (its `python3` is often a Store stub).
    A hook that names a missing interpreter fails silently in some harnesses,
    which turns the gate off without anyone noticing."""
    return "python" if os.name == "nt" else "python3"


def _lf(data: bytes) -> bytes:
    """CRLF to LF, so core.autocrlf cannot fake drift or a rewrite."""
    return data.replace(b"\r\n", b"\n")


def _sha(data: bytes) -> str:
    return hashlib.sha256(_lf(data)).hexdigest()

# Directories that must exist in a fresh clone, so they carry a .gitkeep.
KEEP_DIRS: tuple[str, ...] = (
    "docs/dev/specs/archive",
    "docs/dev/plans/archive",
    "docs/dev/adr",
    "docs/dev/handoffs",
)

GITIGNORE_LINES = (
    ".sdd/",  # local preflight receipts; never a source of truth
    "__pycache__/",  # the kit installs Python scripts and tests
    "*.pyc",
    ".pytest_cache/",
)


class Installer:
    def __init__(
        self,
        dest: Path,
        force: bool,
        dry_run: bool,
        ui: bool = False,
        python: str | None = None,
        max_agents_tokens: int | None = None,
    ) -> None:
        self.dest = dest
        self.force = force
        self.dry_run = dry_run
        self.ui = ui
        self.python = python or default_python()
        self.max_agents_tokens = max_agents_tokens
        self.actions: list[str] = []
        self.pending_merges: list[str] = []
        # Pure kit files as installed, by hash: `check_sdd_docs.py validate`
        # flags local edits that the next update would overwrite.
        self.installed: dict[str, str] = {}

    def render(self, source: Path) -> bytes:
        data = source.read_bytes()
        if self.ui or source.suffix not in {".md", ".mdc"}:
            return data
        return UI_BLOCK.sub("", data.decode("utf-8")).encode("utf-8")

    def log(self, verb: str, target: str) -> None:
        self.actions.append(verb)
        print(f"{verb:<6}{target}")

    def copy(self, source_rel: str, target_rel: str) -> None:
        source = KIT / source_rel
        target = self.dest / target_rel
        if not source.is_file():
            return
        data = self.render(source)
        pure = target_rel not in CUSTOMIZED
        if target.exists() and _lf(data) == _lf(target.read_bytes()):
            if pure:
                self.installed[target_rel] = _sha(data)
            self.log("SAME", target_rel)
            return
        if target.exists() and not self.force:
            self.log("SKIP", f"{target_rel} (exists; use --force)")
            return
        if target.exists() and not pure:
            sidecar = target.with_name(target.name + ".kit-new")
            if not self.dry_run:
                sidecar.write_bytes(data)
            self.pending_merges.append(target_rel)
            self.log("NEW", f"{target_rel}.kit-new (yours kept; merge by hand)")
            return
        if not self.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        if pure:
            self.installed[target_rel] = _sha(data)
        self.log("COPY", target_rel)

    def copy_tree(self, rel: str) -> None:
        base = KIT / rel
        if not base.is_dir():
            return
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in {
                ".md",
                ".py",
                ".json",
                ".mdc",
            }:
                continue
            source_rel = path.relative_to(KIT).as_posix()
            if source_rel in UI_FILES and not self.ui:
                continue
            self.copy(source_rel, (Path(rel) / path.relative_to(base)).as_posix())

    def keep_dirs(self) -> None:
        for rel in KEEP_DIRS:
            marker = self.dest / rel / ".gitkeep"
            if marker.exists():
                continue
            if not self.dry_run:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("", encoding="utf-8")
            # Empty directories do not survive a git clone; without this the
            # bootstrapped layout arrives broken for the next person.
            self.log("KEEP", f"{rel}/.gitkeep")

    def merge_claude_settings(self) -> None:
        """Merge hooks into .claude/settings.json without losing local config."""
        source = KIT / "template/.claude/settings.json"
        target = self.dest / ".claude/settings.json"
        if not source.is_file():
            return
        incoming = json.loads(
            source.read_text(encoding="utf-8").replace("{{PYTHON}}", self.python)
        )
        if not target.exists():
            if not self.dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    json.dumps(incoming, indent=2) + "\n", encoding="utf-8"
                )
            self.log("COPY", ".claude/settings.json")
            return
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            self.log("SKIP", ".claude/settings.json (unparseable; merge by hand)")
            return
        # Additive: every project hook survives. A kit entry is added only when
        # its exact command string is absent from that event (spec R1, R8).
        changed = "$comment" not in existing
        existing.setdefault("$comment", incoming["$comment"])
        hooks = existing.setdefault("hooks", {})
        for event, kit_groups in incoming["hooks"].items():
            groups = hooks.setdefault(event, [])
            present = {
                hook.get("command")
                for group in groups
                for hook in group.get("hooks", [])
            }
            for kit_group in kit_groups:
                matcher = kit_group.get("matcher")
                for entry in kit_group["hooks"]:
                    if entry["command"] in present:
                        continue
                    home = next(
                        (g for g in groups if g.get("matcher") == matcher), None
                    )
                    if home is None:
                        home = {"hooks": []}
                        if matcher is not None:
                            home = {"matcher": matcher, **home}
                        groups.append(home)
                    home.setdefault("hooks", []).append(entry)
                    present.add(entry["command"])
                    changed = True
        if not changed:
            self.log("SAME", ".claude/settings.json")
            return
        if not self.dry_run:
            target.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        self.log("MERGE", ".claude/settings.json (kit hooks added, project hooks kept)")

    def update_gitignore(self) -> None:
        target = self.dest / ".gitignore"
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        missing = [line for line in GITIGNORE_LINES if line not in current.split()]
        if not missing:
            return
        addition = "\n# dev-process-kit local state\n" + "\n".join(missing) + "\n"
        if not self.dry_run:
            with target.open("a", encoding="utf-8") as handle:
                handle.write(
                    addition
                    if current.endswith("\n") or not current
                    else "\n" + addition
                )
        self.log("EDIT", ".gitignore")

    def stamp_version(self) -> None:
        """Record which kit revision this repo was installed from.

        Without it, 'pull improvements by re-running bootstrap' is a blind
        operation -- there is no way to tell what changed or whether it matters.
        """
        try:
            revision = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=KIT,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
        except (FileNotFoundError, subprocess.CalledProcessError):
            revision = "unknown"
        stamp_path = self.dest / VERSION_STAMP
        previous = ""
        if stamp_path.exists():
            try:
                previous = json.loads(stamp_path.read_text(encoding="utf-8")).get(
                    "revision", ""
                )
            except (OSError, json.JSONDecodeError):
                previous = ""
        payload: dict[str, object] = {
            "source": "dev-process-kit",
            "version": VERSION,
            "revision": revision,
            "ui": self.ui,
            "python": self.python,
            "files": dict(sorted(self.installed.items())),
        }
        if self.max_agents_tokens is not None and self.max_agents_tokens > 0:
            payload["max_agents_md_tokens"] = self.max_agents_tokens
        if not self.dry_run:
            stamp_path.write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8"
            )
        if previous and previous != revision:
            self.log("STAMP", f"{previous[:12]} -> {revision[:12]}")
        else:
            self.log("STAMP", f"{VERSION_STAMP} ({revision[:12]})")


def read_stamp(dest: Path) -> dict | None:
    try:
        value = json.loads((dest / VERSION_STAMP).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", default=".")
    parser.add_argument(
        "--force", action="store_true", help="overwrite existing kit files"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="report what would change, write nothing"
    )
    ui = parser.add_mutually_exclusive_group()
    ui.add_argument(
        "--with-ui", dest="ui", action="store_true", default=None,
        help="also install UI/UX docs and lenses (remembered for updates)",
    )
    ui.add_argument("--without-ui", dest="ui", action="store_false")
    parser.add_argument(
        "--python",
        help="interpreter name hooks should call (default: remembered, else "
        f"{default_python()!r} on this OS)",
    )
    parser.add_argument(
        "--max-agents-tokens",
        type=int,
        default=None,
        help="optional owner-authorized token ceiling for AGENTS.md (0 to clear; remembered)",
    )
    args = parser.parse_args(argv)

    dest = Path(args.destination).resolve()
    if not dest.is_dir():
        print(f"Destination {dest} is not a directory.", file=sys.stderr)
        return 1
    if dest == KIT:
        print("Refusing to bootstrap the kit into itself.", file=sys.stderr)
        return 1

    previous = read_stamp(dest)
    if args.ui is not None:
        ui_choice = args.ui
    elif previous is not None:
        # Installs from before UI became optional always had it: keep it.
        ui_choice = bool(previous.get("ui", True))
    else:
        ui_choice = False
    python = args.python or (previous or {}).get("python") or default_python()
    prev_limit = (previous or {}).get("max_agents_md_tokens")
    max_agents_tokens = (
        args.max_agents_tokens
        if args.max_agents_tokens is not None
        else (prev_limit if isinstance(prev_limit, int) else None)
    )

    installer = Installer(
        dest,
        args.force,
        args.dry_run,
        ui=ui_choice,
        python=python,
        max_agents_tokens=max_agents_tokens,
    )
    for source_rel, target_rel in COPY:
        installer.copy(source_rel, target_rel)
    for tree in COPY_TREES + (UI_TREES if ui_choice else ()):
        installer.copy_tree(tree)
    installer.keep_dirs()
    installer.merge_claude_settings()
    installer.update_gitignore()
    installer.stamp_version()

    if installer.pending_merges:
        print(
            "\nFiles you customized have a newer kit version alongside them.\n"
            "Yours were left untouched. Merge what you want, then delete the"
            " .kit-new file:"
        )
        for target in installer.pending_merges:
            print(f"  {target}.kit-new")

    if args.dry_run:
        print("\nDry run: nothing was written.")
        return 0

    print(
        "\nBootstrap complete. Finish setup:\n"
        "  1. Fill the {{PLACEHOLDER}} sections in AGENTS.md (repo map, commands,\n"
        "     boundaries), and the commands in docs/dev/workflows/verify.md.\n"
        "  2. Fill the `project` job in .github/workflows/sdd.yml with this\n"
        "     project's real lint/typecheck/tests.\n"
        "  3. Add expensive-to-reverse surfaces to GUARDED in\n"
        "     scripts/sdd_tripwire.py.\n"
        "  4. First contract? Copy docs/dev/contracts.example.json ->\n"
        "     docs/dev/contracts.json and edit it.\n"
        "  5. pre-commit install\n"
        f"  6. Verify: {python} scripts/check_sdd_docs.py validate\n"
        f"             {python} scripts/check_sdd_docs.py status\n"
        "  7. Protect the default branch so the `sdd` CI job must pass before\n"
        "     merge. That, not any local hook, is the gate that holds."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
