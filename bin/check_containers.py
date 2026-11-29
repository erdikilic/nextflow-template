#!/usr/bin/env python3
"""List the container images a run would pull, or check that each exists in its registry.

Reads every `container` directive in modules/**/main.nf and in conf/**/*.config,
and every `FROM` line of containers/*/Dockerfile. A bare image name resolves
against quay.io in a module or config and against docker.io in a Dockerfile.

Usage:
    bin/check_containers.py --list    print the images, without a registry call
    bin/check_containers.py           check each image with `docker buildx imagetools inspect`
"""

from __future__ import annotations

import argparse
import concurrent.futures
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTAINER = re.compile(r"(?m)^\s*container\s*=?\s*(['\"])([^'\"]+)\1")
FROM = re.compile(r"(?im)^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)")


def qualify(image: str, *, dockerfile: bool = False) -> str | None:
    """The registry-qualified image; None for a computed name or `scratch`."""
    if "$" in image or "{" in image or image.lower() == "scratch":
        return None
    first = image.split("/", 1)[0]
    if "." in first or ":" in first or first == "localhost":
        return image
    return f"{'docker.io' if dockerfile else 'quay.io'}/{image}"


def referenced_images(root: Path = ROOT) -> set[str]:
    images: set[str] = set()
    sources = sorted((root / "modules").rglob("main.nf")) + sorted((root / "conf").rglob("*.config"))
    for path in sources:
        for match in CONTAINER.finditer(path.read_text()):
            image = qualify(match.group(2))
            if image:
                images.add(image)
    for path in sorted((root / "containers").glob("*/Dockerfile")):
        for match in FROM.finditer(path.read_text()):
            image = qualify(match.group(1), dockerfile=True)
            if image:
                images.add(image)
    return images


def load_allowlist(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    lines = (line.split("#", 1)[0].strip() for line in path.read_text().splitlines())
    return {line for line in lines if line}


def inspect(image: str) -> tuple[str, bool, str]:
    result = subprocess.run(
        ["docker", "buildx", "imagetools", "inspect", image], capture_output=True, text=True, check=False
    )
    detail = (result.stderr or result.stdout).strip().splitlines()
    return image, result.returncode == 0, detail[-1] if detail else "manifest inspection failed"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list the images without a registry call")
    parser.add_argument("--jobs", type=int, default=2, help="registry checks run at once")
    parser.add_argument(
        "--allowlist",
        type=Path,
        default=ROOT / "containers" / "audit-allowlist.txt",
        help="images known to be missing, reported without failing",
    )
    args = parser.parse_args()

    images = sorted(referenced_images())
    if args.list:
        print("\n".join(images))
        return 0
    if not shutil.which("docker"):
        print("ERROR: docker is required for the registry checks.", file=sys.stderr)
        return 2

    allowlist = load_allowlist(args.allowlist)
    failures: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as executor:
        for image, available, detail in executor.map(inspect, images):
            if available:
                print(f"OK    {image}")
            elif image in allowlist:
                print(f"WARN  {image} ({detail})")
            else:
                print(f"ERROR {image} ({detail})", file=sys.stderr)
                failures.append(image)
    print(f"Checked {len(images)} images; {len(failures)} missing.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
