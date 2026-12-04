"""Tracer: follows the code of the stages statement by statement, from the ``execute``
function of a stage to the stages it uses."""

from __future__ import annotations

import ast
import copy
import re
import sys
from pathlib import Path

from .conditions import any_of, simplify
from .expressions import lineage, owner_of
from .table_methods import TableMethods
from .method_names import READERS, SHAPING, WRITERS
from .routes import CASES
from .tables import (
    Ref, derive, derived, key_of, merge_alternatives, names_of, select, split_refs, union, value_refs,
    versions_of, wrap,
)
from .values import (
    CALLS, CONTEXT, MISSING, NEVER, PARALLEL, SPLICE, UNKNOWN, Archive, Col, Cond, Config, Derived, Dyn,
    Element, Extra, Frame, Function, GroupBy, Item, Loc, Module, Row, Step, Table, Test, Unknown, Version,
    Write, advance, leaf, new_col, rename,
)


MAXIMUM_DEPTH = 40  # nested calls of stages and functions


# Packages whose functions are modelled (table_methods.py), or followed as values
# computed from the columns they read (pd.cut, np.where...). The functions of the other
# packages outside the repository and the standard library (bhepop2, sklearn...) are
# not followed: what they return comes from the call ("returned").
MODELLED_PACKAGES = {"pandas", "geopandas", "polars", "numpy", "pyogrio", "pyarrow"}


# Expressions whose value, when it is not followed, is computed from what they read
DERIVABLE = (ast.Call, ast.BinOp, ast.UnaryOp, ast.Subscript, ast.Attribute)


def module_path(repository: Path, module: str) -> Path | None:
    """The file of a module of the repository (a.b: a/b.py or a/b/__init__.py)."""
    base = repository / module.replace(".", "/")
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.exists():
            return candidate
    return None


class Tracer(TableMethods):
    """Follows the code of the stages, without running it (see the docstring of the
    package). The methods that model what pandas, geopandas and polars do to the
    columns are those of TableMethods (table_methods.py)."""

    def __init__(self, repository: Path):
        self.repository = Path(repository)
        self.trees = {}  # module -> syntax tree, None if it has no file
        self.results = {}  # stage -> value returned by execute
        self.stage_writes = {}  # stage -> [Write]
        self.aliases = {}  # stage -> {name used in context.stage: [(conditions, stage)]}
        self.active = []  # stages and functions being followed
        self.declaring = None  # in configure: function that records the stages
        self.parallel_data = {}  # data given to the last context.parallel, read by context.data
        self.notes = []  # what could not be followed
        CASES.clear()  # the routes of the states followed by another tracer
        CALLS.clear()

    # --- modules

    def is_module(self, module: str) -> bool:
        """Whether a dotted name is a module or a folder of the repository."""
        return module_path(self.repository, module) is not None or (self.repository / module.replace(".", "/")).is_dir()

    def tree(self, module: str) -> ast.Module | None:
        """The syntax tree of a module of the repository, read once; None if the module
        has no file."""
        if module not in self.trees:
            path = module_path(self.repository, module)
            self.trees[module] = None if path is None else ast.parse(path.read_text(encoding="utf-8"))
        return self.trees[module]

    def function(self, module: str, name: str) -> Function | None:
        """A function defined at the top of a module of the repository, None if there is
        none."""
        tree = self.tree(module)
        for node in tree.body if tree else []:
            if isinstance(node, ast.FunctionDef) and node.name == name:
                return Function(module, node)
        return None

    def module_name(self, module: str, name: str, depth: int = 0):
        """Value of a name defined at the top of a module: function, constant or import."""
        tree = self.tree(module)
        if tree is None or depth > 5:
            return MISSING
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == name:
                return Function(module, node)
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                return self.eval(node.value, Frame(module))
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if (alias.asname or alias.name.split(".")[0]) == name:
                        return Module(alias.name if alias.asname else alias.name.split(".")[0])
            if isinstance(node, ast.ImportFrom):
                source = node.module or ""
                if node.level:  # relative import
                    source = ".".join(module.split(".")[: -node.level] + ([source] if source else []))
                for alias in node.names:
                    if (alias.asname or alias.name) == name:
                        if self.is_module(f"{source}.{alias.name}"):
                            return Module(f"{source}.{alias.name}")
                        return self.module_name(source, alias.name, depth + 1)
        return MISSING

    def imported(self, module: str, name: str) -> str | None:
        """What an import at the top of a module binds to a name: the module ("a.b" for
        import a.b as name), or the object of a module ("a.b.c" for from a.b import c)."""
        tree = self.tree(module)
        for node in tree.body if tree else []:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if (alias.asname or alias.name.split(".")[0]) == name:
                        return alias.name if alias.asname else name
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                for alias in node.names:
                    if (alias.asname or alias.name) == name:
                        return f"{node.module}.{alias.name}"
        return None

    def external(self, function: ast.expr, frame: Frame) -> str | None:
        """The full name of the function that a call runs (bhepop2.tools.read_filosofi_attributes)
        when it belongs to a package that is not followed: outside the repository, the
        standard library and MODELLED_PACKAGES. None otherwise."""
        parts = []
        while isinstance(function, ast.Attribute):
            parts.insert(0, function.attr)
            function = function.value
        if not isinstance(function, ast.Name) or function.id in frame.env:
            return None
        imported = self.imported(frame.module, function.id)
        if imported is None:
            return None
        package = imported.split(".")[0]
        if package in MODELLED_PACKAGES or package in sys.stdlib_module_names or self.is_module(package):
            return None
        return ".".join([imported] + parts)

    # --- stages

    def stage(self, name: str):
        """What the execute function of a stage returns."""
        if name not in self.results:
            function = self.function(name, "execute")
            if function is None or name in self.active or len(self.active) > MAXIMUM_DEPTH:
                return Unknown(Step(name, 0, "from"))
            self.results[name] = UNKNOWN  # while it is being followed
            self.read_aliases(name)
            self.active.append(name)
            self.stage_writes[name] = []
            calls = CALLS[:]  # those of the stage that uses it, which are not its own
            CALLS.clear()
            try:
                value = self.call(function, [CONTEXT], {}, None)
            finally:
                self.active.pop()
                CALLS[:] = calls
            self.results[name] = self.from_stage(value, name)
        return copy.deepcopy(self.results[name])

    def from_stage(self, value, stage: str):
        """Marks the unknown parts of the result of a stage as coming from this stage."""
        if isinstance(value, Unknown):
            return Unknown(Step(stage, 0, "from"))
        if isinstance(value, Table):
            if value.open and value.rest.kind != "read":  # a file read by the stage is kept
                value.rest = Step(stage, 0, "from")
            return value
        if isinstance(value, tuple):
            return tuple(self.from_stage(item, stage) for item in value)
        if isinstance(value, list):
            return [self.from_stage(item, stage) for item in value]
        if isinstance(value, dict):
            return {key: self.from_stage(item, stage) for key, item in value.items()}
        return value

    def read_aliases(self, stage: str):
        """Reads in configure the stages behind the names used in context.stage, with
        the conditions on the configuration under which each of them is used."""
        self.aliases[stage] = found = {}
        function = self.function(stage, "configure")
        if function is None:
            return
        self.declaring = lambda name, alias, conds: found.setdefault(alias or name, []).append((conds, name))
        try:
            self.call(function, [CONTEXT], {}, None)
        finally:
            self.declaring = None

    def writes(self, stage: str) -> list[Write]:
        """The files written by the execute function of a stage. A file written at
        several places of the code (in different cases) is given once."""
        self.stage(stage)
        merged = {}
        for write in self.stage_writes.get(stage, []):
            if write.path not in merged:
                merged[write.path] = copy.deepcopy(write)
                continue
            first = merged[write.path]
            first.conds = any_of([first.conds, write.conds])
            first.source = first.source or write.source
            first.table = first.table or write.table
        return list(merged.values())

    # --- statements

    def call(self, function: Function, args: list, keywords: dict, conds: list | None, site: tuple | None = None):
        """What a function returns, given the values of its arguments (args, keywords)
        and the conditions under which it is called (conds). site: where it is called,
        (module, line). UNKNOWN for a recursive call or beyond MAXIMUM_DEPTH."""
        key = (function.module, function.node.name)
        if key in self.active or len(self.active) > MAXIMUM_DEPTH:
            return UNKNOWN
        frame = Frame(function.module, conds)
        parameters = function.node.args
        names = [a.arg for a in parameters.posonlyargs + parameters.args]
        defaults = dict(zip(reversed(names), reversed(parameters.defaults)))
        for i, name in enumerate(names):
            if i < len(args):
                frame.env[name] = args[i]
            elif name in keywords:
                frame.env[name] = keywords[name]
            elif name in defaults:
                frame.env[name] = self.eval(defaults[name], frame)
            else:
                frame.env[name] = UNKNOWN
        for parameter, default in zip(parameters.kwonlyargs, parameters.kw_defaults):
            value = keywords.get(parameter.arg, MISSING)
            frame.env[parameter.arg] = value if value is not MISSING else (self.eval(default, frame) if default else UNKNOWN)
        self.active.append(key)
        if site is not None:
            CALLS.append(site)
        try:
            self.block(function.node.body, frame)
        finally:
            self.active.pop()
            if site is not None:
                CALLS.pop()
        if not frame.returns:
            return None
        return merge_alternatives(frame.returns)

    def block(self, statements: list, frame: Frame):
        """Follows a list of statements. A statement that cannot be followed is reported
        in notes and skipped. After "if test: return", the rest of the block runs under
        the conditions that the statement returns."""
        added = 0
        for statement in statements:
            try:
                after = self.statement(statement, frame)
            except RecursionError:
                raise
            except Exception as error:  # a construct that the tracer does not handle
                self.notes.append(f"{frame.module}:{statement.lineno}: {type(error).__name__}: {error}")
                after = None
            if after:  # the rest of the block runs under these conditions (if ...: return)
                frame.conds.extend(after)
                added += len(after)
        if added:
            del frame.conds[-added:]

    def statement(self, node: ast.stmt, frame: Frame):
        """Follows one statement: assignment, expression, return, if, loop, with, try,
        del, def. Returns the conditions under which the rest of the block runs when the
        statement sets them (if test: return), None otherwise."""
        if isinstance(node, ast.Assign):
            value = self.eval(node.value, frame)
            for target in node.targets:
                self.assign(target, value, node.value, frame)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            self.assign(node.target, self.eval(node.value, frame), node.value, frame)
        elif isinstance(node, ast.AugAssign):
            self.augmented(node, frame)
        elif isinstance(node, ast.Expr):
            self.eval(node.value, frame)
        elif isinstance(node, ast.Return):
            value = None if node.value is None else self.eval(node.value, frame)
            frame.returns.append((simplify(frame.conds), value))
        elif isinstance(node, ast.If):
            return self.branch(node, frame)
        elif isinstance(node, (ast.For, ast.While)):
            if isinstance(node, ast.For):
                self.assign(node.target, self.loop_item(self.eval(node.iter, frame)), None, frame)
            self.block(node.body, frame)  # followed once
        elif isinstance(node, ast.With):
            for item in node.items:
                value = self.eval(item.context_expr, frame)
                if item.optional_vars is not None:
                    self.assign(item.optional_vars, value, None, frame)
            self.block(node.body, frame)
        elif isinstance(node, ast.Try):
            self.block(node.body, frame)
            self.block(node.orelse, frame)
            self.block(node.finalbody, frame)
        elif isinstance(node, ast.Delete):
            for target in node.targets:
                if isinstance(target, ast.Subscript):
                    table, name = self.eval(target.value, frame), self.eval(target.slice, frame)
                    if isinstance(table, Table) and isinstance(name, str):
                        table.cols.pop(name, None)
        elif isinstance(node, ast.FunctionDef):
            frame.env[node.name] = Function(frame.module, node)
        return None

    def loop_item(self, iterable):
        """A representative item of what a loop goes through: the loop body is followed once."""
        if isinstance(iterable, Config):
            return Element(iterable.option)
        if isinstance(iterable, Unknown) and iterable.step is not None:
            return iterable  # the items of the result of a stage come from this stage
        if isinstance(iterable, (list, tuple)) and iterable:
            item = iterable[0].value if isinstance(iterable[0], Item) else iterable[0]
            # Tables and structures holding tables; not names, which would only give the first one
            if isinstance(item, (Table, dict, tuple, list)) or (isinstance(item, Unknown) and item.step is not None):
                return item
        return UNKNOWN

    def branch(self, node: ast.If, frame: Frame):
        """An if statement: both branches are followed, under the conditions of the test
        and of its negation, and the values of the variables after it are merged.
        Returns the conditions of the rest of the block when only one branch ends with
        return."""
        conds = self.conditions(node.test, frame)
        if conds == [] or conds == list(NEVER):  # the test is always true, or always false
            self.block(node.body if conds == [] else node.orelse, frame)
            return None
        negated = [conds[0].negate()] if len(conds) == 1 else [
            Cond("any", text=" and ".join(c.render() for c in conds), negated=True, alternatives=(tuple(conds),))
        ]
        before = dict(frame.env)
        returns = len(frame.returns)

        frame.conds.extend(conds)
        self.block(node.body, frame)
        del frame.conds[len(frame.conds) - len(conds) :]
        in_body, frame.env = frame.env, dict(before)
        body_returns = len(frame.returns) > returns and isinstance(node.body[-1], ast.Return)

        frame.conds.extend(negated)
        self.block(node.orelse, frame)
        del frame.conds[len(frame.conds) - len(negated) :]
        in_else = frame.env
        else_returns = bool(node.orelse) and isinstance(node.orelse[-1], ast.Return)

        frame.env = {}
        for name in list(in_body) + [n for n in in_else if n not in in_body]:
            a, b = in_body.get(name, MISSING), in_else.get(name, MISSING)
            if body_returns and not else_returns:
                frame.env[name] = b if b is not MISSING else a
            elif else_returns and not body_returns:
                frame.env[name] = a if a is not MISSING else b
            else:
                frame.env[name] = merge_alternatives([(conds, a), (negated, b)])
        # After "if test: return", the rest of the block runs when the test is false (and
        # when it is true after "else: return")
        if body_returns and not else_returns:
            return negated
        if else_returns and not body_returns:
            return conds
        return None

    def assign(self, target: ast.expr, value, source: ast.expr | None, frame: Frame):
        """Gives a value to the target of an assignment: a variable, several variables
        (a, b = ...), a column of a table (df["x"] = ..., df.loc[rows, "x"] = ...), an
        item of a dictionary, or the names of the columns (df.columns = [...]). source:
        the expression of the value, whose columns are the sources of the column."""
        if isinstance(target, ast.Name):
            frame.env[target.id] = value
        elif isinstance(target, (ast.Tuple, ast.List)):
            if isinstance(value, Row):  # a, b = row: the columns of the row, in their order
                value = value.unpacked()
            values = value if isinstance(value, (tuple, list)) and len(value) == len(target.elts) else None
            for i, element in enumerate(target.elts):
                item = values[i] if values is not None else (value if isinstance(value, Unknown) else UNKNOWN)
                self.assign(element, item, None, frame)
        elif isinstance(target, ast.Subscript):
            base = self.eval(target.value, frame)
            key, rows = target.slice, None
            if isinstance(base, Loc):  # df.loc[rows, column] = ...
                base = base.table
                rows, key = key.elts if isinstance(key, ast.Tuple) and len(key.elts) == 2 else (None, None)
                if isinstance(rows, ast.Slice) and rows.lower is rows.upper is rows.step is None:
                    rows = None  # df.loc[:, column]: all the rows
            if key is None:
                return
            key = self.eval(key, frame)
            if isinstance(base, Table):
                # The columns read by the value (also through the variables it uses, and
                # through what the functions it calls return), and by the selection of the rows
                refs = lineage(source, frame.env) + value_refs(value) + lineage(rows, frame.env, rows=True)
                owner = owner_of(target.value)
                opaque = self.opaque(source, frame)
                names = names_of(key) or []  # nothing for a selection of rows
                # df[["a", "b"]] = table: each column takes the values of the column of the
                # table at the same position, not those of all its columns
                columns = None
                if isinstance(value, Table) and value.series is None and not value.open and len(value.cols) == len(names):
                    if names and all(name is not SPLICE for name, _ in names):
                        columns = list(value.cols.values())
                        selection = [ref for ref in lineage(source, frame.env) if ref.filter]
                        selection += lineage(rows, frame.env, rows=True)
                for i, (name, _) in enumerate(names):
                    if name is SPLICE:
                        continue
                    if columns is not None:
                        refs = [Ref(None, columns[i].name, columns[i].heads)] + selection
                    if rows is not None and base.open and key_of(name) not in base.cols:
                        # df.loc[rows, "x"] = ...: changes some rows of a column, which is
                        # likely among the columns of the table that are not known
                        before = leaf(key_of(name), base.rest)
                        sources, filters = self.split(refs, lambda r: r.name == key_of(name) or before in r.heads)
                        step = Step(frame.module, target.lineno, "modified")
                        version = Version(key_of(name), step, (before,), sources, simplify(frame.conds), filters)
                        base.cols[key_of(name)] = Col(key_of(name), (version,))
                        continue
                    self.set_column(base, name, refs, owner, target.lineno, frame, rows is not None or opaque)
            elif isinstance(base, dict) and isinstance(key, (str, int)):
                base[key] = value
        elif isinstance(target, ast.Attribute) and target.attr == "columns":
            table, names = self.eval(target.value, frame), names_of(value)
            if isinstance(table, Table) and names is not None and all(isinstance(n, str) for n, _ in names):
                step = Step(frame.module, target.lineno, "created")
                if not table.open and len(table.cols) == len(names):
                    # df.columns = [...]: renames the columns, in their order
                    cols = {}
                    for col, (name, _) in zip(table.cols.values(), names):
                        if col.name != name:
                            rename(col, name, step)
                        cols[name] = col
                    table.cols = cols
                else:
                    table.cols = {name: new_col(name, step, conds=simplify(frame.conds)) for name, _ in names}
                table.extras, table.rest = [], None

    def opaque(self, source: ast.expr | None, frame: Frame) -> bool:
        """Whether an expression gives a whole table to a function that is not followed
        (df["x"] = function(df)): what it reads from the table is then not known."""
        if source is None:
            return False
        for node in ast.walk(source):
            if isinstance(node.func if isinstance(node, ast.Call) else None, ast.Name) and node.func.id in ("len", "range", "print"):
                continue  # np.arange(len(df)) does not read the columns of df
            if isinstance(node, ast.Call) and not isinstance(self.callee(node, frame), Function):
                for argument in list(node.args) + [keyword.value for keyword in node.keywords]:
                    value = frame.env.get(argument.id) if isinstance(argument, ast.Name) else None
                    if isinstance(value, Table) and value.series is None:
                        return True
        return False

    def callee(self, node: ast.Call, frame: Frame):
        """The function that a call runs, when it is a function of the repository."""
        if isinstance(node.func, ast.Name):
            value = frame.env.get(node.func.id, MISSING)
            return value if value is not MISSING else self.module_name(frame.module, node.func.id)
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            base = frame.env.get(node.func.value.id, MISSING)
            base = base if base is not MISSING else self.module_name(frame.module, node.func.value.id)
            if isinstance(base, Module):
                return self.module_name(base.name, node.func.attr)
        return None

    def set_column(self, table: Table, name, refs: list, owner: str | None, line: int, frame: Frame, partial: bool = False):
        """df[name] = ...: creates the column, or gives it new values if the table has
        it. refs are the columns read by the instruction, owner the variable of the
        table. The new values replace the previous ones, whose history is then left
        out, unless the instruction reads the column itself, or only changes some of
        its rows (partial)."""
        key = key_of(name)
        col = table.cols.get(key)
        current = {id(version) for version in col.heads} if col is not None else set()

        def itself(ref: Ref) -> bool:
            return (owner is not None and ref.owner == owner and ref.name == key) or any(id(v) in current for v in ref.heads)

        reads_itself = any(itself(ref) for ref in refs if not ref.filter)
        sources, filters = self.split(refs, itself)
        conds = simplify(frame.conds)
        if col is not None and (reads_itself or partial):
            advance(col, Step(frame.module, line, "modified"), sources, conds, filters)
        elif col is not None:
            col.heads = (Version(key, Step(frame.module, line, "created"), (), sources, conds, filters),)
        elif reads_itself:
            pass  # df["x"] = df["x"]...: modifies a column of the part of the table that is not known
        else:
            dyn = name if isinstance(name, Dyn) else None
            table.cols[key] = new_col(key, Step(frame.module, line, "created"), sources, conds, dyn, filters)

    @staticmethod
    def split(refs: list, itself) -> tuple:
        """The states of the columns that an instruction takes the values from, and of
        those that only select the rows it changes, without the column it changes
        (itself tells which refs are this column). When the value reads no column at
        all (df.loc[df["TRANS"] == "2", "mode"] = "walk"), the columns that select the
        rows give the values."""
        if not any(not ref.filter for ref in refs):
            refs = [ref._replace(filter=False) for ref in refs]
        return split_refs([ref for ref in refs if not itself(ref)])

    def augmented(self, node: ast.AugAssign, frame: Frame):
        """An augmented assignment (x += ...): items added to a list, text added to a
        string, or a column computed from its own values (df["x"] += ...)."""
        target = node.target
        if isinstance(target, ast.Name):
            current, value = frame.env.get(target.id, MISSING), self.eval(node.value, frame)
            if isinstance(current, list) and isinstance(node.op, ast.Add):
                frame.env[target.id] = current + self.items(value, frame)
            elif isinstance(current, str) and isinstance(value, str) and isinstance(node.op, ast.Add):
                frame.env[target.id] = current + value
        elif isinstance(target, ast.Subscript):
            self.assign(target, UNKNOWN, ast.Tuple([target, node.value], ast.Load()), frame)

    def items(self, value, frame: Frame) -> list:
        """The items that a value adds to a list (list + value, list.extend(value))."""
        if isinstance(value, (list, tuple)):
            return [wrap(item, frame.conds) for item in value]
        if isinstance(value, Config):
            return [wrap(Dyn(value.option), frame.conds)]
        return [SPLICE]

    # --- conditions

    def conditions(self, test: ast.expr, frame: Frame) -> list[Cond]:
        """The conditions on the configuration under which a test is true. [] means
        that it is always true, NEVER that it is always false."""
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
            parts = [self.conditions(value, frame) for value in test.values]
            return list(NEVER) if any(part == list(NEVER) for part in parts) else [c for part in parts for c in part]
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            inner = self.conditions(test.operand, frame)
            if inner == []:
                return list(NEVER)
            if inner == list(NEVER):
                return []
            if len(inner) == 1:
                return [inner[0].negate()]
        elif isinstance(test, ast.Compare) and len(test.ops) == 1:
            left, right = self.eval(test.left, frame), self.eval(test.comparators[0], frame)
            op = test.ops[0]
            constant = lambda v: isinstance(v, (str, int, float, bool)) or v is None  # noqa: E731
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, Config) and constant(left):
                return [Cond("in", right.option, left, isinstance(op, ast.NotIn))]
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, Table) and isinstance(left, str):
                # "column" in table: true under the conditions of the column
                if left in right.cols:
                    conds = list(right.cols[left].conds)
                elif not right.open:
                    conds = list(NEVER)
                else:
                    conds = None
                if conds is not None and isinstance(op, ast.In):
                    return conds
                if conds is not None and len(conds) <= 1:
                    return [] if conds == list(NEVER) else list(NEVER) if conds == [] else [conds[0].negate()]
            if isinstance(op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot)):
                negated = isinstance(op, (ast.NotEq, ast.IsNot))
                for a, b in ((left, right), (right, left)):
                    if isinstance(a, Config) and b is None:
                        return [Cond("set", a.option, negated=not negated)]
                    if isinstance(a, Config) and constant(b):
                        return [Cond("eq", a.option, b, negated)]
                    if isinstance(a, Dyn) and a.key is not None and constant(b):
                        return [Cond("item", a.option, b, negated, a.key)]
        elif not isinstance(test, (ast.BoolOp, ast.Compare)):  # "or", a < b < c: kept as expressions
            value = self.eval(test, frame)
            if isinstance(value, Config):
                return [Cond("set", value.option)]
            if isinstance(value, Test):  # a variable holding a test
                return list(value.conds)
        return [Cond("expr", text=self.source(test, frame))]

    def test(self, node: ast.expr, frame: Frame) -> Test:
        """The value of a test (a == b, a and b, not a...): its conditions on the
        configuration, its source code, and the columns that it reads."""
        conds = self.conditions(node, frame)
        return Test(tuple(conds), self.source(node, frame), versions_of(lineage(node, frame.env)))

    def source(self, node: ast.expr, frame: Frame) -> str:
        """Source code of an expression, the variables holding the value of an option
        and the calls to context.config being replaced by the name of the option."""
        tracer = self

        class Replace(ast.NodeTransformer):
            def visit_Name(self, name):
                value = frame.env.get(name.id)
                if isinstance(value, Config):
                    return ast.Name(value.option, ast.Load())
                if isinstance(value, Test):  # a variable holding a test: the test itself
                    return ast.Name(f"({value.text})", ast.Load())
                return name

            def visit_Call(self, call):
                value = tracer.config_call(call, frame)
                return ast.Name(value.option, ast.Load()) if value is not None else self.generic_visit(call)

        return ast.unparse(Replace().visit(copy.deepcopy(node)))

    def config_call(self, call: ast.Call, frame: Frame) -> Config | None:
        """The option read by a call to context.config("option"), None for the other
        calls."""
        if isinstance(call.func, ast.Attribute) and call.func.attr == "config" and call.args:
            if isinstance(call.func.value, ast.Name) and frame.env.get(call.func.value.id) is CONTEXT:
                option = self.eval(call.args[0], frame)
                if isinstance(option, str):
                    return Config(option)
        return None

    # --- expressions

    def eval(self, node: ast.expr, frame: Frame):
        """The value of an expression. A value that is not followed but is computed from
        columns (DERIVABLE) keeps these columns as its sources (Derived)."""
        value = self.evaluate(node, frame)
        if type(value) is Unknown and value.step is None and isinstance(node, DERIVABLE):
            # A value that is not followed, computed from columns: keep where it comes from
            return derived(lineage(node, frame.env))
        return value

    def evaluate(self, node: ast.expr, frame: Frame):
        """The value of an expression, according to its kind: constant, variable, list,
        dictionary, f-string, operation, test, subscript, attribute, call..."""
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in frame.env:
                return frame.env[node.id]
            value = self.module_name(frame.module, node.id)
            return UNKNOWN if value is MISSING else value
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            items = []
            for element in node.elts:
                if isinstance(element, ast.Starred):
                    value = self.eval(element.value, frame)
                    items += list(value) if isinstance(value, (list, tuple)) else [SPLICE]
                else:
                    items.append(self.eval(element, frame))
            return tuple(items) if isinstance(node, ast.Tuple) else items
        if isinstance(node, ast.Dict):
            keys = [None if key is None else self.eval(key, frame) for key in node.keys]
            if all(isinstance(key, (str, int)) for key in keys):
                return {key: self.eval(value, frame) for key, value in zip(keys, node.values)}
            return UNKNOWN
        if isinstance(node, ast.JoinedStr):
            return "".join(self.text(self.eval(v.value, frame)) if isinstance(v, ast.FormattedValue) else v.value for v in node.values)
        if isinstance(node, ast.BinOp):
            return self.binary(node, frame)
        if isinstance(node, (ast.Compare, ast.BoolOp)) or (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not)):
            return self.test(node, frame)
        if isinstance(node, ast.IfExp):
            conds = self.conditions(node.test, frame)
            if conds == [] or conds == list(NEVER):
                return self.eval(node.body if conds == [] else node.orelse, frame)
            negated = [conds[0].negate()] if len(conds) == 1 else [Cond("expr", text=self.source(node.test, frame), negated=True)]
            return merge_alternatives([(conds, self.eval(node.body, frame)), (negated, self.eval(node.orelse, frame))])
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            return self.comprehension(node, frame)
        if isinstance(node, ast.Subscript):
            return self.subscript(node, frame)
        if isinstance(node, ast.Attribute):
            return self.attribute(node, frame)
        if isinstance(node, ast.Call):
            return self.call_expression(node, frame)
        if isinstance(node, ast.Starred):
            return self.eval(node.value, frame)
        return UNKNOWN

    def text(self, value) -> str:
        """A value inside a string: <option> for the value of an option, <?> for a value
        that is not known."""
        if isinstance(value, Config):
            return f"<{value.option}>"
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            return str(value)
        return "<?>"

    def binary(self, node: ast.BinOp, frame: Frame):
        """A binary operation: lists or strings put together, a string formatted with %,
        a series computed with other values, or a table combined with a number, which
        keeps its columns."""
        left, right = self.eval(node.left, frame), self.eval(node.right, frame)
        if isinstance(node.op, (ast.Add, ast.BitOr)):
            if isinstance(left, list):
                return left + self.items(right, Frame(frame.module))
            if isinstance(right, list) and isinstance(left, Config):
                return [Dyn(left.option)] + right
            if isinstance(node.op, ast.Add) and isinstance(left, (str, Config)) and isinstance(right, (str, Config, int)):
                return self.text(left) + self.text(right)
        if isinstance(node.op, ast.Mod) and isinstance(left, str):
            values = list(right) if isinstance(right, tuple) else [right]
            return re.sub(r"%[sdf]", lambda match: self.text(values.pop(0)) if values else "<?>", left)
        # A series combined with values computed from other columns: computed from all of them
        if isinstance(left, Table) and left.series is not None and value_refs(right):
            return derive([left, right])
        # A table combined with a number (table / sampling_rate): the columns of the table
        if isinstance(left, Table) and not isinstance(right, (Table, str, list)):
            return left.copy()
        return UNKNOWN

    def comprehension(self, node, frame: Frame):
        """A list or set comprehension, or a generator expression, followed once for a
        representative item: a list of names, of tables, or of items that are not known
        (SPLICE)."""
        inner = Frame(frame.module, frame.conds)
        inner.env = dict(frame.env)
        for generator in node.generators:
            self.assign(generator.target, self.loop_item(self.eval(generator.iter, inner)), None, inner)
        value = self.eval(node.elt, inner)
        if isinstance(value, (str, Dyn)):
            return [value]
        if isinstance(value, (Table, tuple, dict)):  # a list of tables (or of tuples of tables)
            return [value]
        return [SPLICE]

    def subscript(self, node: ast.Subscript, frame: Frame):
        """A subscript: the columns of a table (df["a"], df[["a", "b"]]), its rows
        (df[mask]), the columns selected in groups, an item of a list or of a
        dictionary, or a key of an item of a list option."""
        base = self.eval(node.value, frame)
        here = Step(frame.module, node.lineno, "from")
        if isinstance(base, Loc):
            return base.table.copy()
        if isinstance(base, GroupBy):
            key = self.eval(node.slice, frame)
            return GroupBy(base.table, base.keys, key if isinstance(key, (str, list)) else None, base.as_index, base.polars)
        if isinstance(base, (Table, Unknown)):
            if isinstance(node.slice, (ast.List, ast.BinOp, ast.Name, ast.Constant, ast.Attribute)):
                key = self.eval(node.slice, frame)
                if isinstance(key, str):
                    column = select(base, [(key, ())], here)
                    column.series = key
                    return column
                names = names_of(key) if isinstance(key, (list, tuple)) else None
                if names is not None:
                    return select(base, names, here)
            return base.copy() if isinstance(base, Table) else base  # rows
        if isinstance(node.slice, ast.Slice):  # items[:] copies a list, items[1:] drops its first item
            bounds = [None if part is None else self.eval(part, frame)
                      for part in (node.slice.lower, node.slice.upper, node.slice.step)]
            if isinstance(base, (tuple, list)) and all(
                bound is None or (isinstance(bound, int) and not isinstance(bound, bool)) for bound in bounds
            ):
                return base[slice(*bounds)]
            return UNKNOWN
        key = self.eval(node.slice, frame)
        if isinstance(base, (tuple, list)) and isinstance(key, int) and not isinstance(key, bool) and -len(base) <= key < len(base):
            return base[key]
        if isinstance(base, dict) and isinstance(key, (str, int)):
            return base.get(key, UNKNOWN)
        if isinstance(base, Element) and isinstance(key, str):
            return Dyn(base.option, key)
        return UNKNOWN

    def attribute(self, node: ast.Attribute, frame: Frame):
        """An attribute: df.loc and the like, the names of the columns of a table
        (df.columns), a function or a submodule of a module, or a part of the result of
        a stage."""
        base = self.eval(node.value, frame)
        if isinstance(base, Table):
            if node.attr in ("loc", "iloc", "at", "iat"):
                return Loc(base)
            if node.attr == "columns" and not base.open:
                return [Item(name, col.conds) if col.conds else name for name, col in base.cols.items()]
            return UNKNOWN
        if isinstance(base, Module):
            if self.is_module(f"{base.name}.{node.attr}"):
                return Module(f"{base.name}.{node.attr}")
            value = self.module_name(base.name, node.attr)
            return UNKNOWN if value is MISSING else value
        if isinstance(base, Unknown) and base.step is not None:
            return base  # a part of the result of a stage (survey.households): it comes from this stage
        return UNKNOWN

    # --- calls

    def call_expression(self, node: ast.Call, frame: Frame):
        """A call: a function of the repository (followed), of a package that is not
        followed (returned), a built-in function, a method of synpp's context, a method
        of a table, of groups, of a list, of a dictionary or of a string (format),
        os.path.join, a function of pandas, geopandas and polars (merge, concat,
        read_csv...), or a copy of a file (shutil.copy...), which records a file written
        by the stage."""
        arguments = [self.eval(argument, frame) for argument in node.args]
        keywords = {keyword.arg: self.eval(keyword.value, frame) for keyword in node.keywords if keyword.arg}
        here = Step(frame.module, node.lineno, "from")

        external = self.external(node.func, frame)
        if external is not None:
            return self.returned(node, frame, external)
        if isinstance(node.func, ast.Name):
            function = self.eval(node.func, frame)
            if isinstance(function, Function):
                return self.call(function, arguments, keywords, frame.conds, (frame.module, node.lineno))
            return self.builtin(node.func.id, arguments, keywords, node, frame)
        if not isinstance(node.func, ast.Attribute):
            return UNKNOWN

        method = node.func.attr
        base = self.eval(node.func.value, frame)
        if base is CONTEXT:
            return self.context_call(method, arguments, keywords, frame)
        if base is PARALLEL and method in ("map", "imap", "imap_unordered") and arguments:
            if isinstance(arguments[0], Function):
                item = self.loop_item(arguments[1]) if len(arguments) > 1 else UNKNOWN
                return [self.call(arguments[0], [CONTEXT, item], {}, frame.conds, (frame.module, node.lineno))]
            return UNKNOWN
        if isinstance(base, Function):
            return UNKNOWN
        if isinstance(base, Module):
            function = self.module_name(base.name, method)
            if isinstance(function, Function):
                return self.call(function, arguments, keywords, frame.conds, (frame.module, node.lineno))
        if isinstance(base, Unknown) and base.step is not None and method in SHAPING:
            # A table of the result of a stage, or of a function that is not followed, whose
            # columns are not known: the operation can still tell some of them (polars
            # select names all the columns it keeps). Changed in place, the table is
            # followed from there on.
            returned = base.step.kind == "returned"
            text = f"the columns of the table returned by `{base.step.detail[0]}`" if returned else "the columns of a table that is not known"
            base = Table(extras=[Extra(text)], rest=base.step)
            receiver = node.func.value
            if keywords.get("inplace") is True and isinstance(receiver, ast.Name) and receiver.id in frame.env:
                frame.env[receiver.id] = base
        if isinstance(base, Table):
            return self.table_call(base, method, arguments, keywords, node, frame)
        if isinstance(base, GroupBy):
            return self.group_call(base, method, arguments, keywords, frame, node)
        if isinstance(base, list):
            return self.list_call(base, method, arguments, frame)
        if isinstance(base, Element) and method == "get" and arguments and isinstance(arguments[0], str):
            return Dyn(base.option, arguments[0])
        if isinstance(base, dict) and method == "get" and arguments and isinstance(arguments[0], (str, int)):
            return base.get(arguments[0], arguments[1] if len(arguments) > 1 else None)
        if isinstance(base, dict) and method in ("keys", "values"):  # usecols = list(COLUMNS.keys())
            return list(base.keys() if method == "keys" else base.values())
        if method == "ZipFile" and arguments and isinstance(arguments[0], str):
            return Archive(arguments[0])
        if isinstance(base, Archive) and method == "open" and arguments:
            return f"{base.path}/{self.text(arguments[0])}"
        if isinstance(base, str) and method == "format":
            values = list(arguments)
            return re.sub(r"\{[^{}]*\}", lambda match: self.text(keywords.get(match.group(0)[1:-1], values.pop(0) if values else UNKNOWN)), base)
        if ast.unparse(node.func) == "os.path.join" and arguments:  # a path
            return "/".join(self.text(argument) for argument in arguments)

        # Functions of pandas, geopandas and polars
        if method in ("merge", "sjoin", "sjoin_nearest") and len(arguments) >= 2:
            return self.merge_call(arguments[0], arguments[1], method, keywords, here)
        if method == "concat" and arguments:
            items = arguments[0] if isinstance(arguments[0], (list, tuple)) else []
            tables, conds = [], []
            for item in items:
                table = item.value if isinstance(item, Item) else item
                if isinstance(item, Item) and isinstance(table, Table):
                    # A table added to the list under conditions (in an if of a loop): it
                    # only exists under them, so they do not restrict its columns
                    table = table.copy()
                    for col in table.cols.values():
                        col.conds = tuple(c for c in col.conds if c not in item.conds)
                tables.append(table)
                conds.append(tuple(c for c in item.conds if c not in frame.conds) if isinstance(item, Item) else ())
            if any(isinstance(table, Table) for table in tables):
                # The tables written in the call: pd.concat([df_activities, df_missing])
                listed = node.args[0] if node.args else None
                names = None
                if isinstance(listed, (ast.List, ast.Tuple)) and len(listed.elts) == len(tables):
                    if not any(isinstance(element, ast.Starred) for element in listed.elts):
                        names = [self.table_name(element, frame) for element in listed.elts]
                return union(tables, here, "concat", conds, names)
            return UNKNOWN
        if method == "pivot_table" and arguments and isinstance(arguments[0], Table):
            return self.pivot(arguments[0], arguments[1:], keywords, node, frame)
        if method in ("DataFrame", "GeoDataFrame", "from_records", "from_dict", "from_pandas"):
            return self.constructor(arguments, keywords, frame, node)
        if method in READERS:
            return self.reader(arguments, keywords, frame, node)
        # A file copied or moved (shutil): a file written by the stage, without columns
        if method in ("copy", "copyfile", "copy2", "move") and len(arguments) == 2 and isinstance(arguments[1], str):
            source = arguments[0] if isinstance(arguments[0], str) else None
            self.record(Write(arguments[1], node.lineno, None, simplify(frame.conds), None, source))
            return None
        if method in WRITERS and arguments and isinstance(arguments[0], str):  # a table that is not known
            rest = base.step if isinstance(base, Unknown) and base.step else here
            table = Table(extras=[Extra("the columns of a table that is not known")], rest=rest)
            self.record(Write(arguments[0], node.lineno, None, simplify(frame.conds), table))
            return None
        if isinstance(base, Unknown) and base.step is not None:
            # An operation on the result of a stage, or of a function that is not followed:
            # it still comes from there, and from the columns that the call reads
            sources, filters = split_refs(lineage(node, frame.env))
            return Derived(sources, filters, base.step) if sources or filters else base
        return UNKNOWN

    def returned(self, node: ast.Call, frame: Frame, name: str):
        """What a function of a package that is not followed returns: a value that comes
        from the call (the columns later taken from it are returned by the function),
        computed from the columns that the call reads."""
        step = Step(frame.module, node.lineno, "returned", (name,))
        sources, filters = split_refs(lineage(node, frame.env))
        return Derived(sources, filters, step) if sources or filters else Unknown(step)

    def table_name(self, node: ast.expr, frame: Frame) -> str:
        """How the code names a table given to an operation: its variable (df_last for
        df_last[[...]] or df_last.copy()), or the function that returns it
        (fake_education(...)); "" otherwise (pd.read_csv(...))."""
        while True:
            if isinstance(node, (ast.Subscript, ast.Attribute)):
                node = node.value
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                node = node.func.value
            else:
                break
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return f"{node.func.id}(...)"
        if isinstance(node, ast.Name):
            value = frame.env.get(node.id, MISSING)
            if value is MISSING:
                value = self.module_name(frame.module, node.id)
            if isinstance(value, (Table, Unknown)):  # not a module (pd.read_csv), nor the context
                return node.id
        return ""

    def builtin(self, name: str, arguments: list, keywords: dict, node: ast.Call, frame: Frame):
        """A built-in function: list, sorted, set and tuple of a list or of the keys of
        a dictionary, dict(...), and open(path, "w") (or "a"), which records a file
        written by the stage."""
        if name in ("list", "sorted", "set", "tuple") and arguments and isinstance(arguments[0], (list, tuple)):
            return list(arguments[0])
        if name in ("list", "sorted", "set", "tuple") and arguments and isinstance(arguments[0], dict):
            return list(arguments[0].keys())
        if name == "dict":
            return dict(keywords) if not arguments else UNKNOWN
        if name == "open" and arguments and isinstance(arguments[0], str):
            mode = arguments[1] if len(arguments) > 1 else keywords.get("mode", "r")
            if isinstance(mode, str) and ("w" in mode or "a" in mode):
                self.record(Write(arguments[0], node.lineno, None, simplify(frame.conds), None))
        return UNKNOWN

    def context_call(self, method: str, arguments: list, keywords: dict, frame: Frame):
        """A method of synpp's context: stage (what the stage returns, or its
        declaration in configure), config (the value of an option), path (the cache
        directory of a stage), progress, parallel and data."""
        name = arguments[0] if arguments else None
        if method == "stage" and isinstance(name, str):
            if self.declaring is not None:  # in configure
                alias = keywords.get("alias") or (arguments[2] if len(arguments) > 2 else None)
                self.declaring(name, alias if isinstance(alias, str) else None, simplify(frame.conds))
                return UNKNOWN
            stage = self.current_stage(frame.module)
            candidates = self.aliases.get(stage, {}).get(name) or [((), name)]
            return merge_alternatives([(conds, self.stage(candidate)) for conds, candidate in candidates])
        if method == "config" and isinstance(name, str):
            return Config(name)
        if method == "path":
            return f"<cache of {name}>" if isinstance(name, str) else "<cache>"
        if method == "progress":
            # context.progress(iterable, ...) goes through the items of the iterable;
            # without it, the object of a with statement
            iterable = arguments[0] if arguments else keywords.get("iterable")
            return UNKNOWN if iterable is None else iterable
        if method == "parallel":
            data = arguments[0] if arguments else keywords.get("data")
            self.parallel_data = data if isinstance(data, dict) else {}
            return PARALLEL
        if method == "data" and isinstance(name, str):
            return self.parallel_data.get(name, UNKNOWN)
        return UNKNOWN

    def current_stage(self, default: str | None = None) -> str | None:
        """The stage being followed: the last stage in self.active, which also holds the
        functions being followed, as (module, name)."""
        return next((item for item in reversed(self.active) if isinstance(item, str)), default)

    def record(self, write: Write):
        """Records a file written by the stage being followed."""
        stage = self.current_stage()
        if stage is not None:
            self.stage_writes.setdefault(stage, []).append(write)

    def list_call(self, items: list, method: str, arguments: list, frame: Frame):
        """A method of a list: append, extend and insert add items (under the conditions
        of the call), remove removes one, copy copies the list. None when the list is
        changed in place."""
        if method == "append" and arguments:
            items.append(wrap(arguments[0], frame.conds))
        elif method == "extend" and arguments:
            items.extend(self.items(arguments[0], frame))
        elif method == "insert" and len(arguments) == 2:
            position = arguments[0] if isinstance(arguments[0], int) else len(items)
            items.insert(position, wrap(arguments[1], frame.conds))
        elif method == "remove" and arguments and arguments[0] in items:
            items.remove(arguments[0])
        elif method == "copy":
            return list(items)
        else:
            return UNKNOWN
        return None
