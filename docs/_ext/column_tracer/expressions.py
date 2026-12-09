"""The columns that an expression reads, and the tables it gives rows of, without running
it (pandas and polars expressions)."""

from __future__ import annotations

import ast

from .method_names import CALLBACK_METHODS, POLARS_COLUMN_FUNCTIONS, ROW_METHODS
from .tables import Ref, heads_of, key_of, names_of, value_refs
from .values import SPLICE, Config, Dyn, Element, Function, Item, Table


def owner_of(node: ast.expr) -> str | None:
    """Name of the variable holding the table in df[...] and df.loc[...]."""
    if isinstance(node, ast.Attribute) and node.attr in ("loc", "iloc"):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def column_names(node: ast.AST, env: dict) -> list | None:
    """The column names that an index selects, without running anything: "a",
    ["a", "b"], names added together (["a"] + names), a variable holding a name, a
    list of names or the value of an option ({option}), item["key"] where item is an
    item of a list option ({option.key}). None if the index is not made of names (a
    selection of rows)."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else None
    if isinstance(node, ast.Name):
        value = env.get(node.id)
        if isinstance(value, Config):
            return [Dyn(value.option).name]
        names = names_of(value) if isinstance(value, (str, Dyn, list, tuple)) else None
        if names is None:
            return None
        return [key_of(name) for name, _ in names if name is not SPLICE]
    if isinstance(node, (ast.List, ast.Tuple)):
        parts = [column_names(element, env) for element in node.elts]
        return [name for part in parts if part for name in part] if any(part is not None for part in parts) else None
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Constant):
        element = env.get(node.value.id)
        if isinstance(element, Element) and isinstance(node.slice.value, str):
            return [Dyn(element.option, node.slice.value).name]
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = column_names(node.left, env), column_names(node.right, env)
        return None if left is None and right is None else (left or []) + (right or [])
    return None


def table_of(node: ast.AST, env: dict, aliases: dict, bound: frozenset = frozenset()) -> tuple:
    """The table that an expression gives rows of, without running anything: df,
    df.loc, df[rows], df.sort_values(...), df.groupby(...)... Returns (variable,
    table), or (None, None) when it is not a table held by a variable."""
    while True:
        if isinstance(node, ast.Attribute) and node.attr in ("loc", "iloc", "at", "iat"):
            node = node.value
        elif isinstance(node, ast.Subscript) and column_names(node.slice, env) is None:
            node = node.value  # a selection of rows
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ROW_METHODS:
            node = node.func.value
        else:
            break
    if isinstance(node, ast.Name):
        if node.id in aliases:
            return node.id, aliases[node.id]
        value = env.get(node.id) if node.id not in bound else None
        if isinstance(value, Table):
            return node.id, value
    return None, None


def bound_names(target: ast.AST) -> set:
    """The names of the variables that the target of a loop or of an assignment binds:
    x, or a and b for (a, b)."""
    return {child.id for child in ast.walk(target) if isinstance(child, ast.Name)}


def lineage(
    node: ast.AST | None, env: dict, table: "Table | None" = None, aliases: dict | None = None, rows: bool = False
) -> list:
    """The columns that an expression reads, without running anything: df["a"],
    df[["a", "b"]], df.loc[f, "a"], df.a, the values of the variables computed from
    columns (arrays, masks, series), the columns named in the polars expressions
    (pl.col("a"), resolved in `table`), and the columns read through the parameter of
    a function applied to the rows of a table (df.apply(lambda row: row["a"]);
    aliases gives such parameters). The columns read to select rows (f in df[f] and
    df.loc[f, "a"], or the whole expression when rows is true) are marked as filters."""
    refs = []
    if node is None:
        return refs

    def visit(node: ast.AST, bound: frozenset, aliases: dict, rows: bool):
        if isinstance(node, ast.Lambda):
            # Its first parameter can be the row of a table (aliases), the others hide
            # the variables of the same names
            parameters = [argument.arg for argument in node.args.args]
            row = parameters[0] if parameters and parameters[0] in aliases else None
            hidden = set(parameters) - {row}
            visit(node.body, bound | hidden, {k: v for k, v in aliases.items() if k not in hidden}, rows)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            names = set().union(*(bound_names(generator.target) for generator in node.generators))
            inner = bound | names
            for generator in node.generators:
                visit(generator.iter, bound, aliases, rows)
                for condition in generator.ifs:
                    visit(condition, inner, aliases, rows)
            for part in (node.key, node.value) if isinstance(node, ast.DictComp) else (node.elt,):
                visit(part, inner, aliases, rows)
            return
        if isinstance(node, ast.Subscript):
            owner, value = table_of(node.value, env, aliases, bound)
            selection, selector = node.slice, None
            if isinstance(selection, ast.Tuple) and len(selection.elts) == 2 and isinstance(node.value, ast.Attribute):
                selector, selection = selection.elts  # df.loc[rows, columns]
            names = column_names(selection, env)
            if names is None:
                selector, selection = node.slice, None  # df[rows]
            # A series has a single column, which its variable gives
            for name in (names or []) if value is not None and value.series is None else []:
                refs.append(Ref(owner, name, heads_of(value, name), rows))
            visit(node.value, bound, aliases, rows)
            if selector is not None:
                visit(selector, bound, aliases, True)
            if selection is not None:
                visit(selection, bound, aliases, rows)
            return
        if isinstance(node, ast.Name) and node.id not in bound and node.id not in aliases:
            refs.extend(ref._replace(filter=ref.filter or rows) for ref in value_refs(env.get(node.id)))
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id not in bound:
            value = aliases.get(node.value.id, env.get(node.value.id))
            if isinstance(value, Table) and value.series is None and (node.attr in value.cols or node.attr == "index"):
                cols = value.index if node.attr == "index" else [value.cols[node.attr]]
                refs.extend(Ref(node.value.id, col.name, col.heads, rows) for col in cols)
        elif isinstance(node, ast.Call):
            function = node.func
            name = function.attr if isinstance(function, ast.Attribute) else getattr(function, "id", None)
            if isinstance(function, ast.Name) and name == "len":
                return  # np.arange(len(df["a"])) does not take the values of a
            if name in POLARS_COLUMN_FUNCTIONS and table is not None:
                for argument in node.args:
                    if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                        refs.append(Ref(None, argument.value, heads_of(table, argument.value), rows))
            if name in CALLBACK_METHODS and isinstance(function, ast.Attribute):
                # The parameter of a lambda applied to the rows of a table is a row of it
                _, table_rows = table_of(function.value, env, aliases, bound)
                if table_rows is not None and table_rows.series is None:
                    for argument in list(node.args) + [keyword.value for keyword in node.keywords]:
                        if isinstance(argument, ast.Lambda) and argument.args.args:
                            aliases = dict(aliases, **{argument.args.args[0].arg: table_rows})
        for child in ast.iter_child_nodes(node):
            visit(child, bound, aliases, rows)

    visit(node, frozenset(), dict(aliases or {}), rows)
    return refs


def first_column(node: ast.AST) -> str | None:
    """The first column of a polars expression, from left to right: polars names the
    result of pl.col("a") + 1 or of pl.col("a").cast(...) after it."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr == "col":
            first = node.args[0] if node.args else None
            return first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else None
        for child in [node.func.value] + node.args:
            name = first_column(child)
            if name is not None:
                return name
        return None
    if isinstance(node, ast.BinOp):
        return first_column(node.left) or first_column(node.right)
    if isinstance(node, ast.UnaryOp):
        return first_column(node.operand)
    return None


def polars_expression(node: ast.AST) -> tuple[str | None, str | None, bool]:
    """For a polars expression such as pl.col("a").cast(...).alias("b") or
    pl.col("a") + 1: the column it starts from ("a"), the name given by alias ("b"),
    and whether the column is transformed (a plain pl.col("a") only takes it)."""
    alias, chained = None, False
    while isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr == "col":
            first = node.args[0] if node.args else None
            name = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else None
            return name, alias, chained
        if node.func.attr in ("alias", "name") and node.args and isinstance(node.args[0], ast.Constant):
            alias = alias or node.args[0].value
        else:
            chained = True
        node = node.func.value
    if isinstance(node, (ast.BinOp, ast.UnaryOp)):  # pl.col("a") + 1: named after a
        return first_column(node), alias, True
    return None, alias, chained


def statistic_name(function) -> str | None:
    """The name that pandas gives to what an aggregation function computes: the
    function itself when it is given by its name ("mean"), the name given with it
    (("q5", lambda x: x.quantile(0.05))), the name of a function of the repository.
    None when it is not known (np.mean, a lambda...)."""
    if isinstance(function, Item):
        function = function.value
    if isinstance(function, str):
        return function
    if isinstance(function, tuple) and len(function) == 2 and isinstance(function[0], str):
        return function[0]
    if isinstance(function, Function):
        return function.node.name
    return None
