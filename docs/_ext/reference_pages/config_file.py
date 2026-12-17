"""Reading ``config_full.yml``: the descriptions and possible values of the options, in
their comments, and the stages of the ``run`` section."""

from __future__ import annotations

import re
from pathlib import Path

from .model import OptionDoc, RunEntry


KEY = re.compile(r"([a-z0-9][a-z0-9_]*):(.*)$")  # option names may start with a digit (2rm_path)
# An item of the run section, active or commented out ("  # - a.stage:"), with its comment
RUN_ENTRY = re.compile(r"^\s*(?:#\s*)?-\s*([a-z][a-z0-9_.]*)\s*:?\s*(?:#.*)?$")


def split_line(line: str) -> tuple[int, str]:
    """The indentation of a line and its content, without the comment marker of a
    commented-out option: "  #   key: value" is a key at indentation 4.
    Description lines ("## ...") are returned unchanged."""
    content = line.lstrip(" ")
    indent = len(line) - len(content)
    if content.startswith("#") and not content.startswith("##"):
        rest = content[1:]
        spaces = len(rest) - len(rest.lstrip(" "))
        return indent + max(spaces - 1, 0), rest.lstrip(" ")
    return indent, content


def values_continuation(line: str) -> str | None:
    """The text of a line that continues the possible values of the option
    above it, when they do not fit on the line of the option: a comment whose text
    starts with another "#", usually placed under the "#" of the possible values.
    None for the other lines."""
    content = line.strip()
    if not content.startswith("#") or content.startswith("##"):
        return None
    rest = content[1:].lstrip()
    if not rest.startswith("#") or rest.startswith("##"):
        return None
    return rest[1:].strip()


def is_description(line: str) -> bool:
    """Whether a line is a comment that describes the options below it, and not a
    commented-out option or list item, a line of possible values, or a "# Title #"
    banner."""
    content = line.strip()
    if not content.startswith("#") or content.endswith("#"):
        return False
    if values_continuation(line) is not None:
        return False
    _, content = split_line(line)
    return KEY.match(content) is None and not content.startswith("- ")


def description_above(lines: list[str], i: int, start: int, indent: int) -> list[str]:
    """The comment lines right above the option of line i. An option that
    directly follows other options of the same indentation, without blank line,
    belongs to their group and gets the comment written above the group."""
    j = i - 1
    while j > start and not is_description(lines[j]):
        if values_continuation(lines[j]) is not None:  # possible values of the option above
            j -= 1
            continue
        line_indent, content = split_line(lines[j])
        if not lines[j].strip() or line_indent != indent or KEY.match(content) is None:
            return []
        j -= 1

    comments = []
    while j > start and is_description(lines[j]):
        comments.insert(0, lines[j].strip().lstrip("#").strip())
        j -= 1
    return comments


def read_option_docs(path: Path) -> tuple[dict[str, OptionDoc], set[str]]:
    """Reads the options of the config block, active or commented out, with the
    comment lines right above them (or above their group) as description. Also
    returns the names of the blocks that only group other options (like "cutter")."""
    if not path.exists():
        return {}, set()
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("config:")), None)
    if start is None:
        return {}, set()

    docs, blocks = {}, set()
    parents = []  # (indentation, key) of the enclosing blocks
    list_indent = None  # indentation of a list whose items are skipped
    values_owner = None  # option whose possible values can continue on the next line

    for i in range(start + 1, len(lines)):
        if lines[i][:1].isalpha():  # next top-level key
            break
        more_values = values_continuation(lines[i])
        if more_values is not None:
            if values_owner is not None and more_values:
                doc = docs[values_owner]
                doc.values = f"{doc.values} {more_values}" if doc.values else more_values
            continue
        values_owner = None
        indent, content = split_line(lines[i])
        if content.startswith("- "):
            list_indent = indent
            continue
        match = KEY.match(content)
        if match is None:
            continue
        if list_indent is not None:
            if indent > list_indent:
                continue
            list_indent = None

        while parents and parents[-1][0] >= indent:
            parents.pop()
        if parents:
            blocks.add(".".join(key for _, key in parents))
        name = ".".join([key for _, key in parents] + [match.group(1)])
        parents.append((indent, match.group(1)))
        if name in docs:
            continue

        comments = description_above(lines, i, start, indent)
        values = match.group(2).partition("#")[2]
        docs[name] = OptionDoc(" ".join(comments), values.strip() or None)
        values_owner = name

    return docs, blocks


def read_run_entries(path: Path) -> list[RunEntry]:
    """Reads the stages listed in the run section, active or commented out."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("run:")), None)
    if start is None:
        return []

    entries = []
    for i in range(start + 1, len(lines)):
        if lines[i][:1].isalpha():  # next top-level key
            break
        match = RUN_ENTRY.match(lines[i])
        if match is not None:
            entries.append(RunEntry(match.group(1), i + 1))
    return entries
