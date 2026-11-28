"""Flag quick references whose platform facts have not been re-verified in 30 days.

    python3 scripts/check_quickrefs.py            # exit 1 if any quickref is stale or has no date

Every labs/*/quickref.md ends its status table with a line of this form:

    Verified on 2026-11-27 against https://platform.claude.com/docs/en/...

Standard library only, so the nightly job can run it with the system python3.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_AGE_DAYS = 30
PATTERN = re.compile(r"Verified on (\d{4}-\d{2}-\d{2}) against (\S+)")


def main() -> int:
    problems = []
    for quickref in sorted(ROOT.glob("labs/*/quickref.md")):
        found = PATTERN.findall(quickref.read_text(encoding="utf-8"))
        if not found:
            problems.append(f"{quickref.relative_to(ROOT)}: no 'Verified on <date> against <URL>' line")
            continue
        for day, url in found:
            age = (date.today() - date.fromisoformat(day)).days
            if age > MAX_AGE_DAYS:
                problems.append(f"{quickref.relative_to(ROOT)}: verified {age} days ago against {url}")
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
