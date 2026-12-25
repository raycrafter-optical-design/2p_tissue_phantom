"""Build the GitHub Pages site into ``docs/`` (Pages serves ``main``'s ``/docs`` folder).

Every table, chip and figure comes from files committed in this repository: the Zemax
comparison reports in ``zemax_runs/``, the reproduction results in ``reproduction/results/``,
``log.md``, the evaluation snapshot in ``phantom_tools/site/data/`` and, once WP7 is done,
``user_designs/results.json``. The generated HTML is committed; CI builds nothing.

Run (Mac, from the repository root)::

    env -u VIRTUAL_ENV uv run --extra dev python -m phantom_tools.site.build_site
    env -u VIRTUAL_ENV uv run python -m phantom_tools.site.link_check docs
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

from phantom_tools.site.context import SiteContext
from phantom_tools.site.frame import render_page
from phantom_tools.site.pages_aplanatic_objective import aplanatic_objective_page
from phantom_tools.site.pages_overview import landing_page, model_page
from phantom_tools.site.pages_paths import dll_page, patent_objectives_page
from phantom_tools.site.pages_reproduction import reproduction_page
from phantom_tools.site.pages_simple_model import simple_model_page
from phantom_tools.site.raycrafter_commits import long_date, results_text

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]

# What the pages are built from: a change in any of these moves the footer's commit.
SOURCE_PATHS = (
    "phantom_tools/site",
    "phantom_tools/paper.py",
    "phantom_tools/paper_audit.py",
    "zemax_runs",
    "reproduction",
    "paper",
    "objectives",
    "user_designs",
    "objective_validation",
    "showcase",
    "simple_model",
    "log.md",
    "pyproject.toml",
)
STYLE_SHEET = Path(__file__).with_name("style.css")

PAGE_BUILDERS = (
    landing_page,
    model_page,
    reproduction_page,
    dll_page,
    patent_objectives_page,
    aplanatic_objective_page,
    simple_model_page,
)


def _with_long_date(hash_and_day: str) -> tuple[str, str]:
    """("0123abcd", "24 December 2026") from git's "0123abcd 2026-12-24"."""
    short_hash, day = hash_and_day.split()
    return short_hash, long_date(day)


def source_commit(repository_root: Path) -> str:
    """The short hash and the date of the last commit that changed the site's sources or data, marked
    if any of them has uncommitted changes ("0123abcd, 24 December 2026"). The date is the commit's
    own (its committer's day), not the build's. Committing docs/ does not move it, so rebuilding a committed
    site gives identical files."""

    def git(*arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(repository_root), *arguments],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    found = git("log", "-1", "--format=%h %cs", "--abbrev=8", "--", *SOURCE_PATHS)
    commit = "{}, {}".format(*_with_long_date(found))
    changed = git("status", "--porcelain", "--untracked-files=no", "--", *SOURCE_PATHS)
    return commit + (" (with uncommitted changes)" if changed else "")


def build(repository_root: Path, output_folder: Path) -> list[Path]:
    """Write every page, the style sheet and the figures; return the pages written.

    The output folder is emptied first, so a page or figure that is no longer built does not
    linger.
    """
    if output_folder.exists():
        shutil.rmtree(output_folder)
    output_folder.mkdir(parents=True)
    (output_folder / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copyfile(STYLE_SHEET, output_folder / "style.css")
    context = SiteContext.for_repository(repository_root, output_folder)
    commit = source_commit(repository_root)
    written = []
    for builder in PAGE_BUILDERS:
        page = builder(context)
        html = render_page(
            file_name=page.file_name,
            title=page.title,
            eyebrow=page.eyebrow,
            heading=page.heading,
            lede=page.lede,
            body=page.body,
            commit=commit,
            results_from=results_text(page.raycrafter_commits, page.zemax_comparison_commits),
        )
        path = output_folder / page.file_name
        path.write_text(html, encoding="utf-8")
        written.append(path)
    return written


def main() -> None:
    """Build the site."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=REPOSITORY_ROOT / "docs")
    arguments = parser.parse_args()
    written = build(REPOSITORY_ROOT, arguments.output)
    for path in written:
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
