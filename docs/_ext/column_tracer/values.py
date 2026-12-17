"""What the tracer knows about the values of the program: unknown values, tables and
their columns, the states of the columns (Version) and the steps that give them,
conditions on the configuration, the state of a call (Frame)."""

from __future__ import annotations

import ast
import copy
from dataclasses import dataclass, field
from functools import lru_cache


class Shared:
    """A value that copy.copy and copy.deepcopy give as it is, the same object: it is
    never changed, or it must stay the same wherever it is copied to."""

    __slots__ = ()  # so that the subclasses with __slots__ (Version) keep them

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self


class Unknown:
    """A value that the tracer does not know. `step` tells where the columns that
    are later taken from it come from (the stage that returns it, a file...)."""

    def __init__(self, step: "Step | None" = None):
        self.step = step

    def __repr__(self):
        return f"Unknown({self.step})"


class Derived(Unknown, Shared):
    """A value computed from columns that the tracer does not follow as a table (an
    array, a series, a number...), with the states of the columns it is computed
    from (sources) and of those that select its rows (filters: df[f]["a"].values),
    so that a column made from it can be followed back to them. `step`: where it
    comes from, for the value returned by a function that is not followed."""

    def __init__(self, sources: tuple, filters: tuple = (), step: "Step | None" = None):
        super().__init__(step)
        self.sources = sources
        self.filters = filters

    def __repr__(self):
        return f"Derived({', '.join(version.name for version in self.sources)})"


class Sentinel(Shared):
    """A special value, which stays the same object when it is copied."""

    def __init__(self, name: str):
        self.name = name

    def __repr__(self):
        return self.name


UNKNOWN = Unknown()
MISSING = Sentinel("MISSING")  # variable that is not defined
SPLICE = Sentinel("SPLICE")  # unknown items in a list of column names
CONTEXT = Sentinel("CONTEXT")  # the synpp context
PARALLEL = Sentinel("PARALLEL")  # the object returned by context.parallel(...)


@dataclass(frozen=True)
class Config:
    """The value of a configuration option."""

    option: str


@dataclass(frozen=True)
class Element:
    """An item of the list given by a configuration option (loop variable)."""

    option: str


@dataclass(frozen=True)
class Dyn:
    """Column names that are given by the configuration: the values of the option,
    or the values of a key of its items."""

    option: str
    key: str | None = None

    @property
    def name(self) -> str:
        """The name of these columns in a table: {option}, or {option.key} for the
        values of a key of the items."""
        return "{%s}" % (self.option if self.key is None else f"{self.option}.{self.key}")


@dataclass(frozen=True)
class Cond:
    """A condition on the configuration. kind: "set" (option is true), "eq" (option
    equals value), "in" (value is in the option), "item" (the key text of the item of
    a list option equals value), "expr" (a test that is not read as a condition on an
    option: text is its source code), "any" (alternative conditions: text is their
    Markdown, alternatives the tuples of conditions of which one holds) or "never"
    (never holds: NEVER)."""

    kind: str
    option: str = ""
    value: object = None
    negated: bool = False
    text: str = ""
    alternatives: tuple = field(default=(), compare=False)  # given by the text for the comparisons

    def negate(self) -> "Cond":
        """The opposite condition."""
        return Cond(self.kind, self.option, self.value, not self.negated, self.text, self.alternatives)

    def render(self) -> str:
        """Markdown text of the condition."""
        no = " not" if self.negated else ""
        if self.kind == "set":
            return f"`{self.option}` is{no} set"
        if self.kind == "eq":
            return f"`{self.option}` is{no} `{self.value}`"
        if self.kind == "in":
            return f"`{self.value}` is{no} in `{self.option}`"
        if self.kind == "item":
            return f"the `{self.text}` of the item of `{self.option}` is{no} `{self.value}`"
        if self.kind == "any":
            return f"not ({self.text})" if self.negated else self.text
        return f"not `{self.text}`" if self.negated else f"`{self.text}`"


@dataclass(frozen=True)
class Test:
    """The value of a test assigned to a variable (is_emp = survey["type"] == "EMP2019"):
    its conditions, its source code, and the states of the columns it reads (a mask
    such as f = df["TRANS"] == "2" selects rows according to TRANS)."""

    conds: tuple
    text: str
    sources: tuple = field(default=(), compare=False)


NEVER = (Cond("never"),)  # conditions of a test that is always false


@dataclass(frozen=True)
class Item:
    """An item added to a list under conditions."""

    value: object
    conds: tuple


@dataclass(frozen=True)
class Step(Shared):
    """Something that happens to a column. kind: "created" (computed, from nothing
    or from other columns, replacing its previous values if it had some),
    "modified" (computed from its previous values, or only some of its rows),
    "renamed" (detail: the previous name), "read" (from a file; detail: its path),
    "returned" (by a function of a package that is not followed; detail: its full
    name) or "from" (taken from the result of a stage, or of an operation, whose
    columns are not known)."""

    module: str
    line: int
    kind: str
    detail: tuple = ()


class Version(Shared):
    """A state of a column: the step that gives it (step: None for a column that the
    tracer could not follow), the states of the column before this step (previous:
    one per path of the code that leads to it, none when the step creates the
    column), the states of the other columns that the step takes the values from
    (sources) and of those that only select the rows it changes (filters), and the
    conditions on the configuration under which the step runs. When the step gives
    the same value to the selected rows (df.loc[df["TRANS"] == "2", "mode"] =
    "walk"), the columns that select them are its sources. The states are never
    changed nor copied: they are shared by all the tables that have the column, and
    form the graph that leads from a column back to the data it comes from. calls: the
    calls of functions that lead to the step from the execute function of its stage,
    as (module, line), the first one first (CALLS when the state is made)."""

    __slots__ = ("name", "step", "previous", "sources", "conds", "filters", "calls")

    def __init__(
        self, name: str, step: Step | None, previous: tuple = (), sources: tuple = (), conds: tuple = (), filters: tuple = ()
    ):
        self.name = name
        self.step = step
        self.previous = previous
        self.sources = sources
        self.conds = conds
        self.filters = filters
        self.calls = tuple(CALLS)

    def __repr__(self):
        return f"Version({self.name}, {self.step})"


# The calls of functions being followed in the stage being followed, as (module, line),
# the first one first: kept by the states made meanwhile (Version.calls)
CALLS: list = []


@lru_cache(maxsize=None)
def leaf(name: str, step: Step | None) -> Version:
    """The state of a column taken from a table whose columns are not all known (read
    from a file, result of a stage that is not followed...): the same object each
    time, so that the column is recognised wherever it is used."""
    version = Version(name, step)
    version.calls = ()  # made where it is first used, which says nothing of it
    return version


def ancestors(version: Version) -> set:
    """The ids of the states that lead to a state, through its previous states."""
    seen, pending = set(), list(version.previous)
    while pending:
        current = pending.pop()
        if id(current) not in seen:
            seen.add(id(current))
            pending.extend(current.previous)
    return seen


def prune(heads) -> tuple:
    """The last states of a column, without those that lead to another of them: when
    a column is modified in one branch of an if, the state before the modification
    is in the history of the modified one."""
    heads = unique(heads)
    if len(heads) < 2:
        return heads
    hidden = set().union(*(ancestors(head) for head in heads))
    return tuple(head for head in heads if id(head) not in hidden)


@dataclass
class Col:
    """A column of a table: its name, its last states (one per path of the code), the
    conditions under which it is present, and the option that gives its name, when the
    configuration gives it (dyn)."""

    name: str
    heads: tuple = ()  # Version: the last states of the column, one per path of the code
    conds: tuple = ()
    dyn: Dyn | None = None

    @property
    def steps(self) -> tuple:
        """The steps of the column (not those of its sources), from the first to the
        last, through all the paths of the code."""
        result, seen = [], set()
        pending = [(head, False) for head in reversed(self.heads)]
        while pending:  # depth first, a state after the states it comes from
            version, done = pending.pop()
            if done:
                if version.step is not None and version.step not in result:
                    result.append(version.step)
                continue
            if id(version) in seen:
                continue
            seen.add(id(version))
            pending.append((version, True))
            pending.extend((previous, False) for previous in reversed(version.previous))
        return tuple(result)


def new_col(name: str, step: Step, sources: tuple = (), conds: tuple = (), dyn: Dyn | None = None, filters: tuple = ()) -> Col:
    """A column created by a step, from the given source states."""
    return Col(name, (Version(name, step, (), sources, conds, filters),), conds, dyn)


def advance(col: Col, step: Step, sources: tuple = (), conds: tuple = (), filters: tuple = ()) -> None:
    """Adds a step after the last states of a column."""
    col.heads = (Version(col.name, step, col.heads, sources, conds, filters),)


def rename(col: Col, name: str, step: Step) -> None:
    """Renames a column: a "renamed" step after its last states."""
    previous = col.name
    col.name = name
    advance(col, Step(step.module, step.line, "renamed", (previous,)))


@dataclass
class Extra:
    """Columns that are not known: where they come from, under which conditions."""

    text: str
    conds: tuple = ()


@dataclass
class Table:
    """A table (pandas, geopandas or polars DataFrame, or series) as the list of its
    columns: those that are known, in their order (cols), those that are not known
    (extras, which rest tells where they come from), the columns moved to the index,
    and the name of the values of a series."""

    cols: dict = field(default_factory=dict)  # name -> Col, in the order of the table
    extras: list = field(default_factory=list)
    rest: Step | None = None  # origin of the columns that are not known, None if all are
    index: tuple = ()  # columns moved to the index
    series: str | None = None  # name of the values, for a series ("" if it has none)

    def copy(self) -> "Table":
        return copy.deepcopy(self)

    @property
    def open(self) -> bool:
        """Whether the table has columns that are not known."""
        return self.rest is not None


def index_values(table: Table):
    """The values of the index of a table, as a series of its column, UNKNOWN when the
    index is not a column that is followed."""
    if len(table.index) != 1:
        return UNKNOWN
    col = table.index[0]
    return Table({col.name: copy.deepcopy(col)}, series=col.name)


@dataclass
class Row(Table):
    """A row of a table, given by itertuples or iterrows: its columns are read by name
    (row.x, row["x"]), or by unpacking it, in their order, after the index if
    with_index (itertuples without index = False)."""

    with_index: bool = False

    def unpacked(self) -> tuple | None:
        """The values of the row, one per column (a series), None if its columns are
        not all known."""
        if self.open:
            return None
        values = [Table({col.name: copy.deepcopy(col)}, series=col.name) for col in self.cols.values()]
        return tuple([index_values(self)] + values if self.with_index else values)


@dataclass
class Function:
    """A function of the repository, or defined in the function being followed, which
    the tracer follows when it is called."""

    module: str
    node: ast.FunctionDef


@dataclass
class Module:
    """A module bound to a name by an import: its functions and its submodules are
    reached through its attributes."""

    name: str


@dataclass
class Loc:
    """df.loc, df.iloc, df.at or df.iat of a table: df.loc[rows, "x"] selects rows and
    columns of the table."""

    table: Table


@dataclass
class Archive:
    """A ZIP archive opened with zipfile.ZipFile: archive.open(name) gives the path of
    the file in it, as <archive>/<name>."""

    path: str


@dataclass
class GroupBy:
    """The groups of a table (df.groupby(keys), or group_by of polars), with the columns
    selected in them (df.groupby(keys)["a"]). The methods called on them give a table
    (Tracer.group_call)."""

    table: Table
    keys: list
    selection: object = None  # None, a column name or a list of column names
    as_index: bool = True
    polars: bool = False  # group_by of polars, whose agg takes expressions


@dataclass
class Write:
    """A file written by a stage."""

    # With <option> for the values of the options, <cache of stage> for the cache
    # directory of a stage and <?> for a value that is not known (Tracer.text)
    path: str
    line: int
    separator: str | None
    conds: tuple
    table: Table | None  # None if the content is not a table (copied file...)
    source: str | None = None  # path of the copied file

    @property
    def name(self) -> str:
        """File name, without the folders and without the output prefix."""
        return self.path.rsplit("/", 1)[-1].replace("<output_prefix>", "")


def unique(items) -> tuple:
    """The items without repetitions, in their order."""
    result = []
    for item in items:
        if item not in result:
            result.append(item)
    return tuple(result)


class Frame:
    """The state of a call of a function."""

    def __init__(self, module: str, conds: list | None = None):
        self.module = module
        self.env = {}  # name of a variable -> value
        self.conds = list(conds or [])  # Cond, those of the call first
        self.returns = []  # [(conditions, value)], one per return statement followed
