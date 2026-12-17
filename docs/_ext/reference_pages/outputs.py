"""The output files: their descriptions in ``docs/_ext/outputs.yml``, paired with what the
code writes, as column_tracer reads it (files, formats, columns, surveys)."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import column_tracer
from column_tracer import unique

from .markup import label
from .model import ColumnDoc, OutputFile, OutputGroup, Row, Stage, Surveys
from .settings import OUTPUTS_NAME, SURVEY_OPTION


def read_fields(item, where: str, required: tuple, optional: tuple) -> dict:
    """The values of the keys of an item of the outputs file, texts being
    stripped and missing optional keys set to "". Fails on a missing or unknown
    key, so that a misspelled key is not silently ignored."""
    if not isinstance(item, dict):
        raise ValueError(f"{OUTPUTS_NAME}: {where} must be a mapping")
    missing = [key for key in required if key not in item]
    unknown = [key for key in item if key not in required + optional]
    if missing or unknown:
        details = [f"missing {missing}"] * bool(missing) + [f"unknown {unknown}"] * bool(unknown)
        raise ValueError(f"{OUTPUTS_NAME}: keys of {where}: {', '.join(details)}")
    values = {key: item.get(key, "") for key in required + optional}
    return {key: value.strip() if isinstance(value, str) else value for key, value in values.items()}


def read_output_file(item) -> OutputFile:
    """An output file of outputs.yml (an item of the files of a group)."""
    where = f"file '{item.get('id')}'" if isinstance(item, dict) else "a file"
    values = read_fields(
        item, where, ("id", "names", "stage", "summary"),
        ("title", "when", "path", "description", "columns_title", "columns"),
    )
    values["names"] = [str(name) for name in values["names"]]
    values["columns"] = [str(name) for name in values["columns"] or []]
    return OutputFile(**values)


def read_column_doc(key, item) -> ColumnDoc:
    """The description of a column in outputs.yml (an item of the columns section)."""
    key = str(key)
    values = read_fields(item, f"column '{key}'", ("type", "description"), ("name", "files", "option", "label"))
    name = None if values["option"] else str(values["name"] or key)
    files = values["files"] or []
    return ColumnDoc(
        key, name, values["option"], values["label"] or key, [str(f) for f in files], values["type"], values["description"]
    )


def read_outputs(path: Path) -> tuple[str, dict[str, ColumnDoc], list[OutputGroup]]:
    """Reads the description of the output files: the introduction of the overview
    page, the descriptions of the columns and the groups of files."""
    if not path.exists():
        return "", {}, []
    try:
        import yaml  # PyYAML, a dependency of myst-parser (and of synpp)
    except ImportError as error:
        raise RuntimeError(f"PyYAML is needed to read {OUTPUTS_NAME}") from error

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data = read_fields(data, "the file", ("columns", "groups"), ("introduction",))
    docs = {str(key): read_column_doc(key, item) for key, item in data["columns"].items()}
    groups = []
    for group in data["groups"]:
        where = f"group '{group.get('id')}'" if isinstance(group, dict) else "a group"
        values = read_fields(group, where, ("id", "title", "files"), ("description",))
        values["files"] = [read_output_file(item) for item in values["files"]]
        groups.append(OutputGroup(**values))
    return data["introduction"], docs, groups


def stem(name: str) -> str:
    """The name of a file without its format: activities.csv gives activities."""
    return name.rpartition(".")[0] or name


def expand_names(names: list[str], tables: dict) -> list[str]:
    """Replaces the names of tables by the files in which the code writes them, in
    every format and in the order of the code: persons gives persons.csv and
    persons.parquet. The other names are kept."""
    result = []
    for name in names:
        files = [file for file in tables if stem(file) == name and file != name]
        result += [file for file in files or [name] if file not in result]
    return result


def attach_traces(repository: Path, groups: list[OutputGroup], stages: dict[str, Stage]) -> list[str]:
    """Reads from the code the files written by the stages of the description, and
    attaches them to the files of the description: the names of tables are replaced
    by their files. A table written by the code that is not described is added to
    the group of the other files of its stage. Also gives each file the stages that
    its stage uses for some values of SURVEY_OPTION only (survey_stages). Returns the
    differences between the code and the description, and what the tracer could not
    follow."""
    problems = []
    tracer = column_tracer.Tracer(repository)
    for stage in unique(file.stage for group in groups for file in group.files):
        try:
            # The files written to the cache directory of a stage are not outputs
            writes = {write.name: write for write in tracer.writes(stage) if not write.path.startswith("<cache")}
        except Exception as error:  # the files of the stage are then described from the YAML alone
            problems.append(f"the code of '{stage}' could not be followed: {type(error).__name__}: {error}")
            continue
        tables = {name: write for name, write in writes.items() if write.table is not None}
        files = [(group, file) for group in groups for file in group.files if file.stage == stage]
        described = set()
        for _, file in files:
            problems += [
                f"{OUTPUTS_NAME}: file '{file.id}': '{name}' is a table written by the code of '{stage}', "
                f"give it as '{stem(name)}' so that its formats are read from the code"
                for name in file.names if name in tables
            ]
            file.names = expand_names(file.names, tables)
            file.writes = {name: writes[name] for name in file.names if name in writes}
            described.update(file.names)
        if tables:  # the stage writes tables: its files are those of the code
            for _, file in files:
                problems += [
                    f"{OUTPUTS_NAME}: file '{file.id}': '{name}' is not written by the code of '{stage}'"
                    for name in file.names if name not in writes
                ]
        undescribed = defaultdict(list)  # name of the table -> its files
        for name in tables:
            if name not in described:
                undescribed[stem(name)].append(name)
        for table, names in undescribed.items():
            problems.append(
                f"table '{table}' ({', '.join(names)}), written by '{stage}' (line {tables[names[0]].line}), "
                f"is not described in {OUTPUTS_NAME}"
            )
            group = files[0][0]
            identifier = label("undescribed", table)  # the prefix keeps it apart from the ids of the YAML
            file = OutputFile(identifier, names, stage, "*Not described yet.*", writes={name: tables[name] for name in names})
            group.files.append(file)
    try:
        values = tuple(option_values(tracer, SURVEY_OPTION))
        surveys = {}  # stage -> Surveys
        for group in groups:
            for file in group.files:
                if file.stage not in surveys:
                    surveys[file.stage] = survey_stages(tracer, stages, file.stage, values)
                file.surveys = surveys[file.stage]
    except Exception as error:  # the pages then show all the surveys
        problems.append(f"the stages used by each value of '{SURVEY_OPTION}' could not be found: {type(error).__name__}: {error}")
    problems += [f"reading the columns from the code: {note}" for note in tracer.notes]
    return problems


def option_values(tracer, option: str) -> list:
    """The values of an option that choose between stages (context.stage under
    `if context.config(option) == value`), in the order of the code."""
    values = []
    for aliases in list(tracer.aliases.values()):
        for alternatives in aliases.values():
            for conds, _ in alternatives:
                for cond in conds:
                    if cond.kind == "eq" and cond.option == option and not cond.negated and cond.value not in values:
                        values.append(cond.value)
    return values


def used_stages(tracer, stages: dict[str, Stage], start: str, option: str, value) -> set[str]:
    """The stages that a stage uses, directly or not, when an option has a value: those
    that its configure declares under conditions that can hold, and so on."""
    used, pending = set(), [start]
    while pending:
        name = pending.pop()
        if name in used:
            continue
        used.add(name)
        if name not in tracer.aliases:
            try:
                tracer.read_aliases(name)
            except Exception:  # the dependencies of the stage are then all kept
                tracer.aliases[name] = {}
        declared = [(conds, target) for alternatives in tracer.aliases[name].values() for conds, target in alternatives]
        targets = {target for _, target in declared}
        if name in stages:  # the dependencies that the tracer did not see in configure
            declared += [((), dependency) for dependency in stages[name].dependencies if dependency not in targets]
        pending += [target for conds, target in declared if column_tracer.holds(conds, option, value) is not False]
    return used


def survey_stages(tracer, stages: dict[str, Stage], writer: str, values: tuple) -> Surveys:
    """The stages that a stage uses for some values of SURVEY_OPTION only, with these
    values. A stage used through several paths, of which one does not depend on the
    option (analysis.reference.income uses data.hts.egt.cleaned whatever the survey),
    is used for all of them."""
    used = {value: used_stages(tracer, stages, writer, SURVEY_OPTION, value) for value in values}
    restricted = {}
    for name in set().union(*used.values()) if values else ():
        these = frozenset(value for value in values if name in used[value])
        if len(these) < len(values):
            restricted[name] = these
    return Surveys(values, restricted)


def resolve(docs: dict[str, ColumnDoc], file: OutputFile, name: str, option: str) -> list[ColumnDoc]:
    """The descriptions of a column of a file: the one written for this file, otherwise
    the general one (more than one means that the description is ambiguous). option:
    the option that gives the names of the column, by which its description is then
    found instead of by its name; "" otherwise."""
    candidates = [doc for doc in docs.values() if (doc.option == option if option else doc.name == name)]
    specific = [doc for doc in candidates if file.id in doc.files]
    return specific or [doc for doc in candidates if not doc.files]


def build_rows(file: OutputFile, docs: dict[str, ColumnDoc]) -> list[str]:
    """Builds the columns of a file: those that the code writes, in its order, with
    the names of the files that have each of them, and those listed in the
    description when the code does not name all the columns; otherwise those listed
    in the description. Pairs each column with its description (resolve). Returns the
    differences between the code and the description."""
    problems = []
    where = f"{OUTPUTS_NAME}: file '{file.id}'"
    tables = [(name, file.writes[name].table) for name in file.names if name in file.writes and file.writes[name].table is not None]
    file.rows, file.extras = [], []

    if tables:
        order = column_tracer.column_order([table for _, table in tables])
        for name in order:
            holders = [(file_name, table.cols[name]) for file_name, table in tables if name in table.cols]
            file.rows.append(Row(name, None, holders[0][1], [file_name for file_name, _ in holders]))
        file.extras = column_tracer.merge_extras([extra for _, table in tables for extra in table.extras])
        unnamed = any(table.open for _, table in tables)  # some columns are not named by the code
        for name in file.columns:  # columns that the code does not name
            if name in order:
                problems.append(f"{where}: column '{name}' is listed but the code gives it")
            elif unnamed:
                file.rows.append(Row(name, files=[file_name for file_name, _ in tables]))
            else:
                problems.append(f"{where}: column '{name}' is listed but is not written by the code")
    else:
        file.rows = [Row(name, files=list(file.names)) for name in file.columns]

    for row in file.rows:
        option = row.col.dyn.option if row.col is not None and row.col.dyn is not None else ""
        found = resolve(docs, file, row.name, option)
        if len(found) > 1:
            problems.append(f"{where}: column '{row.name}' has several descriptions: {', '.join(d.key for d in found)}")
        row.doc = found[0] if found else None
        if row.doc is None:
            problems.append(f"{where}: column '{row.name}' is not described")
    return problems


def column_index(groups: list[OutputGroup]) -> dict[str, list[tuple[OutputFile, list[str]]]]:
    """For each description of a column, the files that have the column. A file is given
    once, even when several of its columns share the description (columns of an option)."""
    index = defaultdict(list)
    for group in groups:
        for file in group.files:
            for row in file.rows:
                if row.doc is None:
                    continue
                entries = index[row.doc.key]
                entry = next((names for other, names in entries if other is file), None)
                if entry is None:
                    entries.append((file, list(row.files)))
                else:
                    entry += [name for name in row.files if name not in entry]
    return index
