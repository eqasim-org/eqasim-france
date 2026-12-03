"""Links to the reference of the stages, options, modules and files, and Markdown
formatting."""

from __future__ import annotations

import re

from .model import OutputFile, Stage
from .pipeline import UTILITIES
from .settings import SOURCE_URL


def label(kind: str, name: str) -> str:
    """The label of a target of the pages: kind-name, the name in lowercase, its other
    characters replaced by -."""
    return kind + "-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def stage_ref(name: str, stages: dict[str, Stage], missing: str = " (not found)") -> str:
    """Link to the reference of a stage, or of a utility module; otherwise the name as
    code, followed by missing."""
    if name in stages:
        return f"{{ref}}`{name} <{label('stage', name)}>`"
    if name in UTILITIES:
        return f"{{ref}}`{name} <{label('module', name)}>`"
    return f"`{name}`{missing}"


def utility_of(name: str) -> str | None:
    """The utility module that a name refers to: the module itself, or the module of an
    object (data.hts.hts for data.hts.hts.fix_trip_times)."""
    if name in UTILITIES:
        return name
    module = name.rsplit(".", 1)[0]
    return module if "." in name and module in UTILITIES else None


def option_ref(name: str) -> str:
    """Link to the reference of an option."""
    return f"{{ref}}`{name} <{label('option', name)}>`"


def one_line(text: str) -> str:
    """The text on one line, its spaces and line breaks reduced to single spaces."""
    return " ".join(text.split())


def cell(text: str) -> str:
    """A text for a cell of a Markdown table: on one line, its | escaped."""
    return one_line(text).replace("|", "\\|")


# A code span, or a role with its content, such as {ref}`text <target>`: the first
# group is the role, if any, and the second one the text between the backticks. The
# names of roles are those that MyST accepts (mdit_py_plugins.myst_role), so that the
# content of a role such as {sub-ref} is not taken for a code span. A span delimited
# by several backticks (``a``) is not matched: its content is left as it is.
CODE_SPAN = re.compile(r"(?<!`)(\{[a-zA-Z0-9_\-+:]+\})?`([^`\n]+)`(?!`)")


def link_names(text: str, stages: dict[str, Stage], options: set[str]) -> str:
    """Turns the code spans holding the name of a stage, of an option, or of a utility
    module or one of its objects, into links to their reference."""

    def replace(match):
        role, name = match.groups()
        if role is not None:  # the content of a role (a link, a path...) is left as it is
            return match.group(0)
        if name in stages:
            return stage_ref(name, stages)
        if name in options:
            return option_ref(name)
        module = utility_of(name)
        if module is not None:
            return f"{{ref}}`{name} <{label('module', module)}>`"
        return match.group(0)

    return CODE_SPAN.sub(replace, text)


def file_title(file: OutputFile) -> str:
    """The title of the section of an output file: its title, otherwise its names."""
    return file.title or ", ".join(f"`{name}`" for name in file.names)


def file_ref(file: OutputFile) -> str:
    """Link to the section of an output file, shown as its title or its names."""
    return f"{{ref}}`{file.title or ', '.join(file.names)} <{label('output', file.id)}>`"


def link_stages(text: str, stages: dict[str, Stage]) -> str:
    """Turns the code spans holding the name of a stage or of a utility module into
    links to its reference. Unlike link_names, the options and the objects of the
    utility modules are not linked."""

    def replace(match):
        role, name = match.groups()
        if role is None and (name in stages or name in UTILITIES):
            return stage_ref(name, stages)
        return match.group(0)

    return CODE_SPAN.sub(replace, text)


def source_link(module: str, lines: list[int], stages: dict[str, Stage]) -> str:
    """Link to the lines of a module, shown as "l. 12" or "l. 12–15"."""
    lines = sorted(line for line in set(lines) if line)
    if not lines:
        return ""
    path = stages[module].path if module in stages else module.replace(".", "/") + ".py"
    if len(lines) == 1:
        return f"[l. {lines[0]}]({SOURCE_URL}{path}#L{lines[0]})"
    return f"[l. {lines[0]}–{lines[-1]}]({SOURCE_URL}{path}#L{lines[0]}-L{lines[-1]})"


def dynamic_text(name: str) -> str:
    """Text for column names given by the configuration: {option} or {option.key}."""
    option, _, key = name.strip("{}").partition(".")
    return f"the `{key}` of each item of `{option}`" if key else f"each value of `{option}`"
