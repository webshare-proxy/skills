#!/usr/bin/env python3
"""Fail when the plugin manifests disagree on the version.

The same catalog ships as a Claude Code plugin, a GitHub Copilot plugin and
a Gemini CLI extension, each with its own manifest. A release bumps all
three together; this catches the one that was missed.

Usage:
    python3 scripts/check_manifests.py
"""

import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFESTS = [
    ".claude-plugin/plugin.json",
    ".github/plugin/plugin.json",
    "gemini-extension.json",
]


def main():
    versions = {}
    for rel in MANIFESTS:
        data = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
        versions[rel] = data.get("version")

    if len(set(versions.values())) != 1 or None in versions.values():
        for rel, version in versions.items():
            print(f"error: {rel}: version {version!r}", file=sys.stderr)
        print("bump all three manifests to the same version", file=sys.stderr)
        sys.exit(1)
    print(f"manifests agree on version {next(iter(versions.values()))}")


if __name__ == "__main__":
    main()
