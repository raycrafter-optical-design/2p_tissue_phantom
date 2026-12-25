"""The dates of the RayCrafter commits that made the results the pages show.

The results' files name the commit but not its date, and the site is built with no network. So the
dates are in ``data/raycrafter_commits.json``, which this script writes from GitHub: every commit
the pages name, with its committer's date (UTC). Run it after a pin move or a new Zemax
comparison (needs ``gh``; reads only)::

    env -u VIRTUAL_ENV uv run python -m phantom_tools.site.raycrafter_commits

A page that names a commit with no date there does not build.
"""

from __future__ import annotations

import datetime
import json
import subprocess
import tempfile
from pathlib import Path

DATES_FILE = Path(__file__).with_name("data") / "raycrafter_commits.json"
GITHUB_COMMIT = "repos/raycrafter-optical-design/RayCrafter/commits/{commit}"
SHORT_HASH_LENGTH = 8


def long_date(day: str) -> str:
    """ "24 December 2026" from "2026-12-24"."""
    date = datetime.date.fromisoformat(day)
    return f"{date.day} {date:%B %Y}"


def commit_date(commit: str, dates: dict[str, str]) -> str:
    """The day ("2026-12-24") of a commit, given in full or shortened.

    Parameters
    ----------
    commit : str
        A full hash or its first characters.
    dates : dict
        Full hash to day (``DATES_FILE``).

    Raises
    ------
    KeyError
        If the file does not have exactly one such commit.
    """
    found = [day for full, day in dates.items() if full.startswith(commit)]
    if len(found) != 1:
        raise KeyError(
            f"{len(found)} dates for RayCrafter commit {commit!r}: run "
            "python -m phantom_tools.site.raycrafter_commits"
        )
    return found[0]


def results_text(commits: tuple[str, ...]) -> str:
    """The footer's sentence on a page's results: each commit once, with its date; "" for none."""
    dates = json.loads(DATES_FILE.read_text(encoding="utf-8"))
    short = dict.fromkeys(commit[:SHORT_HASH_LENGTH] for commit in commits)
    listed = "; ".join(f"{each} ({long_date(commit_date(each, dates))})" for each in short)
    return (
        f"Results from RayCrafter commit{'s' if len(short) > 1 else ''} {listed}." if short else ""
    )


def main() -> None:
    """Write the dates of every commit that the pages name."""
    from phantom_tools.site.build_site import PAGE_BUILDERS, REPOSITORY_ROOT
    from phantom_tools.site.context import SiteContext

    with tempfile.TemporaryDirectory() as folder:
        context = SiteContext.for_repository(REPOSITORY_ROOT, Path(folder))
        named = {c for builder in PAGE_BUILDERS for c in builder(context).raycrafter_commits}
    dates = {}
    for commit in sorted(named):
        answer = subprocess.run(
            ["gh", "api", GITHUB_COMMIT.format(commit=commit)],
            check=True, capture_output=True, text=True,
        )  # fmt: skip
        record = json.loads(answer.stdout)
        dates[record["sha"]] = record["commit"]["committer"]["date"][:10]
    DATES_FILE.write_text(json.dumps(dict(sorted(dates.items())), indent=1) + "\n")
    print(DATES_FILE)


if __name__ == "__main__":
    main()
