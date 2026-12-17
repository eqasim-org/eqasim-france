"""The consistency checks between the code, ``config_full.yml``, ``docs/_ext/outputs.yml``,
the introductions of the folders of stages (``docs/_ext/texts/stages/``) and the pages of
the documentation."""

from __future__ import annotations

import re
from pathlib import Path

from column_tracer import module_path

from .config_file import read_run_entries
from .model import ColumnDoc, OutputGroup, Stage
from .pipeline import UTILITIES, code_names
from .settings import COLUMN_TYPES, OPTIONS_FILE, OUTPUTS_NAME, STAGE_ROOTS, TEXTS_NAME
from .texts import root_description


ROOTS_PATTERN = "|".join(STAGE_ROOTS)
MENTION_PATTERNS = [
    # in a code span, or as an item of a YAML run list
    re.compile(rf"`((?:{ROOTS_PATTERN})\.[a-z0-9_.]*[a-z0-9_])`"),
    re.compile(rf"^\s*#?\s*-\s+((?:{ROOTS_PATTERN})\.[a-z0-9_.]*[a-z0-9_])\s*:?\s*(?:#.*)?$"),
]


def mentions(text: str) -> list[tuple[str, int]]:
    """The stage names mentioned in a text, with their line numbers."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        for pattern in MENTION_PATTERNS:
            found += [(name, number) for name in pattern.findall(line)]
    return found


def known_name(repository: Path, name: str, options: set[str]) -> bool:
    """Whether a dotted name is a module or a folder of the repository, an object
    of a module (like data.hts.hts.check) or an option (like noise.compute)."""
    if name in options or module_path(repository, name) is not None:
        return True
    if (repository / name.replace(".", "/")).is_dir():
        return True
    module = name.rsplit(".", 1)[0]
    return "." in name and (repository / module.replace(".", "/")).with_suffix(".py").exists()


def unknown_mentions(repository: Path, text: str, options: set[str]) -> list[tuple[str, int]]:
    """The stage names mentioned in a text that are not known names (known_name), with
    their line numbers."""
    return [(name, number) for name, number in mentions(text) if not known_name(repository, name, options)]


def check(
    repository: Path, docs: Path, output: Path, stages, users, options, options_docs, blocks, run_entries
) -> list[str]:
    """The inconsistencies between the code, config_full.yml and the documentation:
    options that are not described or not declared, folders of stages without
    introduction, stages and utility modules without docstring, dependencies on unknown
    stages, unknown stage names (in the introductions of the folders, the docstrings,
    the run sections of the config*.yml files and the pages), stages that write to
    output_path but are not in the run section, stages that no stage uses and that are
    not run, and __init__.py files in the folders of stages."""
    problems = []

    problems += [f"option '{o}' has no description in {OPTIONS_FILE}" for o in sorted(options - set(options_docs))]
    problems += [
        f"option '{o}' of {OPTIONS_FILE} is not declared by any stage"
        for o in sorted(set(options_docs) - blocks - options)
    ]

    for root in STAGE_ROOTS:
        description = root_description(root)
        if description is None:
            problems.append(f"folder '{root}' has no description in {TEXTS_NAME}/stages/{root}.md")
        for name, _ in unknown_mentions(repository, description or "", options):
            problems.append(f"the description of the folder '{root}' mentions an unknown stage '{name}'")

    listed = {entry.stage for entry in run_entries}
    for stage in stages.values():
        if not stage.doc:
            problems.append(f"stage '{stage.name}' has no docstring")
        for name, _ in unknown_mentions(repository, stage.doc or "", options):
            problems.append(f"{stage.path}: the docstring mentions an unknown stage '{name}'")
        problems += [f"stage '{stage.name}' depends on unknown stage '{d}'" for d in stage.dependencies if d not in stages]
        if stage.writes_output and stage.name not in listed:
            problems.append(f"stage '{stage.name}' writes to output_path but is not listed in the run section of {OPTIONS_FILE}")
        if not stage.writes_output and stage.name not in listed and not users.get(stage.name):
            problems.append(f"stage '{stage.name}' is not used by any stage nor listed in {OPTIONS_FILE} (maybe a computed name)")

    for utility in UTILITIES.values():
        if not utility.doc:
            problems.append(f"utility module '{utility.name}' has no docstring")
        for name, _ in unknown_mentions(repository, utility.doc or "", options):
            problems.append(f"{utility.path}: the docstring mentions an unknown stage '{name}'")

    for root in STAGE_ROOTS:  # the folders of stages are namespace packages (see the docstring of reference_generator.py)
        for path in sorted((repository / root).rglob("__init__.py")):
            problems.append(f"{path.relative_to(repository).as_posix()}: __init__.py files are not handled by the generator")

    for path in sorted(repository.glob("config*.yml")):
        for entry in read_run_entries(path):
            if entry.stage not in stages:
                problems.append(f"{path.name}:{entry.line}: unknown stage '{entry.stage}' in the run section")

    for path in sorted(docs.rglob("*")):
        if path.suffix not in (".md", ".rst") or path.is_relative_to(output) or "_build" in path.parts:
            continue
        # The generated pages, and the files of the generator: of its texts, only the
        # introductions of the folders of stages are checked (above)
        if path.is_relative_to(docs / "references") or path.is_relative_to(docs / "_ext"):
            continue
        for name, number in unknown_mentions(repository, path.read_text(encoding="utf-8"), options):
            problems.append(f"{path.relative_to(docs).as_posix()}:{number}: unknown stage '{name}'")

    return problems


def check_outputs(
    repository: Path, docs: dict[str, ColumnDoc], groups: list[OutputGroup], stages: dict[str, Stage], options: set[str]
) -> list[str]:
    """Checks the description of the output files against the code: stages that write
    to output_path without described files, descriptions of columns with an unknown
    type or file or that no file uses, identifiers of files used twice, 'when' given
    although the code gives the conditions, files written by an unknown stage, file
    names missing from the docstring of their stage, unknown stage names (in the
    descriptions of the groups, files and columns), and columns that the code does not
    name nor even mention."""
    problems = []

    described = {file.stage for group in groups for file in group.files}
    problems += [
        f"stage '{stage.name}' writes to output_path but its files are not described in {OUTPUTS_NAME}"
        for stage in stages.values()
        if stage.writes_output and stage.name not in described
    ]

    def unknown_names(text: str) -> list[str]:
        return [name for name, _ in unknown_mentions(repository, text, options)]

    # The descriptions of the columns
    files = {file.id: file for group in groups for file in group.files}
    used = {row.doc.key for file in files.values() for row in file.rows if row.doc is not None}
    for doc in docs.values():
        where = f"{OUTPUTS_NAME}: column '{doc.key}'"
        if doc.type not in COLUMN_TYPES:
            problems.append(f"{where}: unknown type '{doc.type}'")
        problems += [f"{where}: unknown file '{identifier}' in files" for identifier in doc.files if identifier not in files]
        problems += [f"{where} mentions an unknown stage '{name}'" for name in unknown_names(doc.description)]
        if doc.key not in used:
            problems.append(f"{where} is not used by any file")

    identifiers = set()
    for group in groups:
        problems += [
            f"{OUTPUTS_NAME}: the description of the group '{group.id}' mentions an unknown stage '{name}'"
            for name in unknown_names(group.description)
        ]
        for file in group.files:
            where = f"{OUTPUTS_NAME}: file '{file.id}'"
            if file.id in identifiers:
                problems.append(f"{where}: this identifier is used twice")
            identifiers.add(file.id)
            if file.writes and file.when:
                problems.append(f"{where}: 'when' is not used, the conditions are read from the code")

            stage = stages.get(file.stage)
            if stage is None:
                problems.append(f"{where} is written by an unknown stage '{file.stage}'")
            else:
                problems += [
                    f"{where}: '{name}' is not mentioned in the docstring of '{file.stage}'"
                    for name in file.names
                    if name not in (stage.doc or "")
                ]

            texts = "\n".join(file.texts)
            problems += [f"{where} mentions an unknown stage '{name}'" for name in unknown_names(texts)]

            # The columns that are not read from the code must at least be named in the
            # code of the stage, or of the stages the columns of the file come from
            modules = {file.stage} | {
                step.module for row in file.rows if row.col is not None for step in row.col.steps if step.module
            } | {
                write.table.rest.module for write in file.writes.values() if write.table is not None and write.table.rest
            }
            paths = {module_path(repository, name) for name in modules}
            paths.discard(None)
            for row in file.rows:
                if row.col is None and not any(row.name in code_names(path) for path in paths):
                    problems.append(
                        f"{where}: column '{row.name}' is not found in the code of '{file.stage}', "
                        "nor in that of the stages its columns come from"
                    )
    return problems
