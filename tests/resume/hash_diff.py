"""Print the hash entries of each task whose cache hash differs between two `-dump-hashes json` logs.

A second-run task is compared with the first-run task of the same process and tag
that shares the most entries, since task indices follow submission order.
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

TASK = re.compile(r"\[([^\]]+)\] cache hash: (\w+); mode: \w+; entries: (\[.*?\n\])", re.DOTALL)
NAME = re.compile(r"^(.*?)(?: \((.*)\))?$", re.DOTALL)
# Work directories are shortened to a prefix that still tells two directories apart.
WORK_PATH = re.compile(r"\S*?/work/(tmp/)?([0-9a-f]{2})/([0-9a-f]{6})[0-9a-f]{24}/")
SHOWN_TASKS = 5
SHOWN_CHARS = 400


def tasks(log):
    found = []
    for match in TASK.finditer(Path(log).read_text()):
        entries = json.loads(match.group(3))
        process, tag = NAME.match(match.group(1)).groups()
        found.append(((process, tag or "null"), match.group(2), entries))
    return found


def shown(value):
    return WORK_PATH.sub(r"<work>/\1\2/\3/", value)[:SHOWN_CHARS]


def matching(entries, other):
    return sum(a["hash"] == b["hash"] for a, b in zip(entries, other, strict=False))


def main(first_log, second_log):
    first = tasks(first_log)
    known = {digest for _key, digest, _entries in first}
    by_key = defaultdict(list)
    for key, _digest, entries in first:
        by_key[key].append(entries)
    changed = defaultdict(list)
    for key, digest, entries in tasks(second_log):
        if digest in known:
            continue
        candidates = by_key.get(key, [])
        before = max(candidates, key=lambda c: matching(entries, c)) if candidates else None
        changed[key[0]].append((key[1], before, entries))
    for process, items in sorted(changed.items()):
        print(f"{process}: {len(items)} task(s) with a new hash")
        for tag, before, after in items[:SHOWN_TASKS]:
            print(f"  {tag}")
            if before is None:
                print("    no task of the first run shares its process and tag")
                continue
            for old, new in zip(before, after, strict=False):
                if old["hash"] != new["hash"]:
                    print(f"    {old['type']}")
                    print(f"      first:  {shown(old['value'])}")
                    print(f"      second: {shown(new['value'])}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
