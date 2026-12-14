#!/usr/bin/env python3
"""Copy shared/ into every skill so each skill folder is self-contained.

    python tools/sync_shared.py          # copy
    python tools/sync_shared.py --check  # exit 1 if any copy is stale

shared/scripts/*    -> <skill>/scripts/
shared/references/* -> <skill>/references/

Edit only the files under shared/. The copies are byte-identical, and
tests/test_skills.py fails when they drift.
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
SKILLS = ("equity-research", "private-deal-analysis", "opportunity-scout")


def pairs():
    for skill in SKILLS:
        for kind in ("scripts", "references"):
            for src in sorted((SHARED / kind).glob("*")):
                if src.is_file() and src.suffix in {".py", ".md"}:
                    yield src, ROOT / skill / kind / src.name


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    stale = []
    for src, dst in pairs():
        if dst.exists() and filecmp.cmp(src, dst, shallow=False):
            continue
        if a.check:
            stale.append(str(dst.relative_to(ROOT)))
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            print(f"synced {dst.relative_to(ROOT)}")
    if stale:
        print("stale copies (run tools/sync_shared.py):\n  " + "\n  ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
