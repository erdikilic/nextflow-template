"""Every bundle copy of a shared helper equals its canonical file in shared/helpers/."""

from __future__ import annotations

import sync_helpers


def test_every_helper_copy_is_current() -> None:
    stale = [str(path.relative_to(sync_helpers.ROOT)) for path in sync_helpers.differing()]
    assert stale == [], "run bin/sync_helpers.py"
