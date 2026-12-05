#!/usr/bin/env python
"""Preserve and restore user data around a Windows desktop build.

The root build folder is the working copy. Build tools may replace or delete
the program payload (`_internal`, the main `.exe`). This helper snapshots all
other files before the build and restores missing files afterwards without
overwriting files produced by the build.

Usage:
    python preserve_runtime.py snapshot --source "C:\\work\\App\\App" \
        --backup "C:\\Temp\\App\\pre-build-runtime"
    python preserve_runtime.py restore --backup "C:\\Temp\\App\\pre-build-runtime" \
        --target "C:\\work\\App\\App"

Exit codes: 0 success, 2 invalid arguments, 3 snapshot/restore failure.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

EXCLUDED_DIRS = {"_internal", "__pycache__", ".pytest_cache", ".ruff_cache"}
EXCLUDED_ROOT_SUFFIXES = {".exe", ".dll", ".pyd"}
USER_SETTING_NAMES = {"settings.json", "expander_settings.json", "config.yaml"}


def is_user_setting(relative: Path) -> bool:
    name = relative.name.lower()
    return name in USER_SETTING_NAMES or ("settings" in name and relative.suffix.lower() == ".json")


def iter_user_files(root: Path):
    root = root.resolve()
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if len(relative.parts) == 1 and path.suffix.lower() in EXCLUDED_ROOT_SUFFIXES:
            continue
        yield path, relative


def snapshot(source: Path, backup: Path) -> dict[str, object]:
    if not source.is_dir():
        raise FileNotFoundError(f"Source folder not found: {source}")
    if backup.exists() and any(backup.iterdir()):
        raise FileExistsError(f"Backup folder is not empty: {backup}")
    backup.mkdir(parents=True, exist_ok=True)
    copied = 0
    total_bytes = 0
    for path, relative in iter_user_files(source):
        destination = backup / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied += 1
        total_bytes += path.stat().st_size
    return {
        "action": "snapshot",
        "source": str(source),
        "backup": str(backup),
        "files": copied,
        "bytes": total_bytes,
    }


def restore(backup: Path, target: Path) -> dict[str, object]:
    if not backup.is_dir():
        raise FileNotFoundError(f"Backup folder not found: {backup}")
    target.mkdir(parents=True, exist_ok=True)
    copied = 0
    skipped = 0
    total_bytes = 0
    for path, relative in iter_user_files(backup):
        destination = target / relative
        if destination.exists() and not is_user_setting(relative):
            skipped += 1
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied += 1
        total_bytes += path.stat().st_size
    return {
        "action": "restore",
        "backup": str(backup),
        "target": str(target),
        "restored": copied,
        "skippedExisting": skipped,
        "bytes": total_bytes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Preserve user data around a build.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    snap = subparsers.add_parser("snapshot")
    snap.add_argument("--source", required=True, type=Path)
    snap.add_argument("--backup", required=True, type=Path)
    rest = subparsers.add_parser("restore")
    rest.add_argument("--backup", required=True, type=Path)
    rest.add_argument("--target", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "snapshot":
            result = snapshot(args.source, args.backup)
        else:
            result = restore(args.backup, args.target)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
