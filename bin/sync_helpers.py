#!/usr/bin/env python3
"""Copy each shared helper into every module bundle that carries it, or check the copies.

A script that several modules run lives once in shared/helpers/. A bundle carries
it as modules/local/**/resources/usr/bin/<name>, a copy of the same bytes, since a
bundle holds no symlink. A bundle takes a helper by holding a file of that name;
this tool then keeps the copy equal to shared/helpers/<name>.

Usage:
    bin/sync_helpers.py            overwrite every copy with its canonical file
    bin/sync_helpers.py --check    exit 1 when a copy differs from its canonical file
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPERS = ROOT / "shared" / "helpers"


def copies(root: Path = ROOT) -> list[tuple[Path, Path]]:
    """(canonical file, bundle copy) for every helper some bundle carries."""
    helpers_dir = root / "shared" / "helpers"
    if not helpers_dir.is_dir():
        return []
    canonical = {path.name: path for path in sorted(helpers_dir.iterdir()) if path.is_file()}
    pairs = []
    for bundle in sorted((root / "modules").rglob("resources/usr/bin")):
        for path in sorted(bundle.iterdir()):
            if path.name in canonical:
                pairs.append((canonical[path.name], path))
    return pairs


def differing(root: Path = ROOT) -> list[Path]:
    return [copy for source, copy in copies(root) if copy.is_symlink() or copy.read_bytes() != source.read_bytes()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report copies that differ, without writing")
    args = parser.parse_args()

    stale = differing()
    if args.check:
        for path in stale:
            print(f"{path.relative_to(ROOT)} differs from shared/helpers/{path.name}", file=sys.stderr)
        return 1 if stale else 0
    for source, copy in copies():
        if copy in stale:
            copy.unlink()
            shutil.copy2(source, copy)
            print(f"updated {copy.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
