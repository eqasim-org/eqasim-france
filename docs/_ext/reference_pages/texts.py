"""The texts written by hand that the pages copy as they are, in ``docs/_ext/texts/``:
the introduction of the page of each folder of stages (``stages/<folder>.md``), the
page of the configuration file (``configuration.md``) and the note at the top of the
pages of the output files (``outputs_note.md``). They are read at every build, so that
a change is taken into account without restarting Sphinx."""

from __future__ import annotations

from .settings import TEXTS


def read_text(name: str) -> str:
    """A text of docs/_ext/texts/, as it is."""
    return (TEXTS / name).read_text(encoding="utf-8")


def root_description(root: str) -> str | None:
    """The introduction of the page of a folder of stages, None if it has none."""
    path = TEXTS / "stages" / f"{root}.md"
    return path.read_text(encoding="utf-8") if path.exists() else None
