#!/usr/bin/env python3
"""Build a privacy-clean six-file bundle from reviewed local snapshot inputs.

This packages checked-in snapshot artifacts; it does not regenerate market data,
fetch external services, touch the repository root, or deploy anything.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

from check_release import REQUIRED, validate_release

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "release" / "snapshot"
TEMPLATES = ROOT / "release" / "templates"
INPUTS = {
    "index.html": SNAPSHOT / "index.html",
    "market-analysis.html": SNAPSHOT / "market-analysis.html",
    "us-market.html": SNAPSHOT / "us-market.html",
    "domestic-100w.html": TEMPLATES / "domestic-placeholder.html",
    "overseas-100w.html": TEMPLATES / "overseas-placeholder.html",
    "overseas-signal.json": SNAPSHOT / "overseas-signal.json",
}


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _check_destination(out_dir: Path, overwrite: bool) -> None:
    if out_dir == ROOT:
        raise ValueError("output may not be the repository root")
    if _is_relative_to(ROOT, out_dir):
        raise ValueError("output may not be the repository root or one of its parent directories")
    if _is_relative_to(out_dir, ROOT) and out_dir != ROOT / "dist":
        raise ValueError("inside the repository, output is restricted to the ignored dist/ directory")
    if out_dir.is_symlink():
        raise ValueError("output directory may not be a symbolic link")
    if out_dir.exists() and not out_dir.is_dir():
        raise ValueError("output path exists and is not a directory")
    if not out_dir.exists():
        return

    children = list(out_dir.iterdir())
    if not children:
        return
    unexpected = [
        item.name for item in children
        if item.name not in REQUIRED or item.is_symlink() or not item.is_file()
    ]
    if unexpected:
        raise ValueError("output contains unrelated files/directories: " + ", ".join(sorted(unexpected)))
    if not overwrite:
        raise FileExistsError("output already contains release files; choose a new path or pass --overwrite")


def build_release(out_dir: Path, overwrite: bool = False) -> Path:
    out_dir = out_dir.expanduser().absolute()
    _check_destination(out_dir, overwrite)
    missing = [str(path.relative_to(ROOT)) for path in INPUTS.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing reviewed release input(s): " + ", ".join(missing))

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.stage-", dir=out_dir.parent))
    backup: Path | None = None
    try:
        for name, source in INPUTS.items():
            shutil.copyfile(source, stage / name)
        errors = validate_release(stage, strict=True)
        if errors:
            raise ValueError("staged bundle failed validation: " + "; ".join(errors))

        if out_dir.exists():
            backup = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.previous-", dir=out_dir.parent))
            backup.rmdir()
            os.replace(out_dir, backup)
        try:
            os.replace(stage, out_dir)
        except Exception:
            if backup is not None and backup.exists():
                os.replace(backup, out_dir)
                backup = None
            raise
        if backup is not None and backup.exists():
            shutil.rmtree(backup)
            backup = None
        return out_dir
    finally:
        if stage.exists():
            shutil.rmtree(stage)
        if backup is not None and backup.exists():
            # Keep a recoverable backup if an unexpected cleanup/rename error occurs.
            print(f"Previous output retained at: {backup}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist", help="new output directory (default: ignored dist/)")
    parser.add_argument("--overwrite", action="store_true", help="replace only an existing six-file package in --out")
    args = parser.parse_args(argv)
    try:
        result = build_release(args.out, overwrite=args.overwrite)
    except (FileNotFoundError, FileExistsError, OSError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: built privacy-clean six-file bundle at {result}")
    print("No network fetch, personal-page read, repository-root write, or deployment was performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
