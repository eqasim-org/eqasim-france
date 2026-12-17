"""What the functions and methods of pandas, geopandas and polars do to the columns of the
tables: the methods of Tracer that model them (TableMethods)."""

from __future__ import annotations

import ast
import copy

from .conditions import simplify
from .expressions import lineage, owner_of, polars_expression, statistic_name
from .method_names import AGGREGATIONS, SAME_COLUMNS, WRITERS
from .tables import (
    Ref, column_of, heads_of, key_of, merge, merge_extras, names_of, select, union, value_refs, versions_of,
)
from .values import (
    SPLICE, UNKNOWN, Col, Dyn, Extra, Frame, Function, GroupBy, Item, Row, Step, Table, Unknown, Write,
    advance, index_values, leaf, new_col, rename,
)


class TableMethods:
    """The methods of Tracer that model what the functions and methods of pandas,
    geopandas and polars do to the columns of the tables. Tracer inherits them
    (class Tracer(TableMethods)), and they use its other methods (eval, call,
    set_column, record...)."""

    # --- functions of the libraries: pd.pivot_table, pd.merge, pd.DataFrame, pd.read_csv...

    def pivot(self, table: Table, arguments: list, keywords: dict, node: ast.Call, frame: Frame) -> Table:
        """pivot_table: the index columns, and one column per value of the "columns"
        column, whose names are thus given by the data."""
        index = names_of(keywords.get("index", arguments[1] if len(arguments) > 1 else None)) or []
        columns = keywords.get("columns", arguments[2] if len(arguments) > 2 else None)
        step = Step(frame.module, node.lineno, "created")
        result = Table(index=tuple(
            copy.deepcopy(table.cols[name]) if name in table.cols else new_col(key_of(name), step)
            for name, _ in index if name is not SPLICE
        ))
        text = f"one column per value of `{columns}`" if isinstance(columns, str) else "columns named after values of the data"
        result.extras.append(Extra(text, simplify(frame.conds)))
        result.rest = step
        return result

    def merge_call(self, left, right, method: str, keywords: dict, here: Step):
        """pd.merge and the spatial joins of geopandas (sjoin, sjoin_nearest), called as
        functions or as methods: the columns of both tables, with suffixes for the
        columns that they share without being keys. A spatial join keeps the geometry of
        the left table only, and adds index_right."""
        if method == "merge":
            suffixes = keywords.get("suffixes")
            suffixes = suffixes if isinstance(suffixes, (tuple, list)) and len(suffixes) == 2 else ("_x", "_y")
            on = keywords.get("on")
            if "left_on" in keywords or "right_on" in keywords or keywords.get("left_index") or keywords.get("right_index"):
                on = []  # the key columns of both tables are kept
            return merge(left, right, on, [s if isinstance(s, str) else "" for s in suffixes], here, method)
        # Spatial join: the geometry of the right table is not kept, its index is
        if isinstance(right, Table):
            right = right.copy()
            right.cols.pop("geometry", None)
        suffixes = (keywords.get("lsuffix", "_left"), keywords.get("rsuffix", "_right"))
        result = merge(left, right, [], [s if isinstance(s, str) else "" for s in suffixes], here, method)
        if isinstance(result, Table):
            result.cols["index_right"] = new_col("index_right", Step(here.module, here.line, "created"))
        return result

    def constructor(self, arguments: list, keywords: dict, frame: Frame, node: ast.Call):
        """A table made by pd.DataFrame, gpd.GeoDataFrame, from_records, from_dict or
        from_pandas: from another table, from a dictionary {name: values}, from a list
        of records or of tables, or from the names given by columns."""
        data = arguments[0] if arguments else keywords.get("data", UNKNOWN)
        step = Step(frame.module, node.lineno, "created")
        conds = simplify(frame.conds)
        if isinstance(data, Item):
            data = data.value
        names = names_of(keywords.get("columns"))
        if names and all(isinstance(name, str) for name, _ in names) and not isinstance(data, (Table, dict)):
            # Rows given without names: the columns are those of the "columns" argument
            return Table({name: new_col(name, step, conds=conds) for name, _ in names})
        if isinstance(data, Table):
            table = data.copy()
        elif isinstance(data, dict):
            # {name: values}: each column comes from its values (a series, an array...)
            table = Table({
                key: new_col(key, step, versions_of(value_refs(value)), conds) for key, value in data.items() if isinstance(key, str)
            })
        elif isinstance(data, (list, tuple)) and data:
            records = [item.value if isinstance(item, Item) else item for item in data]
            if all(isinstance(record, dict) for record in records):  # list of records
                values = {}
                for record in records:
                    for key, value in record.items():
                        if isinstance(key, str):
                            values.setdefault(key, []).append(value)
                table = Table({key: new_col(key, step, versions_of(value_refs(items)), conds) for key, items in values.items()})
            elif any(isinstance(record, Table) for record in records):
                table = union(records, step, ast.unparse(node.func).rsplit(".", 1)[-1])
            else:
                return UNKNOWN
        else:
            return data if isinstance(data, Unknown) else UNKNOWN
        if "geometry" in keywords and "geometry" not in table.cols:
            # GeoDataFrame(df, geometry = gpd.points_from_xy(df["x"], df["y"]))
            table.cols["geometry"] = new_col("geometry", step, versions_of(value_refs(keywords["geometry"])), conds)
        names = names_of(keywords.get("columns"))
        if names and all(isinstance(name, str) for name, _ in names):
            return select(table, names, step)
        return table

    def reader(self, arguments: list, keywords: dict, frame: Frame, node: ast.Call):
        """A table read from a file (READERS): the columns given by usecols or columns,
        and the geometry for the spatial formats, read from the file; without them,
        columns that are not known, which come from the file."""
        path = arguments[0] if arguments and isinstance(arguments[0], str) else None
        step = Step(frame.module, node.lineno, "read", (path,) if path else ())
        names = names_of(keywords.get("usecols", keywords.get("columns")))
        spatial = node.func.attr in ("read_file", "read_dataframe") if isinstance(node.func, ast.Attribute) else False
        if names and all(n is not SPLICE for n, _ in names):
            table = Table({key_of(n): Col(key_of(n), (leaf(key_of(n), step),), dyn=n if isinstance(n, Dyn) else None) for n, _ in names})
            if spatial and keywords.get("read_geometry") is not False:  # the geometry is read as well
                table.cols["geometry"] = Col("geometry", (leaf("geometry", step),))
            return table
        text = f"the columns of the file `{path}`" if path else "the columns of a file"
        return Table(extras=[Extra(text)], rest=step)

    # --- methods of the tables

    def table_call(self, table: Table, method: str, arguments: list, keywords: dict, node: ast.Call, frame: Frame):
        """A method called on a table (df.rename(...), df.to_csv(...)...): the table it
        returns; None when it changes the table in place (inplace = True, insert,
        update) or writes it to a file; UNKNOWN when the method is not modelled."""
        here = Step(frame.module, node.lineno, "from")
        inplace = keywords.get("inplace") is True

        def result(new: Table):
            if not inplace:
                return new
            table.cols, table.extras, table.rest, table.index = new.cols, new.extras, new.rest, new.index
            return None

        if method in WRITERS:
            path = arguments[0] if arguments else keywords.get(
                "path", keywords.get("path_or_buf", keywords.get("filename", keywords.get("buf")))
            )
            if isinstance(path, str):
                separator = keywords.get("sep", keywords.get("separator", ","))
                separator = separator if method in ("to_csv", "write_csv") and isinstance(separator, str) else None
                written = table.copy()
                # pandas writes a named index as the first columns: by default with to_csv
                # and to_latex, and with to_file and to_parquet unless index = False. An
                # unnamed index is not followed (to_csv writes it as a first column without name).
                # to_excel also writes the index by default, but this is not modelled: its
                # files are given without the index.
                by_default = method in ("to_csv", "to_latex")
                index = keywords.get("index", True if by_default else None)
                if written.index and index is not False and method in ("to_csv", "to_latex", "to_file", "to_parquet") and (index or not by_default):
                    cols, written.cols = written.cols, {col.name: col for col in written.index}
                    written.cols.update(cols)
                written.index = ()
                self.record(Write(path, node.lineno, separator, simplify(frame.conds), written))
            return None
        if method in SAME_COLUMNS:
            return None if inplace else table.copy()
        if method == "pivot_table":  # df.pivot_table(values, index, columns)
            return self.pivot(table, arguments, keywords, node, frame)
        if method in ("select", "with_columns"):
            return self.polars_select(table, method, node, frame)
        if method == "rename":
            # rename(columns = {...}), and rename({...}) of polars (or of pandas with axis = 1).
            # The axis is not read: rename({...}) of pandas without axis, which renames the
            # index, is taken for a renaming of the columns
            mapping = keywords.get("columns", keywords.get("mapper", arguments[0] if arguments else None))
            if not isinstance(mapping, dict):
                return result(table.copy()) if isinstance(mapping, Unknown) or mapping is None else UNKNOWN
            new = Table(extras=list(table.extras), rest=table.rest, index=table.index)
            for name, col in table.cols.items():
                target = mapping.get(name, name)
                col = copy.deepcopy(col)
                if isinstance(target, str) and target != name:
                    rename(col, target, here)
                new.cols[col.name] = col
            for name, target in mapping.items():  # columns of the unknown part of the table
                if table.open and name not in table.cols and isinstance(name, str) and isinstance(target, str):
                    col = column_of(table, name)
                    rename(col, target, here)
                    new.cols[target] = col
            return result(new)
        if method == "set_axis":
            # set_axis(names, axis = "columns"): the columns renamed in their order. On the
            # index (the default axis), the columns do not change
            if keywords.get("axis", arguments[1] if len(arguments) > 1 else 0) not in (1, "columns"):
                return table.copy()
            names = names_of(arguments[0] if arguments else keywords.get("labels"))
            if (
                names is None or table.open or len(names) != len(table.cols)
                or any(not isinstance(name, str) or conds for name, conds in names)
                or any(col.conds for col in table.cols.values())  # the order of the columns is not known
            ):
                return UNKNOWN
            new = Table(extras=list(table.extras), index=table.index)
            for (name, _), col in zip(names, table.cols.values()):
                col = copy.deepcopy(col)
                if name != col.name:
                    rename(col, name, here)
                new.cols[name] = col
            return new
        if method == "drop":
            names = keywords.get("columns")
            if names is None and arguments and keywords.get("axis") in (1, "columns"):
                names = arguments[0]
            elif names is None and arguments and "axis" not in keywords and table.series is None:
                # drop("a", "b") of polars. pandas drops rows this way, which keeps the columns,
                # but the tracer cannot tell the two apart: the names are taken for columns,
                # except on a series
                names = [name for argument in arguments for name in (argument if isinstance(argument, list) else [argument])]
            names = names_of(names)
            new = table.copy()
            for name, _ in names or []:
                if name is not SPLICE:
                    new.cols.pop(key_of(name), None)
            return result(new)
        if method in ("merge", "join", "sjoin", "sjoin_nearest") and arguments:
            if method == "join" and keywords.get("how") in ("semi", "anti"):
                return table.copy()  # polars: filters the rows, keeps the columns
            if method == "join" and "on" in keywords:
                # polars join on columns: the columns of the right table that are not keys
                # and are also in the left table get the suffix _right
                return merge(table, arguments[0], keywords["on"], ["", keywords.get("suffix", "_right")], here, "join")
            if method == "join":
                return union([table, arguments[0]], here, "join")  # pandas join on the index
            return self.merge_call(table, arguments[0], method, keywords, here)
        if method == "assign":
            # assign(x = values) or assign(x = lambda df: ...), whose parameter is the table
            new = table.copy()
            owner = owner_of(node.func.value)
            for keyword in node.keywords:
                if keyword.arg:
                    aliases = {owner: table} if owner else {}
                    if isinstance(keyword.value, ast.Lambda) and keyword.value.args.args:
                        aliases[keyword.value.args.args[0].arg] = table
                    refs = lineage(keyword.value, frame.env, aliases=aliases) + value_refs(keywords[keyword.arg])
                    self.set_column(new, keyword.arg, refs, owner, node.lineno, frame)
            return new
        if method == "insert" and len(arguments) >= 2 and isinstance(arguments[1], str):
            refs = (lineage(node.args[2], frame.env) + value_refs(arguments[2])) if len(arguments) > 2 else []
            self.set_column(table, arguments[1], refs, owner_of(node.func.value), node.lineno, frame)
            return None
        if method == "set_index":
            names = names_of(arguments[0] if arguments else keywords.get("keys"))
            if not names or any(not isinstance(name, str) for name, _ in names):
                return result(table.copy())
            new = table.copy()
            if keywords.get("drop") is not False:
                new.index = tuple(new.cols.pop(name) for name, _ in names if name in new.cols)
            return result(new)
        if method == "reset_index":
            new = table.copy()
            index, new.index = new.index, ()
            cols, new.cols = new.cols, {}
            if keywords.get("drop") is not True:
                new.cols.update({col.name: col for col in index})
            new.cols.update(cols)
            if new.series is not None:  # a series becomes a table with its values in a column
                name = keywords.get("name", new.series or None)
                if isinstance(name, str):
                    if new.series and new.series in new.cols and name != new.series:
                        col = new.cols.pop(new.series)
                        rename(col, name, here)
                        new.cols[name] = col
                    elif name not in new.cols:
                        # The values of a series without column (df.groupby(keys).size()):
                        # computed from the index, that is from the keys
                        sources = versions_of(Ref(None, col.name, col.heads) for col in index)
                        new.cols[name] = new_col(name, Step(frame.module, node.lineno, "created"), sources, simplify(frame.conds))
                new.series = None
            return result(new)
        if method == "to_frame":
            new = table.copy()
            new.series = None
            return new
        if method == "value_counts":
            # The number of rows of each value of a series, or of each combination of values
            # of the columns of a table: the values in the index, as with
            # groupby(keys).size(), and the counts in a series named "count" ("proportion"
            # with normalize = True) by pandas
            if table.series is not None:
                keys = [table.cols[table.series]] if table.series in table.cols else list(table.cols.values())
            else:
                names = names_of(keywords.get("subset", arguments[0] if arguments else None))
                if names is None and not table.open:
                    keys = list(table.cols.values())
                elif names and all(isinstance(name, str) for name, _ in names):
                    keys = [column_of(table, name) for name, _ in names]
                else:
                    return UNKNOWN
            if not keys:
                return UNKNOWN
            name = "proportion" if keywords.get("normalize") is True else "count"
            sources = versions_of(Ref(None, col.name, col.heads) for col in keys)
            count = new_col(name, Step(frame.module, node.lineno, "created"), sources, simplify(frame.conds))
            return Table({name: count}, index=tuple(copy.deepcopy(col) for col in keys), series=name)
        if method in ("groupby", "group_by", "dissolve"):
            keys = names_of(arguments if method == "group_by" and len(arguments) > 1 else (arguments[0] if arguments else keywords.get("by")))
            if keys and all(isinstance(name, str) for name, _ in keys):
                # polars group_by keeps the keys as columns
                as_index = method != "group_by" and keywords.get("as_index") is not False
                group = GroupBy(table, [name for name, _ in keys], as_index=as_index, polars=method == "group_by")
                # dissolve of geopandas: the geometries of each group united, the other
                # columns taken from the first row of the group
                return self.group_call(group, "first", [], {}, frame, node) if method == "dissolve" else group
            return UNKNOWN
        if method == "to_dict" and keywords.get("orient", arguments[0] if arguments else None) == "records":
            return [table.copy()]  # the records are followed like a table
        if method == "update" and table.series is None:
            # df.update(other): the values of other replace those of the columns of the
            # same names, on its rows; the columns do not change
            other = arguments[0] if arguments else keywords.get("other")
            if isinstance(other, Table):
                step = Step(frame.module, node.lineno, "modified")
                names = [other.series] if other.series else list(other.cols)
                for name in names:
                    if name in table.cols and name in other.cols:
                        col = table.cols[name]
                        sources = versions_of([Ref(None, name, other.cols[name].heads)], col.heads)
                        advance(col, step, sources, simplify(frame.conds))
            return None
        if method in ("itertuples", "iterrows") and table.series is None:
            # The rows, followed as one row of the table; iterrows gives (index, row)
            with_index = method == "itertuples" and keywords.get("index", arguments[0] if arguments else True) is not False
            row = Row(copy.deepcopy(table.cols), list(table.extras), table.rest, table.index, with_index=with_index)
            return [row] if method == "itertuples" else [(index_values(table), row)]
        return UNKNOWN

    def polars_select(self, table: Table, method: str, node: ast.Call, frame: Frame) -> Table:
        """select(...) and with_columns(...) of polars. A positional argument names
        columns ("a", a list, pl.col("a")) or is an expression; a keyword argument
        gives a column: b="a" (column a, renamed b) or b=expression (column created
        from the columns of the expression). select keeps only the columns it names,
        with_columns adds or replaces them."""
        line = node.lineno
        here = Step(frame.module, line, "from")
        conds = simplify(frame.conds)
        new = Table(index=table.index) if method == "select" else table.copy()

        def computed(name: str, expression: ast.expr) -> Col:
            """A column given by an expression: modified if the expression reads the
            column of the same name, otherwise created from the columns it reads."""
            refs = lineage(expression, frame.env, table)
            before = heads_of(table, name)
            itself = any(ref.name == name and ref.heads == before for ref in refs)
            sources = versions_of(ref for ref in refs if not (ref.name == name and ref.heads == before))
            if itself:
                col = column_of(table, name)
                advance(col, Step(frame.module, line, "modified"), sources, conds)
                return col
            return new_col(name, Step(frame.module, line, "created"), sources, conds)

        def put(name: str, col: Col):
            """Puts a column in the result. with_columns: a column that the table has is
            replaced at its place, and is still there when the instruction does not run;
            a new column is only there under the conditions of the instruction."""
            if not (method == "with_columns" and name in table.cols):
                col.conds = simplify(tuple(frame.conds) + tuple(col.conds))
            col.name = name
            new.cols[name] = col

        for argument in node.args:
            starred = isinstance(argument, ast.Starred)
            expression = argument.value if starred else argument
            source, alias, chained = polars_expression(expression)
            if source is not None or alias is not None:
                if source is not None and not chained:  # pl.col("a") or pl.col("a").alias("b")
                    col = column_of(table, source)
                    if alias and alias != source:
                        rename(col, alias, here)
                else:  # pl.col("a") + 1, (...).alias("b"): named after its first column, or by alias
                    col = computed(alias or source, expression)
                put(alias or source, col)
                continue
            value = self.eval(argument.value if starred else argument, frame)
            names = names_of(value)
            if names is None:  # an expression whose name is not known
                new.extras.append(Extra("columns computed by an expression", simplify(frame.conds)))
                new.rest = new.rest or Step(frame.module, line, "created")
                continue
            for name, conds in names:
                if name is SPLICE:  # names that are not known: all the columns may be kept
                    for other, col in table.cols.items():
                        new.cols.setdefault(other, copy.deepcopy(col))
                    new.extras, new.rest = new.extras + list(table.extras), new.rest or table.rest
                    continue
                col = column_of(table, key_of(name))
                col.dyn = name if isinstance(name, Dyn) else col.dyn
                col.conds = simplify(tuple(col.conds) + tuple(conds))
                put(key_of(name), col)

        for keyword in node.keywords:
            if keyword.arg is None:  # **mapping
                new.extras.append(Extra("columns given by a mapping", simplify(frame.conds)))
                new.rest = new.rest or Step(frame.module, line, "created")
                continue
            name, value = keyword.arg, self.eval(keyword.value, frame)
            source, alias, chained = polars_expression(keyword.value)
            if isinstance(value, str) or (source is not None and not chained):
                # b = "a" or b = pl.col("a"): the column a, under the name b
                source = value if isinstance(value, str) else source
                col = column_of(table, source)
                if source != name:
                    rename(col, name, here)
            else:
                col = computed(name, keyword.value)
            put(name, col)
        return new

    # --- groups: groupby(...) followed by an aggregation

    def group_call(self, group: GroupBy, method: str, arguments: list, keywords: dict, frame: Frame, node: ast.Call):
        """A method called on the groups of a table (size, apply, agg, sum...): the
        table of the results, with the keys as index, or as first columns when as_index
        = False. as_index is only modelled for agg and the aggregation functions: size
        and apply put the keys in the index whatever its value, although size of pandas
        gives the keys as columns, followed by a column size, with as_index = False."""
        table = group.table
        step = Step(frame.module, node.lineno, "modified")
        keys = tuple(column_of(table, k) for k in group.keys)
        if method == "size":
            return Table(index=keys, series="")
        if method == "apply" and node.args:
            # apply(function) on each group: the columns of what the function returns,
            # with the keys added to the index
            selection = [group.selection] if isinstance(group.selection, str) else group.selection
            names = names_of(selection) if selection is not None else None
            part = select(table, names, step) if names else table.copy()
            function = node.args[0]
            if isinstance(function, ast.Lambda):
                inner = Frame(frame.module, frame.conds)
                inner.env = dict(frame.env)
                for parameter in function.args.args[:1]:
                    inner.env[parameter.arg] = part
                value = self.eval(function.body, inner)
            else:
                value = self.eval(function, frame)
                site = (frame.module, node.lineno)
                value = self.call(value, [part], {}, frame.conds, site) if isinstance(value, Function) else UNKNOWN
            if not isinstance(value, Table):
                return UNKNOWN
            value = value.copy()
            value.index = keys + tuple(value.index)
            return value
        if method in ("agg", "aggregate") and arguments and not group.polars:
            return self.aggregation(group, keys, arguments[0], frame, node)
        if method in ("agg", "aggregate") and keywords:
            # agg(name = expression): one column per keyword, as with polars and the named
            # aggregations of pandas
            new = Table()
            for keyword in node.keywords:
                if keyword.arg:
                    # agg(b = ("a", "sum")) of pandas, agg(b = pl.col("a").sum()) of polars
                    refs = lineage(keyword.value, frame.env, table)
                    if isinstance(keyword.value, ast.Tuple) and keyword.value.elts:
                        column = ast.Subscript(ast.Name("_", ast.Load()), keyword.value.elts[0])
                        refs += lineage(column, dict(frame.env, _=table))
                    created = Step(frame.module, node.lineno, "created")
                    new.cols[keyword.arg] = new_col(keyword.arg, created, versions_of(refs), simplify(frame.conds))
            if group.as_index:
                new.index = keys
            else:
                cols, new.cols = new.cols, {col.name: col for col in keys}
                new.cols.update(cols)
            return new
        if method in AGGREGATIONS:
            return self.aggregated(group, keys, step, frame)
        return UNKNOWN

    def aggregated(self, group: GroupBy, keys: tuple, step: Step, frame: Frame) -> Table:
        """The groups aggregated by a function (sum, mean...): the selected columns, or
        all the columns but the keys, under their names, with the keys as index, or as
        first columns (grouped)."""
        table = group.table
        selection = [group.selection] if isinstance(group.selection, str) else group.selection
        names = names_of(selection) if selection is not None else [(n, ()) for n in table.cols if n not in group.keys]
        new = select(table, [(n, c) for n, c in names or [] if n is not SPLICE], step)
        for col in new.cols.values():
            advance(col, step, conds=simplify(frame.conds))
        if selection is None:
            new.extras, new.rest = list(table.extras), table.rest
        new.series = group.selection if isinstance(group.selection, str) else None
        return self.grouped(group, keys, new)

    @staticmethod
    def grouped(group: GroupBy, keys: tuple, new: Table) -> Table:
        """The result of an aggregation, with the keys as index, or as its first columns
        (as_index = False)."""
        new.index = keys
        if not group.as_index:  # the keys stay columns
            cols, new.cols, new.index, new.series = new.cols, {col.name: col for col in keys}, (), None
            new.cols.update(cols)
        return new

    def aggregation(self, group: GroupBy, keys: tuple, spec, frame: Frame, node: ast.Call):
        """agg(spec) (or aggregate) of pandas on the groups of a table. A function
        ("mean", np.mean) gives the columns their aggregated values, under their names.
        A list of functions gives one column per column and per function, named (column,
        function); on a single column (df.groupby(k)["a"]), the columns are named after
        the functions. A dictionary {column: functions} gives the columns it names, under
        their names, or named (column, function) if one of them has a list of functions.
        The names made of two levels (a MultiIndex) cannot be written as names of
        columns: these columns are given as columns that the code does not name."""
        table = group.table
        conds = simplify(frame.conds)
        if isinstance(spec, Item):
            spec = spec.value
        if isinstance(spec, (str, Function)) or isinstance(node.args[0], (ast.Lambda, ast.Attribute)):
            # A function: by its name, of the repository, a lambda, np.mean...
            return self.aggregated(group, keys, Step(frame.module, node.lineno, "modified"), frame)
        if not isinstance(spec, (list, tuple, dict)):  # a value that is not known: the keys only
            new = Table(extras=[Extra("the columns computed by aggregation functions that are not known", conds)])
            new.rest = Step(frame.module, node.lineno, "created")
            return self.grouped(group, keys, new)

        series = isinstance(group.selection, str)
        if isinstance(spec, dict):
            if series or not all(isinstance(name, str) for name in spec):
                return UNKNOWN
            plan = list(spec.items())  # (column, functions)
        elif series:
            plan = [(group.selection, spec)]
        elif group.selection is not None:
            names = names_of(group.selection)
            if names is None or any(not isinstance(name, str) for name, _ in names):
                return UNKNOWN
            plan = [(name, spec) for name, _ in names]
        else:
            plan = [(name, spec) for name in table.cols if name not in group.keys]

        new = Table()
        two_levels = not series and any(isinstance(functions, (list, tuple)) for _, functions in plan)
        if two_levels:
            # Columns named (column, function)
            new.rest = Step(frame.module, node.lineno, "created")
            for name, functions in plan:
                functions = functions if isinstance(functions, (list, tuple)) else [functions]
                found = [statistic_name(function) for function in functions]
                text = ", ".join(f"`{found_name}`" for found_name in found if found_name)
                others = sum(found_name is None for found_name in found)
                if others:
                    text += (" and " if text else "") + f"{others} function{'s' if others > 1 else ''} whose name is not known"
                new.extras.append(Extra(f"one column (`{name}`, function) for each of the functions {text}", conds))
        elif series:
            # df.groupby(k)["a"].agg([...]): one column per function, computed from a
            created = Step(frame.module, node.lineno, "created")
            sources = column_of(table, group.selection).heads
            for function in spec:
                name = statistic_name(function)
                if name is None:
                    new.extras.append(Extra("columns named after functions whose names are not known", conds))
                    new.rest = new.rest or created
                else:
                    new.cols[name] = new_col(name, created, sources, conds)
        else:
            # {column: function}: the columns keep their names
            step = Step(frame.module, node.lineno, "modified")
            for name, _ in plan:
                col = column_of(table, name)
                advance(col, step, conds=conds)
                new.cols[name] = col
        if group.selection is None and not isinstance(spec, dict) and table.open:
            new.extras += list(table.extras)  # the columns of the table that are not known are aggregated too
            new.rest = new.rest or table.rest
        new.extras = merge_extras(new.extras)
        return self.grouped(group, keys, new)
