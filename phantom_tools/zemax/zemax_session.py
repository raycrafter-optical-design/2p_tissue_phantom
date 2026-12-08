"""What every Zemax script here shares: one run's bookkeeping, and helpers for .NET values.

A ``Run`` holds the connection to OpticStudio and records what was written, every warning, and every
step that failed (with its traceback in the log). One failed step never stops the others. It is a
cut-down copy of the ``Run`` of evaluation's ``make_zemax_reference.py`` (this repository must not
import ``evaluation``). ZOSPy is not imported here.
"""

from __future__ import annotations

import json
import logging
import math
import re
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

LOG = logging.getLogger("phantom_zemax")


# A user's home folder in a Windows or POSIX path, e.g. C:\\Users\\jane or /Users/jane
HOME_FOLDER = re.compile(r"(?i)(?:[a-z]:)?[\\/]+(?:users|home)[\\/]+[^\\/\s'\"]+")


def scrub(text: str) -> str:
    """Replace any user's home folder in ``text`` by ``<home>``: run.json and run.log are committed."""
    return HOME_FOLDER.sub("<home>", text)


def plain(value: Any) -> Any:
    """A .NET value as something JSON can hold; numbers that are not finite become None.

    Text is scrubbed of home folders (``scrub``).
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, bool | int) or value is None:
        return value
    if isinstance(value, list | tuple):
        return [plain(item) for item in value]
    return scrub(str(value))


def anonymise_path(text: str) -> str:
    """A path with the user's home folder replaced by ``<home>`` (alias of ``scrub``)."""
    return scrub(str(text))


def member_names(enumeration: Any) -> list[str]:
    """The member names of a .NET enumeration (as exposed by pythonnet), or why they are unknown."""
    try:
        names = []
        for name in dir(enumeration):
            if name.startswith("_"):
                continue
            try:
                if isinstance(getattr(enumeration, name), enumeration):
                    names.append(name)
            except Exception:  # noqa: BLE001  (a method or property, not a member)
                continue
        return names
    except Exception as error:  # noqa: BLE001
        return [f"unreadable: {error}"]


def enum_member(enumeration: Any, *names: str) -> Any:
    """The first member of ``enumeration`` that exists among ``names``.

    pythonnet cannot spell ``None`` as an attribute and ZOSPy's stubs call it ``None_``, so a
    caller passes every spelling it will accept, e.g. ``enum_member(kinds, "None", "None_")``.

    Raises
    ------
    AttributeError
        If none of the names is a member.
    """
    for name in names:
        try:
            return getattr(enumeration, name)
        except AttributeError:
            continue
    raise AttributeError(f"none of {names} is a member of {enumeration}")


class Run:
    """The connection to Zemax, where files go, what was written and what failed.

    Parameters
    ----------
    zos, oss
        ZOSPy's connection and optical system (None for a run that needs no Zemax).
    output : pathlib.Path
        The folder to write in (a temporary one; the caller copies it on, because Dropbox holds
        new files open).
    settings : dict
        Every setting of the run, written to ``run.json``.
    """

    def __init__(self, zos: Any, oss: Any, output: Path, settings: dict[str, Any]) -> None:
        self.zos, self.oss, self.output, self.settings = zos, oss, output, settings
        self.failed: list[str] = []
        self.warnings: list[str] = []
        self.written: list[str] = []
        self.findings: dict[str, Any] = {}

    def attempt(self, step: str, function: Callable[[], Any]) -> Any:
        """Run ``function``; on failure log the traceback, note ``step`` and return None."""
        try:
            return function()
        except Exception as error:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            LOG.error("FAILED %s: %s: %s", step, type(error).__name__, error)
            LOG.debug("%s", traceback.format_exc())  # the file logs only
            self.failed.append(step)
            return None

    def probe(self, key: str, function: Callable[[], Any]) -> Any:
        """Like ``attempt``, and keep the outcome in ``findings[key]``.

        A success is ``{"ok": True, "value": ...}`` and a failure ``{"ok": False, "error": ...}``,
        so that a later script can be adjusted from the file without guessing.
        """
        started = time.monotonic()
        try:
            value = function()
        except Exception as error:  # noqa: BLE001
            LOG.error("FAILED %s: %s", key, error)
            LOG.debug("%s", traceback.format_exc())
            self.failed.append(key)
            self.findings[key] = {"ok": False, "error": f"{type(error).__name__}: {error}"}
            return None
        self.findings[key] = {"ok": True, "value": plain_deep(value)}
        LOG.info("ok     %s (%.1f s)", key, time.monotonic() - started)
        return value

    def fatal(self, message: str) -> None:
        """Something that makes the run's numbers untrustworthy: logged, and the run is failed.

        A failed run is kept in ``failed_runs/``, not in the reference output (see ``z1``).
        """
        LOG.error("FATAL %s", message)
        self.failed.append(message)

    def warn(self, message: str) -> None:
        """Log a warning and keep it for ``run.json``."""
        LOG.warning("WARNING %s", message)
        self.warnings.append(message)

    def path(self, relative: str) -> Path:
        """A path in the output folder, its folder made; noted as written."""
        path = self.output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if relative not in self.written:
            self.written.append(relative)
        return path

    def write_json(self, relative: str, content: Any) -> None:
        """Write ``content`` as JSON."""
        text = json.dumps(plain_deep(content), indent=1) + "\n"
        self.path(relative).write_text(text, encoding="utf-8")


def plain_deep(value: Any) -> Any:
    """``plain`` through dictionaries, lists and tuples."""
    if isinstance(value, dict):
        return {str(key): plain_deep(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [plain_deep(item) for item in value]
    return plain(value)


def software_versions(zos: Any) -> dict[str, str]:
    """The versions that made the numbers."""
    import zospy

    versions = {"zospy": zospy.__version__}
    try:
        versions["opticstudio"] = str(zos.version)
    except Exception as error:  # noqa: BLE001
        versions["opticstudio"] = f"unknown ({error})"
    return versions


def connect() -> tuple[Any, Any]:
    """Start an invisible OpticStudio with ZOSPy; return (zos, optical system)."""
    import sys

    if sys.platform != "win32":
        raise SystemExit("OpticStudio's API needs Windows: run this on the Zemax PC.")
    import zospy as zp

    zos = zp.ZOS()
    return zos, zos.connect("standalone")


def start_logging() -> None:
    """Console output of the steps (tracebacks go to each run's ``run.log`` only)."""
    import sys

    logging.basicConfig(level=logging.WARNING, format="%(message)s", stream=sys.stdout)
    logging.getLogger().handlers[0].setLevel(logging.INFO)
    LOG.setLevel(logging.DEBUG)


class _ScrubFilter(logging.Filter):
    """Removes home folders from every record that goes to a log file."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = scrub(record.getMessage())
        record.args = ()
        return True


def add_file_log(path: Path) -> logging.Handler:
    """Also log (tracebacks included) to ``path``; remove the handler with ``LOG.removeHandler``."""
    handler = logging.FileHandler(path, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    handler.addFilter(_ScrubFilter())
    LOG.addHandler(handler)
    return handler
