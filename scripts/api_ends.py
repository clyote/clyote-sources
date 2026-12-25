#!/usr/bin/env python3
"""Fail when the API version a source reads ends within 90 days. Standard library only.

    python3 -I scripts/api_ends.py [--root DIR] [--today YYYY-MM-DD]

A source whose API version has an end says so in `<id>/README.md`, on a line of its own:
`API version ends: YYYY-MM-DD`. The README is not a file of a version, so the line may change.
"""

import argparse
import datetime
import re
import sys
from pathlib import Path

NOTICE = datetime.timedelta(days=90)
LINE = re.compile(r"API version ends: ([0-9]{4}-[0-9]{2}-[0-9]{2})")


def end_date(line):
    """The date of a line, or None when the line is not written as it must be."""
    match = LINE.fullmatch(line.rstrip())
    if match is None:
        return None
    try:
        return datetime.date.fromisoformat(match[1])
    except ValueError:
        return None


def problems(root, today):
    found = []
    for readme in sorted(root.glob("*/README.md")):
        source = readme.parent.name
        for line in readme.read_text(encoding="utf-8").splitlines():
            # A line that means to say it, written another way, must not pass unseen.
            if not line.lstrip(" -*>").lower().startswith("api version ends"):
                continue
            end = end_date(line)
            if end is None:
                found.append(f"{source}: write `API version ends: YYYY-MM-DD`, not `{line}`")
            elif end - today <= NOTICE:
                found.append(f"{source}: its API version ends on {end}: publish a new version")
    return found


def main():
    parser = argparse.ArgumentParser(description="Look for API versions that end soon.")
    parser.add_argument("--root", default=Path(__file__).resolve().parent.parent, type=Path)
    parser.add_argument(
        "--today",
        type=datetime.date.fromisoformat,
        default=datetime.datetime.now(datetime.timezone.utc).date(),
    )
    options = parser.parse_args()
    found = problems(options.root, options.today)
    for problem in found:
        print(problem, file=sys.stderr)
    if not found:
        print("ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
