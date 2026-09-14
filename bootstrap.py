#!/usr/bin/env python3
"""Install the dev-process-kit into a repository.

Portable on purpose: the kit is harness-agnostic, so its installer must not
assume PowerShell, a shell, or an OS. If bootstrap only runs on one platform,
"works with any tool" is not true.

    python bootstrap.py [DESTINATION] [--force] [--dry-run]

Existing files are skipped unless --force. `.claude/settings.json` is always
merged rather than overwritten, because it also holds the user's permissions
and environment.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
VERSION_STAMP = ".dev-process-kit.json"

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
    ("template/AGENTS.md", "AGENTS.md"),
    ("template/CLAUDE.md", "CLAUDE.md"),
    ("template/.pre-commit-config.yaml", ".pre-commit-config.yaml"),
    ("template/.github/workflows/sdd.yml", ".github/workflows/sdd.yml"),
    ("template/.kilocode/rules/sdd.md", ".kilocode/rules/sdd.md"),
    ("template/.roo/rules/sdd.md", ".roo/rules/sdd.md"),
    ("template/.cursor/rules/sdd.mdc", ".cursor/rules/sdd.mdc"),
)

# Whole directories copied file-by-file.
COPY_TREES: tuple[str, ...] = (
    "docs/dev/workflows",
    "docs/dev/reviewers",
    "docs/dev/harnesses",
    "docs/dev/design-system/fundamentals",
    "docs/dev/design-system/motion",
    "tests",
)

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

# Tests of the installer itself. They import bootstrap.py, which is not copied
# into the destination, so shipping them would break the target repo's CI.
KIT_ONLY: frozenset[str] = frozenset({"tests/test_bootstrap.py"})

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
