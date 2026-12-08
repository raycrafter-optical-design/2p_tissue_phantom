"""Check the site's internal links: every relative ``href`` and ``src`` in ``docs/`` must name a
file that exists, and every ``#anchor`` an ``id`` on the page it points to. External links
(``http``, ``https``, ``mailto``) are not fetched.

Run::

    env -u VIRTUAL_ENV uv run python -m phantom_tools.site.link_check docs
"""

from __future__ import annotations

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class _LinkReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src") and value:
                self.links.append(value)
            if name == "id" and value:
                self.ids.add(value)


def read_page(page_html: str) -> tuple[list[str], set[str]]:
    """The links (href and src) and the ids of a page."""
    reader = _LinkReader()
    reader.feed(page_html)
    return reader.links, reader.ids


def broken_links(site_folder: Path) -> list[str]:
    """Every internal link in the site that points nowhere, as "page: link (reason)"."""
    pages = {
        path: read_page(path.read_text(encoding="utf-8")) for path in site_folder.rglob("*.html")
    }
    problems = []
    for page, (links, _) in sorted(pages.items()):
        for link in links:
            parts = urlsplit(link)
            if parts.scheme or link.startswith("//"):
                continue
            target = page if not parts.path else (page.parent / unquote(parts.path)).resolve()
            name = page.relative_to(site_folder)
            if not target.exists():
                problems.append(f"{name}: {link} (no such file)")
                continue
            if parts.fragment and target.suffix == ".html":
                target_ids = pages.get(target, pages.get(target.resolve(), ([], set())))[1]
                if parts.fragment not in target_ids:
                    problems.append(f"{name}: {link} (no such anchor)")
    return problems


def main() -> None:
    """Print broken links and exit 1 if there are any."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("site", type=Path, help="the site folder (docs)")
    problems = broken_links(parser.parse_args().site.resolve())
    for problem in problems:
        print(problem)
    print(f"{len(problems)} broken links")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
