"""Snapshot of the patent objectives' status on the evaluation pages.

The patent objectives (three water-immersion, one dry) are checked against Zemax (sequential) in the
`evaluation` repository, which owns that check. This page builder does not import from that
repository; instead this script reads each objective's generated page from a local checkout
(``git show <ref>:<page>``) and writes the tally and the "Not working on this page" list to
``data/evaluation_objectives.json``, which the site then shows with the evaluation commit and a
link to the live page.

Run (Mac, from this repository)::

    env -u VIRTUAL_ENV uv run python -m phantom_tools.site.evaluation_snapshot <evaluation checkout>
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

SNAPSHOT_PATH = Path(__file__).parent / "data" / "evaluation_objectives.json"

# (key, page folder in evaluation's designs/from_raycrafter/)
OBJECTIVES = (
    ("olympus_xlumplfln20xw", "objective_olympus_xlumplfln20xw"),
    ("nikon_cfi75_lwd16xw", "objective_nikon_cfi75_lwd16xw"),
    ("olympus_lumplfln40xw", "objective_olympus_lumplfln40xw"),
    ("olympus_uplsapo10x", "objective_olympus_uplsapo10x"),
)
PAGE_TEMPLATE = "designs/from_raycrafter/{folder}/HTML_summary/index.html"


class _PageReader(HTMLParser):
    """Collects the page's <h1>, the tally boxes and the "Not working on this page" items."""

    def __init__(self) -> None:
        super().__init__()
        self.heading = ""
        self.tally: dict[str, int] = {}
        self.not_working: list[str] = []
        self._in_heading = False
        self._in_tally = 0
        self._tally_number: str | None = None
        self._tally_tag = ""
        self._in_not_working = False
        self._callout_depth = 0
        self._item: list[str] | None = None
        self._strong_text: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "h1":
            self._in_heading = True
        if tag == "div" and "tally" in classes and not self.tally:
            self._in_tally = 1
        elif tag == "div" and self._in_tally:
            self._in_tally += 1
        if self._in_tally and tag in ("b", "span"):
            self._tally_tag = tag
        if tag == "div" and "callout" in classes and not self.not_working:
            self._callout_depth = 1
        elif tag == "div" and self._callout_depth:
            self._callout_depth += 1
        if self._callout_depth and tag == "strong":
            self._strong_text = []
        if self._in_not_working and tag == "li":
            self._item = []

    def handle_endtag(self, tag):
        if tag == "h1":
            self._in_heading = False
        if tag in ("b", "span"):
            self._tally_tag = ""
        if tag == "div" and self._in_tally:
            self._in_tally -= 1
        if tag == "strong" and self._strong_text is not None:
            if "".join(self._strong_text).strip() == "Not working on this page":
                self._in_not_working = True
            self._strong_text = None
        if tag == "li" and self._item is not None:
            self.not_working.append(re.sub(r"\s+", " ", "".join(self._item)).strip())
            self._item = None
        if tag == "div" and self._callout_depth:
            self._callout_depth -= 1
            if not self._callout_depth:
                self._in_not_working = False

    def handle_data(self, data):
        if self._in_heading:
            self.heading += data
        if self._tally_tag == "b":
            self._tally_number = data.strip()
        elif self._tally_tag == "span" and self._tally_number is not None:
            self.tally[data.strip()] = int(self._tally_number)
            self._tally_number = None
        if self._strong_text is not None:
            self._strong_text.append(data)
        if self._item is not None:
            self._item.append(data)


def read_page(page_html: str) -> dict:
    """The heading, the tally (label -> count) and the "Not working" items of an evaluation
    design page."""
    reader = _PageReader()
    reader.feed(page_html)
    return {
        "heading": html.unescape(reader.heading.strip()),
        "tally": reader.tally,
        "not_working": reader.not_working,
    }


def _git(evaluation: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-C", str(evaluation), *arguments], check=True, capture_output=True, text=True
    ).stdout


def snapshot(evaluation: Path, ref: str = "origin/main") -> dict:
    """Read every objective page at ``ref`` of the evaluation checkout."""
    commit = _git(evaluation, "rev-parse", ref).strip()
    date = _git(evaluation, "show", "-s", "--format=%cs", commit).strip()
    objectives = {}
    for key, folder in OBJECTIVES:
        page_path = PAGE_TEMPLATE.format(folder=folder)
        page = read_page(_git(evaluation, "show", f"{commit}:{page_path}"))
        page["page"] = page_path
        objectives[key] = page
    return {"evaluation_commit": commit, "evaluation_date": date, "objectives": objectives}


def main() -> None:
    """Write the snapshot JSON."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evaluation", type=Path, help="a checkout of the evaluation repository")
    parser.add_argument("--ref", default="origin/main", help="git ref to read (origin/main)")
    arguments = parser.parse_args()
    data = snapshot(arguments.evaluation, arguments.ref)
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(
        json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"wrote {SNAPSHOT_PATH} (evaluation {data['evaluation_commit'][:8]})")


if __name__ == "__main__":
    main()
