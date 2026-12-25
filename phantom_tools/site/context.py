"""What every page builder needs: the repository, the output folder, the decision log, and a
way to copy a figure into the site."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from phantom_tools.site.decision_log import LogEntry, load_log


@dataclass
class Page:
    """A built page, before it is framed.

    Attributes
    ----------
    file_name : str
        Name in ``docs/`` (also its key in the site bar).
    title, eyebrow, heading : str
        Plain text.
    lede : str
        HTML, one or two sentences.
    body : str
        HTML sections.
    raycrafter_commits : tuple of str
        The RayCrafter commits that made the page's results, read from the results' files; empty if
        it shows none. The footer gives them with their dates.
    zemax_comparison_commits : tuple of str
        The RayCrafter commits compared with Zemax in the Z1-Z3 results the page quotes, if any.
    """

    file_name: str
    title: str
    eyebrow: str
    heading: str
    lede: str
    body: str
    raycrafter_commits: tuple[str, ...] = ()
    zemax_comparison_commits: tuple[str, ...] = ()


@dataclass
class SiteContext:
    """Paths and shared state for the page builders.

    Attributes
    ----------
    repository_root : Path
        The checkout the site is built from.
    output_folder : Path
        Where the HTML goes (``docs/``).
    log_entries : list of LogEntry
        ``log.md``.
    copied_figures : list of Path
        Every figure copied so far (relative to ``output_folder``).
    """

    repository_root: Path
    output_folder: Path
    log_entries: list[LogEntry] = field(default_factory=list)
    copied_figures: list[Path] = field(default_factory=list)

    @classmethod
    def for_repository(cls, repository_root: Path, output_folder: Path) -> SiteContext:
        """A context with the repository's decision log loaded."""
        return cls(
            repository_root=repository_root,
            output_folder=output_folder,
            log_entries=load_log(repository_root / "log.md"),
        )

    def path(self, relative: str) -> Path:
        """A path in the repository."""
        return self.repository_root / relative

    def read_json(self, relative: str) -> dict:
        """A JSON file of the repository."""
        return json.loads(self.path(relative).read_text(encoding="utf-8"))

    def copy_figure(self, relative: str) -> str:
        """Copy a repository figure into ``figures/`` of the site, under a name built from its
        path, and return its ``src`` relative to the site's pages."""
        source = self.path(relative)
        target_name = relative.replace("/", "__")
        target = self.output_folder / "figures" / target_name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        self.copied_figures.append(target.relative_to(self.output_folder))
        return f"figures/{target_name}"
