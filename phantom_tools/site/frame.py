"""The frame of every site page and small HTML helpers.

The look is the evaluation pages' (IBM Plex, teal accent, light and dark), copied into
``style.css`` beside this module rather than imported from that repository. Every page sits in
``docs/`` itself, so links between pages are plain file names.
"""

from __future__ import annotations

import html
import re

REPOSITORY_URL = "https://github.com/raycrafter-optical-design/2p_tissue_phantom"
RAYCRAFTER_URL = "https://github.com/raycrafter-optical-design/raycrafter"
EVALUATION_PAGES_URL = "https://raycrafter-optical-design.github.io/evaluation/"

# (file name, label): the site's pages, in the order the bar shows them.
SITE_PAGES = (
    ("index.html", "Overview"),
    ("model.html", "Phantom model"),
    ("reproduction.html", "Paper reproduction"),
    ("z0.html", "Z0"),
    ("z1.html", "Z1"),
    ("z2.html", "Z2"),
    ("z3.html", "Z3"),
    ("objective_dll.html", "Objective DLL"),
    ("patent_objectives.html", "Patent objectives"),
    ("aplanatic_objective.html", "Aplanatic objective"),
    ("user_designs.html", "User designs"),
    ("simple_model.html", "Simple model"),
    ("assumptions.html", "Assumptions and log"),
)

FRAME = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>@@TITLE@@</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@500;600;700&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500&display=swap">
<link rel="stylesheet" href="style.css">
<script>
(function () {
  var saved = localStorage.getItem("theme");
  if (saved) document.documentElement.setAttribute("data-theme", saved);
})();
</script>
</head>
<body class="page-@@PAGE@@">
<div class="wrap" style="grid-template-columns:minmax(0,1fr)">
<main>
@@BAR@@
<header class="top">
  <p class="eyebrow">@@EYEBROW@@</p>
  <h1>@@HEADING@@</h1>
  <p class="lede">@@LEDE@@</p>
</header>

@@BODY@@

<footer>Built from commit @@COMMIT@@ (the last to change the pages' sources or data)
by <code>phantom_tools/site/build_site.py</code>.
<a href="@@REPOSITORY@@">Source on GitHub</a>.</footer>
</main>
</div>
<script>
document.getElementById("theme-toggle").addEventListener("click", function () {
  var root = document.documentElement;
  var dark = root.getAttribute("data-theme") === "dark" ||
    (!root.getAttribute("data-theme") && matchMedia("(prefers-color-scheme: dark)").matches);
  var next = dark ? "light" : "dark";
  root.setAttribute("data-theme", next);
  localStorage.setItem("theme", next);
});
</script>
</body>
</html>
"""


def escape(text: object) -> str:
    """HTML-escape ``text`` (any object, via ``str``)."""
    return html.escape(str(text))


def site_bar_html(current: str) -> str:
    """The bar of links to every page, with ``current`` (a file name) marked."""
    links = []
    for file_name, label in SITE_PAGES:
        if file_name == current:
            links.append(f'<b aria-current="page">{escape(label)}</b>')
        else:
            links.append(f'<a href="{file_name}">{escape(label)}</a>')
    toggle = '<button class="theme-toggle" id="theme-toggle" type="button">Light / dark</button>'
    return '<nav class="sitebar" aria-label="Site">' + " ".join(links) + toggle + "</nav>"


def render_page(
    *, file_name: str, title: str, eyebrow: str, heading: str, lede: str, body: str, commit: str
) -> str:
    """A whole page: the bar, a header with a short lede (HTML), then ``body`` (HTML)."""
    return (
        FRAME.replace("@@TITLE@@", escape(title))
        .replace("@@PAGE@@", escape(file_name.removesuffix(".html")))
        .replace("@@BAR@@", site_bar_html(file_name))
        .replace("@@EYEBROW@@", escape(eyebrow))
        .replace("@@HEADING@@", escape(heading))
        .replace("@@LEDE@@", lede)
        .replace("@@BODY@@", body.strip())
        .replace("@@COMMIT@@", escape(commit))
        .replace("@@REPOSITORY@@", REPOSITORY_URL)
    )


# ---------------------------------------------------------------- small pieces


def chip(verdict: str) -> str:
    """A verdict chip: PASS green, FAIL/ERROR red, anything else (pending, superseded) amber."""
    word = verdict.upper()
    kind = {"PASS": "ok", "SAME": "ok", "FAIL": "bad", "ERROR": "bad", "INCOMPLETE": "bad"}.get(
        word, "warn"
    )
    return f'<span class="chip {kind}">{escape(verdict)}</span>'


DIGITISED = '<span class="digitised">digitised</span>'


def callout(heading_html: str, text_html: str, kind: str = "") -> str:
    """A boxed note with a heading (HTML: escape plain text first): ``kind`` is "" (red: a
    failure), "warn", "info" or "ok"."""
    css_class = f"callout {kind}".strip()
    return f'<div class="{css_class}"><strong class="h">{heading_html}</strong>{text_html}</div>'


def more_detail(inner_html: str, summary: str = "More detail") -> str:
    """Collapsed detail under a note."""
    return f'<details class="more"><summary>{escape(summary)}</summary>{inner_html}</details>'


def drilldown(inner_html: str, summary: str) -> str:
    """A collapsed table or list (accent border, not the red failure box)."""
    return f'<details class="drilldown"><summary>{escape(summary)}</summary>{inner_html}</details>'


def table(headers: list[str], rows: list[list[str]], numeric: set[int] | None = None) -> str:
    """A table. Cells are HTML already (escape them first); ``numeric`` columns align right.

    A cell may be a ``(html, css_class)`` pair to colour it.
    """
    numeric = numeric or set()
    head = "".join(
        f'<th class="num">{escape(h)}</th>' if i in numeric else f"<th>{escape(h)}</th>"
        for i, h in enumerate(headers)
    )
    body_rows = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            css = ["num"] if i in numeric else []
            if isinstance(cell, tuple):
                cell, extra_class = cell
                css.append(extra_class)
            attribute = f' class="{" ".join(css)}"' if css else ""
            cells.append(f"<td{attribute}>{cell}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return (
        '<div class="scroll"><table><thead><tr>'
        + head
        + "</tr></thead><tbody>"
        + "".join(body_rows)
        + "</tbody></table></div>"
    )


def figure(src: str, caption_html: str, alt: str, full_height: bool = False) -> str:
    """A figure on a white plate (``src`` relative to ``docs/``); ``full_height`` lifts the
    usual height cap, for a figure of many panels that must be read at the page's width."""
    opening = '<figure class="full-height">' if full_height else "<figure>"
    return (
        f'{opening}<div class="plate"><img src="{escape(src)}" alt="{escape(alt)}" '
        f'loading="lazy"></div><figcaption>{caption_html}</figcaption></figure>'
    )


def section(section_id: str, heading: str, inner_html: str) -> str:
    """A page section with an anchor."""
    return f'<section id="{section_id}">\n<h2>{escape(heading)}</h2>\n{inner_html}\n</section>'


def tally(counts: list[tuple[str, str, str]]) -> str:
    """Big numbers in boxes: (value, label, colour variable such as "ok")."""
    boxes = "".join(
        f'<div><b style="color:var(--{colour})">{escape(value)}</b><span>{escape(label)}</span></div>'
        for value, label, colour in counts
    )
    return f'<div class="tally">{boxes}</div>'


def issue_link(number: int, repository: str = "2p_tissue_phantom") -> str:
    """A link to a GitHub issue of this repository (or ``repository`` in the same org)."""
    if repository == "2p_tissue_phantom":
        return f'<a href="{REPOSITORY_URL}/issues/{number}">#{number}</a>'
    url = f"https://github.com/raycrafter-optical-design/{repository}/issues/{number}"
    return f'<a href="{url}">{escape(repository)}#{number}</a>'


def source_link(path: str, label: str | None = None) -> str:
    """A link to a file or folder of this repository on GitHub (``main``)."""
    return f'<a href="{REPOSITORY_URL}/tree/main/{path}"><code>{escape(label or path)}</code></a>'


def points(fraction: float, signed: bool = False, digits: int = 2) -> str:
    """A fraction of the emitted light as percentage points ("12.34" or "+0.05")."""
    return f"{100 * fraction:{'+' if signed else ''}.{digits}f}"


_INLINE_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")
_ISSUE = re.compile(r"(?<![\w/#&])((?:raycrafter)?#)(\d+)\b")


def inline_markdown(text: str, link_issues: bool = True) -> str:
    """Escape ``text`` and turn its inline Markdown (code, bold, italic, issue numbers) into HTML.

    ``#45`` links to this repository's issue 45 and ``raycrafter#316`` to RayCrafter's. Issue
    numbers inside code spans are left alone. Pass ``link_issues=False`` for text that will sit
    inside a link itself (links cannot nest).
    """
    pieces = _INLINE_CODE.split(text)
    out = []
    for index, piece in enumerate(pieces):
        if index % 2 == 1:
            out.append(f"<code>{escape(piece)}</code>")
            continue
        piece = escape(piece)
        piece = _BOLD.sub(r"<strong>\1</strong>", piece)
        piece = _ITALIC.sub(r"<em>\1</em>", piece)
        if link_issues:
            piece = _ISSUE.sub(_issue_replacement, piece)
        out.append(piece)
    return "".join(out)


def _issue_replacement(match: re.Match) -> str:
    prefix, number = match.group(1), int(match.group(2))
    if prefix == "raycrafter#":
        return issue_link(number, "raycrafter")
    return issue_link(number)
