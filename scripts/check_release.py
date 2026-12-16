#!/usr/bin/env python3
"""Validate a local six-file release bundle without fetching external data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "index.html",
    "market-analysis.html",
    "us-market.html",
    "domestic-100w.html",
    "overseas-100w.html",
    "overseas-signal.json",
)
PRIVATE_KEYS = {
    "budget_cny",
    "per_trade_cny",
    "rsi_threshold",
    "drop_threshold_pct",
    "rsi_cross",
    "drop_trigger",
    "signal",
    "triggers",
    "suggested_next_open_cny",
}
PRIVATE_TEXT = re.compile(r"(?:DIVO|SPMO|¥|￥|100\s*万|budget_cny|per_trade_cny)", re.IGNORECASE)


def _private_keys(value: Any, path: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            key_text = str(key).casefold()
            if key_text in PRIVATE_KEYS:
                found.append(f"{path}.{key}")
            found.extend(_private_keys(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_private_keys(child, f"{path}[{index}]"))
    return found


def validate_release(root: Path = ROOT, strict: bool = False) -> list[str]:
    root = Path(root).expanduser().resolve()
    errors: list[str] = []
    if not root.is_dir():
        return [f"release directory does not exist: {root}"]

    for name in REQUIRED:
        path = root / name
        if not path.is_file() or path.is_symlink():
            errors.append(f"missing or unsafe release file: {name}")
    if errors:
        return errors

    if strict:
        actual = {item.name for item in root.iterdir()}
        expected = set(REQUIRED)
        extras = sorted(actual - expected)
        missing = sorted(expected - actual)
        if extras:
            errors.append("unexpected file(s) in strict bundle: " + ", ".join(extras))
        if missing:
            errors.append("missing file(s) in strict bundle: " + ", ".join(missing))
        if any(not (root / name).is_file() for name in actual):
            errors.append("strict bundle may contain only the six required regular files")

    analysis = (root / "market-analysis.html").read_bytes()
    mirror = (root / "us-market.html").read_bytes()
    if analysis != mirror:
        errors.append("market-analysis.html and us-market.html differ")

    try:
        index = (root / "index.html").read_text(encoding="utf-8")
        signal = json.loads((root / "overseas-signal.json").read_text(encoding="utf-8"))
        if not isinstance(signal, dict):
            errors.append("overseas-signal.json must contain a JSON object")
        else:
            if signal.get("snapshot_type") != "privacy_safe_template":
                errors.append("overseas-signal.json must be the privacy-safe template")
            if signal.get("signals") != []:
                errors.append("overseas-signal.json must not contain personalized signal entries")
            forbidden = _private_keys(signal)
            if forbidden:
                errors.append("personalized strategy field(s) present in overseas-signal.json: " + ", ".join(forbidden))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"invalid index.html or overseas-signal.json: {exc}")
        index = ""

    if PRIVATE_TEXT.search(index):
        errors.append("index.html contains a personalized account/budget marker")

    for name in ("domestic-100w.html", "overseas-100w.html"):
        try:
            content = (root / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"cannot read placeholder {name}: {exc}")
            continue
        if 'name="panel-account-placeholder" content="safe-template"' not in content:
            errors.append(f"safe placeholder marker missing: {name}")
        if PRIVATE_TEXT.search(content):
            errors.append(f"personalized symbol/budget marker present in {name}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="directory containing the release files")
    parser.add_argument("--strict", action="store_true", help="require exactly the six release files and no extras")
    args = parser.parse_args(argv)

    errors = validate_release(args.root, strict=args.strict)
    if errors:
        print("FAIL: " + "; ".join(errors))
        return 1
    print(f"PASS: {len(REQUIRED)} release files present; mirror matches; signal JSON is safe; placeholders are generic.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
