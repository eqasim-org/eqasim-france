"""What the generator knows about the stages, the utility modules, the options and the
output files."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Dependency:
    """A stage that a stage uses (context.stage in configure), under the name alias when
    one is given; conditional when it is used under conditions only."""

    stage: str
    conditional: bool
    alias: str | None = None


@dataclass
class Option:
    """An option that a stage reads (context.config in configure): its default value
    (Python source), whether it is read under conditions only, and whether it is
    volatile (changing it does not invalidate the cached results)."""

    name: str
    default: str | None  # Python source of the default value, None if there is none
    conditional: bool
    volatile: bool


@dataclass
class Stage:
    """A stage of the pipeline (a module that defines execute): its docstring, and what
    its configure function declares."""

    name: str
    path: str  # of its file, relative to the repository
    doc: str | None
    writes_output: bool  # reads the output_path option when it runs
    dependencies: dict[str, Dependency] = field(default_factory=dict)
    options: dict[str, Option] = field(default_factory=dict)
    includes: list[str] = field(default_factory=list)  # modules whose configure is called
    dynamic: list[str] = field(default_factory=list)  # calls with a computed name
    # Calls whose name is built from a template: (regular expression, alias, call),
    # turned into dependencies by resolve_patterns once all the stages are known
    patterns: list[tuple[str, str | None, str]] = field(default_factory=list)

    @property
    def summary(self) -> str:
        """First paragraph of the docstring, on one line."""
        if not self.doc:
            return ""
        return " ".join(self.doc.strip().split("\n\n")[0].split())


@dataclass
class Utility(Stage):
    """A module of the folders of stages that is not a stage (it has no execute
    function): it provides functions or data to the modules that import it."""

    importers: list[str] = field(default_factory=list)  # modules that import it


@dataclass
class OptionDoc:
    """The description of an option in config_full.yml: the comment lines above it, and
    the comment at the end of its line (possible values)."""

    description: str
    values: str | None  # trailing comment, usually the possible values


@dataclass
class RunEntry:
    """A stage listed in the run section of config_full.yml, also when it is commented
    out, with its line."""

    stage: str
    line: int


@dataclass
class ColumnDoc:
    """The description of a column, written once in outputs.yml and used in
    every file that has the column."""

    key: str  # in the columns section of outputs.yml
    name: str | None  # None for the columns whose names are given by an option
    option: str  # the option that gives the names of the columns, "" for the others
    label: str  # shown instead of the name, for the columns of an option
    files: list[str]  # ids of the files where it applies; empty: every file without a more specific one
    type: str  # one of COLUMN_TYPES
    description: str


@dataclass
class Row:
    """A column of an output file: one row of the table that lists the columns of the
    file on its documentation page, not a row of the data. It pairs the column as the
    code writes it (col) with its description in outputs.yml (doc)."""

    name: str
    doc: ColumnDoc | None = None
    col: object = None  # column_tracer.Col, when the column is read from the code
    files: list[str] = field(default_factory=list)  # names of the files that have the column


@dataclass
class Surveys:
    """The values of SURVEY_OPTION, and the stages that the stage writing a file uses
    for some of them only, with these values (the others are used for all of them)."""

    values: tuple = ()
    stages: dict = field(default_factory=dict)  # stage -> frozenset of values
    states: dict = field(default_factory=dict)  # id of a column state -> values for which it exists (Lineage.exists)


@dataclass
class OutputFile:
    """A file, or a table written in several formats, that a stage writes to
    output_path: its description in outputs.yml, and what the code writes (writes, rows,
    extras)."""

    id: str
    names: list[str]  # without output_prefix; the names of the tables are replaced by their files (attach_traces)
    stage: str  # stage that writes the file
    summary: str
    title: str = ""  # the names are used when it is empty
    when: str = ""
    path: str = ""
    description: str = ""
    columns_title: str = ""
    columns: list[str] = field(default_factory=list)  # names of the columns that the code does not give
    writes: dict = field(default_factory=dict)  # file name -> what the code writes (column_tracer.Write)
    rows: list[Row] = field(default_factory=list)
    extras: list = field(default_factory=list)  # column_tracer.Extra: columns that the code does not name
    surveys: Surveys = field(default_factory=Surveys)

    @property
    def texts(self) -> list[str]:
        """The texts of the description of the file, in which the names of stages are
        checked."""
        return [self.summary, self.when, self.path, self.description]

    @property
    def traced(self) -> bool:
        """Whether the columns of the file are read from the code."""
        return any(row.col is not None for row in self.rows) or bool(self.extras)


@dataclass
class OutputGroup:
    """A group of output files, described on one page."""

    id: str
    title: str
    description: str
    files: list[OutputFile]
