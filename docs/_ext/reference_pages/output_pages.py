"""The pages of the output files: the overview page and one page per group of files."""

from __future__ import annotations

import re
from pathlib import Path

import column_tracer
from column_tracer import unique

from .lineage import Lineage, lineage_text, survey_mark
from .markup import (
    cell, dynamic_text, file_ref, file_title, label, link_names, one_line, option_ref, source_link, stage_ref,
)
from .model import OutputGroup, Stage, Surveys
from .outputs import stem
from .settings import FILE_FORMATS, HEADER, SURVEY_DEFAULT, SURVEY_OPTION
from .texts import read_text


def outputs_index_page(introduction: str, groups: list[OutputGroup], stages: dict[str, Stage], options: set[str]) -> str:
    """The overview page of the output files: the introduction of outputs.yml, then one
    table per group, which lists its files, their content and the stage that writes
    them."""
    files = [file for group in groups for file in group.files]
    text = HEADER + "(reference-outputs)=\n# Output files\n\n"
    text += link_names(introduction, stages, options) + "\n\n"
    text += (
        f"The tables below list the files written by {len({file.stage for file in files})} stages. "
        "The links lead to the description of each file, in the page of its group.\n\n"
        # Hidden: the groups are listed below, with their files
        "```{toctree}\n:hidden:\n\n" + "\n".join(f"{group.id}.md" for group in groups) + "\n```\n"
    )
    for group in groups:
        # Not a heading, which would repeat the page of the group in the navigation
        text += (
            f"\n**{{ref}}`{label('outputs', group.id)}`**\n\n"
            "| Files | Content | Written by |\n"
            "|---|---|---|\n"
        )
        for file in group.files:
            text += f"| {file_ref(file)} | {cell(file.summary)} | {stage_ref(file.stage, stages)} |\n"
    return text


def files_text(names: list[str]) -> str:
    """The names of files without their formats, those of the same table written once:
    activities.csv and activities.gpkg give activities."""
    return ", ".join(unique(stem(name) for name in names))


def describe_write(name: str, write, stages: dict[str, Stage], options: set[str]) -> str:
    """Format of a file and conditions under which it is written, as read from the code."""
    text = FILE_FORMATS.get(Path(name).suffix, "File")
    if write.separator:
        text += f" separated by `{write.separator}`"
    if write.source:
        cache = re.fullmatch(r"<cache of ([a-z0-9_.]+)>/(.*)", write.source)
        text = f"Copy of `{cache.group(2)}` from the cache of `{cache.group(1)}`" if cache else f"Copy of `{write.source}`"
    if write.path != f"<output_path>/<output_prefix>{name}":
        text += f", at `{write.path}`"
    if write.conds:
        text += ", written when " + " and ".join(cond.render() for cond in write.conds)
    return link_names(text, stages, options)


def row_mark(conds, surveys: Surveys) -> str:
    """The mark of a row of a table whose column is only present under conditions that
    some surveys exclude."""
    shown = frozenset(value for value in surveys.values if column_tracer.holds(conds, SURVEY_OPTION, value) is not False)
    return survey_mark(shown, surveys.values, "eqasim-hts-row")


def survey_select(values: tuple) -> str:
    """The list of the surveys, which docs/_static/hts.js fills."""
    default = SURVEY_DEFAULT if SURVEY_DEFAULT in values else values[0]
    return (
        f"\nThe columns and their lineages are those of the household travel survey chosen here "
        f"(option {option_ref(SURVEY_OPTION)}):\n\n"
        f'<div class="eqasim-hts-select" data-option="{SURVEY_OPTION}" '
        f'data-values="{" ".join(values)}" data-default="{default}"></div>\n'
    )


def outputs_page(group: OutputGroup, stages: dict[str, Stage], options: set[str], index: dict) -> str:
    """The page of a group of output files: for each file, its names, the stage that
    writes it, its formats and conditions, and the table of its columns, with their
    types, descriptions and lineages."""
    def link(text: str) -> str:
        return link_names(text, stages, options)

    text = HEADER + f"({label('outputs', group.id)})=\n# {group.title}\n\n"
    if group.description:
        text += link(group.description) + "\n"
    if any(file.traced for file in group.files):
        text += "\n" + read_text("outputs_note.md")
    start = len(text)  # the list of the surveys is added there when the page depends on them

    for file in group.files:
        text += f"\n({label('output', file.id)})=\n## {file_title(file)}\n\n{link(file.summary)}\n\n"

        # A field list, as in the pages of the stages
        if file.title:
            text += ":Files: " + ", ".join(f"`{name}`" for name in file.names) + "\n"
        text += f":Written by: {stage_ref(file.stage, stages)}\n"
        for name in file.names:
            if name in file.writes:  # read from the code
                write = file.writes[name]
                where = source_link(file.stage, [write.line], stages)
                text += f":`{name}`: {describe_write(name, write, stages, options)} ({where})\n"
        if file.when:
            text += f":Written when: {link(file.when)}\n"
        if file.path:
            text += f":Path: {link(file.path)}\n"
        if file.description:
            text += "\n" + link(file.description) + "\n"
        if not file.rows and not file.extras:
            continue

        # A list table, whose cells can hold several paragraphs
        text += f"\n```{{list-table}}\n:header-rows: 1\n\n* - {file.columns_title or 'Column'}\n  - Type\n  - Description\n"
        traced_names = [name for name in file.names if name in file.writes and file.writes[name].table is not None]
        for row in file.rows:
            doc, col = row.doc, row.col
            if col is not None and col.dyn is not None:  # names given by the configuration
                name = one_line(doc.label) if doc is not None else "One column for " + dynamic_text(row.name)
            else:
                name = f"`{row.name}`"
            description = one_line(link(doc.description)) if doc is not None else "*Not described yet.*"
            if col is not None:
                name += row_mark(col.conds, file.surveys)
            text += f"* - {name}\n  - {doc.type if doc is not None else ''}\n  - {description}\n"
            if col is not None and col.conds:
                text += "\n    *Present when:* " + link(" and ".join(cond.render() for cond in col.conds)) + ".\n"
            if traced_names and len(row.files) < len(traced_names):
                text += "\n    *Only in:* " + ", ".join(f"`{name}`" for name in row.files) + ".\n"
            if col is not None:
                text += lineage_text(Lineage(stages, options, tuple(col.conds), file.surveys).write(col.heads))
            elif file.traced:
                text += "\n    *In the code:* among the columns that the code does not name (see below).\n"
            if doc is not None:
                others = [(other, names) for other, names in index.get(doc.key, []) if other is not file]
                if others:
                    links = ", ".join(f"{{ref}}`{files_text(names)} <{label('output', other.id)}>`" for other, names in others)
                    text += f"\n    *Also in:* {links}.\n"
        for extra in file.extras:
            when = (" *Present when:* " + link(" and ".join(c.render() for c in extra.conds)) + ".") if extra.conds else ""
            mark = row_mark(extra.conds, file.surveys)
            text += f"* - *Other columns*{mark}\n  - \n  - {extra.text[0].upper()}{extra.text[1:]}: the code does not name them.{when}\n"
        text += "```\n"
    values = next((file.surveys.values for file in group.files if file.surveys.values), ())
    if 'class="eqasim-hts' in text[start:]:
        text = text[:start] + survey_select(values) + text[start:]
    return text
