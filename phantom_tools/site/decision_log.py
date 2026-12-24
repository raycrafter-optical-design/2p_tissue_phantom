"""Read ``log.md`` (the decision log) into entries, and render them as HTML.

The site's "Assumptions and log" page shows every entry, and the other pages cite the entries
they rest on by linking to its anchor. An entry is a level-2 heading
``## YYYY-MM-DD: Title`` followed by Markdown paragraphs (each usually opening with a bold label
such as ``**Decision:**``) and bullet lists.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from phantom_tools.site.frame import REPOSITORY_URL, escape, inline_markdown

_HEADING = re.compile(r"^## (\d{4}-\d{2}-\d{2}): (.+?)\s*$")
_BULLET = re.compile(r"^(\s*)- (.*)$")


@dataclass(frozen=True)
class LogEntry:
    """One decision-log entry.

    Attributes
    ----------
    date : str
        ISO date from the heading.
    title : str
        Heading text after the date.
    body : str
        The entry's Markdown, without the heading.
    """

    date: str
    title: str
    body: str

    @property
    def display_title(self) -> str:
        """The title with its first letter capitalised (some entries start lower case)."""
        return self.title[:1].upper() + self.title[1:]

    @property
    def anchor(self) -> str:
        """A stable HTML id from the date and title."""
        words = re.sub(r"[^a-z0-9]+", "-", self.title.lower()).strip("-")
        return f"log-{self.date}-{words[:60].rstrip('-')}"

    @property
    def status(self) -> str:
        """ "proposed" if the entry says it awaits Rob; "decided (Rob, via the coordinator)" or
        "decided (Rob)" if it records Rob's decision; else "logged" (an agent's recorded choice
        or a run's result)."""
        text = f"{self.title}\n{self.body}"
        if re.search(r"proposed, awaiting Rob|\(proposed", text):
            return "proposed"
        if "Rob via the coordinator" in text:
            return "decided (Rob, via the coordinator)"
        decided = r"decided, Rob|\(decided|Decision \(Rob\)|Decided by Rob|Rob accepted"
        if re.search(decided + r"|Rob's decisions\b|Rob chose|Decision \(Rob,", text):
            # An entry that also lists "Agent's choices" says which parts Rob did not decide.
            if "**Agent's choices:**" in text:
                return "decided (Rob), plus agent's choices"
            return "decided (Rob)"
        return "logged"


def parse_log(text: str) -> list[LogEntry]:
    """The entries of a decision log, in file order. Text before the first entry is ignored."""
    entries: list[LogEntry] = []
    date = title = None
    lines: list[str] = []
    for line in text.splitlines():
        match = _HEADING.match(line)
        if match:
            if date is not None:
                entries.append(LogEntry(date, title, "\n".join(lines).strip()))
            date, title, lines = match.group(1), match.group(2), []
        elif date is not None:
            lines.append(line)
    if date is not None:
        entries.append(LogEntry(date, title, "\n".join(lines).strip()))
    return entries


def load_log(path: Path) -> list[LogEntry]:
    """The entries of the decision log at ``path``."""
    return parse_log(path.read_text(encoding="utf-8"))


def find_entry(entries: list[LogEntry], title_fragment: str) -> LogEntry:
    """The single entry whose title contains ``title_fragment`` (case-insensitive).

    Raises
    ------
    KeyError
        If no entry or more than one matches, so that a renamed entry breaks the build rather
        than leaving a dead citation.
    """
    fragment = title_fragment.lower()
    matches = [entry for entry in entries if fragment in entry.title.lower()]
    if len(matches) != 1:
        raise KeyError(f"{len(matches)} log entries match {title_fragment!r}")
    return matches[0]


def cite(entries: list[LogEntry], *title_fragments: str) -> str:
    """A "Decision log: ..." line naming the given entries of ``log.md``, with a link to it."""
    links = []
    for fragment in title_fragments:
        entry = find_entry(entries, fragment)
        links.append(
            f"{escape(entry.date)}: {inline_markdown(entry.display_title, link_issues=False)}"
        )
    label = "Decision log" if len(links) == 1 else "Decision log entries"
    log = f'<a href="{REPOSITORY_URL}/blob/main/log.md">log.md</a>'
    return f'<p class="cites">{label} ({log}): ' + " · ".join(links) + "</p>"


def markdown_blocks_to_html(body: str) -> str:
    """The entry's Markdown as HTML: paragraphs and (flattened) bullet lists.

    A new paragraph starts at a blank line or at a line opening with ``**``; other lines continue
    the paragraph or bullet above them.
    """
    blocks: list[tuple[str, str]] = []  # ("p" or "li", text)
    for line in body.splitlines():
        bullet = _BULLET.match(line)
        stripped = line.strip()
        if not stripped:
            blocks.append(("break", ""))
        elif bullet:
            blocks.append(("li", bullet.group(2)))
        elif stripped.startswith("**") or not blocks or blocks[-1][0] == "break":
            blocks.append(("p", stripped))
        else:
            kind, text = blocks[-1]
            blocks[-1] = (kind, f"{text} {stripped}")
    html_parts: list[str] = []
    in_list = False
    for kind, text in blocks:
        if kind == "li" and not in_list:
            html_parts.append("<ul>")
            in_list = True
        if kind != "li" and in_list:
            html_parts.append("</ul>")
            in_list = False
        if kind == "li":
            html_parts.append(f"<li>{inline_markdown(text)}</li>")
        elif kind == "p":
            html_parts.append(f"<p>{inline_markdown(text)}</p>")
    if in_list:
        html_parts.append("</ul>")
    return "\n".join(html_parts)


# Words whose trailing full stop does not end a sentence.
_ABBREVIATIONS = ("Fig", "Figs", "Opt", "e.g", "i.e", "No", "vs", "approx", "Eq")


def first_sentence(body: str, minimum_length: int = 40, maximum_length: int = 240) -> str:
    """The first sentence of the entry (after its bold label), for a one-line summary.

    A sentence ends at ". " or "; " at least ``minimum_length`` characters in, unless the full
    stop follows a known abbreviation (Fig., Opt., ...) or the break is inside a parenthesis.
    Longer text is cut at a word boundary.
    """
    text = " ".join(line.strip() for line in body.splitlines() if line.strip())
    text = re.sub(r"^\*\*[^*]+:\*\*\s*", "", text)
    for match in re.finditer(r"[.;](\s|$)", text):
        end = match.start()
        if end < minimum_length:
            continue
        previous_word = re.split(r"[\s(]", text[:end])[-1]
        if text[end] == "." and previous_word in _ABBREVIATIONS:
            continue
        if text[:end].count("(") > text[:end].count(")"):
            continue  # inside a parenthesis
        text = text[: end + 1]
        break
    if len(text) > maximum_length:
        text = text[:maximum_length].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
    return text
