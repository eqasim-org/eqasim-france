"""Operations on the tables, as lists of columns: selection, concat, merge, alternatives
of a variable, and the columns that a value is computed from."""

from __future__ import annotations

import copy
from typing import NamedTuple

from .conditions import any_of, simplify
from .routes import Part, Route, gather
from .values import (
    MISSING, SPLICE, UNKNOWN, Col, Config, Derived, Dyn, Extra, Item, Step, Table, Test, Unknown, leaf,
    rename,
)


def merge_extras(extras: list) -> list:
    """The columns that are not known, once per text: when the same columns can come
    from several paths of the code, only the conditions common to all are kept."""
    merged = {}
    for extra in extras:
        if extra.text in merged:
            kept = merged[extra.text]
            kept.conds = tuple(c for c in kept.conds if c in extra.conds)
        else:
            merged[extra.text] = Extra(extra.text, tuple(extra.conds))
    return list(merged.values())


class Ref(NamedTuple):
    """A column read by an instruction: the variable of its table (None if it is not
    known), its name, its last states, and whether it only selects rows (df[f],
    df.loc[f, "a"]) instead of giving values."""

    owner: str | None
    name: str
    heads: tuple
    filter: bool = False


def versions_of(refs, exclude: tuple = ()) -> tuple:
    """The states of the columns read, each once, without those of `exclude`."""
    result, seen = [], {id(version) for version in exclude}
    for ref in refs:
        for version in ref.heads:
            if id(version) not in seen:
                seen.add(id(version))
                result.append(version)
    return tuple(result)


def split_refs(refs) -> tuple:
    """The states of the columns that give values, and of those that only select rows."""
    sources = versions_of(ref for ref in refs if not ref.filter)
    return sources, versions_of((ref for ref in refs if ref.filter), sources)


def column_of(table: "Table", name: str) -> "Col":
    """A copy of a column of a table; for a column that the table does not have, the
    column of the part of the table that is not known, which it comes from."""
    if name in table.cols:
        return copy.deepcopy(table.cols[name])
    return Col(name, (leaf(name, table.rest),))


def heads_of(table: "Table", name: str) -> tuple:
    """The last states of a column of a table, also when it is among the columns that
    are not known (it then comes from where they come from) or in the index."""
    if name in table.cols:
        return table.cols[name].heads
    for col in table.index:
        if col.name == name:
            return col.heads
    return (leaf(name, table.rest),)


def value_refs(value) -> list:
    """The columns that a value is computed from: those of a Derived value or of a
    mask, the column of a series, the columns of the items of a list or dictionary."""
    if isinstance(value, Item):
        value = value.value
    if isinstance(value, Derived):
        return [Ref(None, v.name, (v,)) for v in value.sources] + [Ref(None, v.name, (v,), True) for v in value.filters]
    if isinstance(value, Test):
        return [Ref(None, version.name, (version,)) for version in value.sources]
    if isinstance(value, Table) and value.series is not None:
        cols = [value.cols[value.series]] if value.series in value.cols else list(value.cols.values())
        cols = cols or list(value.index)  # df.groupby(keys).size(): counts by the keys
        return [Ref(None, col.name, col.heads) for col in cols]
    if isinstance(value, (list, tuple)):
        return [ref for item in value for ref in value_refs(item)]
    if isinstance(value, dict):
        return [ref for item in value.values() for ref in value_refs(item)]
    return []


def derive(values) -> object:
    """A Derived value with the sources of the given values, UNKNOWN if they have none."""
    return derived([ref for value in values for ref in value_refs(value)])


def derived(refs: list) -> object:
    """A Derived value computed from the columns read, UNKNOWN if there are none."""
    sources, filters = split_refs(refs)
    return Derived(sources, filters) if sources or filters else UNKNOWN


def column_order(tables: list) -> list[str]:
    """The order of the columns of several tables (alternatives, or files of the same
    table): those of the first table, each column of the other tables being placed
    after the column that precedes it there, and after the columns that this table
    does not have (a column renamed in one alternative, the first column of each of
    several files)."""
    order = []
    for table in tables:
        position = 0
        for name in table.cols:
            if name in order:
                position = order.index(name) + 1
            else:
                while position < len(order) and order[position] not in table.cols:
                    position += 1
                order.insert(position, name)
                position += 1
    return order


def merge_alternatives(alternatives: list):
    """Merges the values that a variable can have: [(conditions, value)]. One of the
    alternatives always holds (branches of an if, stages of an alias, returns)."""
    alternatives = [(conds, value) for conds, value in alternatives if value is not MISSING]
    if not alternatives:
        return MISSING
    values = [value for _, value in alternatives]
    first = values[0]
    if all(value is first for value in values):
        return first

    if all(isinstance(value, tuple) for value in values) and len({len(value) for value in values}) == 1:
        return tuple(
            merge_alternatives([(conds, value[i]) for conds, value in alternatives]) for i in range(len(first))
        )

    if any(isinstance(value, Table) for value in values) and all(isinstance(v, (Table, Unknown)) for v in values):
        tables = [(conds, value) for conds, value in alternatives if isinstance(value, Table)]
        result = Table(index=tables[0][1].index, series=tables[0][1].series)

        order = column_order([table for _, table in tables])
        # The conditions that tell the alternatives apart, for the routes of the states
        common = [c for c in alternatives[0][0] if all(c in conds for conds, _ in alternatives)]
        own = lambda conds: tuple(c for c in simplify(conds) if c not in common)  # noqa: E731

        for name in order:
            holders = [(c, t.cols[name]) for c, t in tables if name in t.cols]
            col = copy.deepcopy(holders[0][1])
            # Alternatives without the column: those whose columns are all known do not
            # have it; the others may have it
            without = [c for c, t in tables if name not in t.cols and not t.open]
            maybe = [(c, t.rest) for c, t in tables if name not in t.cols and t.open]
            maybe += [(c, v.step) for c, v in alternatives if isinstance(v, Unknown)]
            paths = [(other.heads, Route(own(c))) for c, other in holders]
            paths += [((leaf(name, step),), Route(own(c))) for c, step in maybe if step is not None and step.module]
            col.heads = gather(paths)
            if not without:  # the column may be in every alternative
                col.conds = any_of([other.conds for _, other in holders] + [() for _ in maybe])
            else:
                col.conds = any_of([tuple(c) + tuple(other.conds) for c, other in holders] + [tuple(c) for c, _ in maybe])
            result.cols[name] = col

        for conds, table in tables:
            for extra in table.extras:
                result.extras.append(Extra(extra.text, simplify(tuple(conds) + tuple(extra.conds))))
            result.rest = result.rest or table.rest
        for conds, value in alternatives:
            if isinstance(value, Unknown):
                result.extras.append(Extra("the columns of a table that is not known", simplify(conds)))
                result.rest = result.rest or value.step or Step("", 0, "from")
        result.extras = merge_extras(result.extras)
        return result

    if all(isinstance(value, list) for value in values) and len(values) == 2:
        (conds_a, a), (conds_b, b) = alternatives
        if a == b:
            return a
        if a[: len(b)] == b:  # items were added to the list in the first alternative
            return b + [wrap(item, conds_a) for item in a[len(b) :]]
        if b[: len(a)] == a:
            return a + [wrap(item, conds_b) for item in b[len(a) :]]

    known = [value for value in values if not isinstance(value, Unknown)]
    if not known and any(isinstance(value, Derived) for value in values):
        return derive(values)  # values computed from columns in each alternative
    return known[-1] if known else first


def wrap(item, conds):
    """An item added to a list under conditions (Item), the item itself when there are
    none."""
    if not conds:
        return item
    if isinstance(item, Item):
        return Item(item.value, simplify(tuple(conds) + tuple(item.conds)))
    return Item(item, simplify(conds))


def names_of(value) -> list | None:
    """Turns the value of a list of column names into [(name or Dyn or SPLICE, conditions)]."""
    if isinstance(value, (str, Dyn)):
        value = [value]
    if isinstance(value, Config):
        value = [Dyn(value.option)]
    if not isinstance(value, (list, tuple)):
        return None
    result = []
    for item in value:
        conds = ()
        if isinstance(item, Item):
            item, conds = item.value, item.conds
        if isinstance(item, Config):
            item = Dyn(item.option)
        if isinstance(item, (str, Dyn)) or item is SPLICE:
            result.append((item, conds))
        else:
            result.append((SPLICE, conds))
    return result


def key_of(name) -> str:
    """The name of a column in a table: the name itself, or {option} for the names given
    by the configuration (Dyn)."""
    return name.name if isinstance(name, Dyn) else name


def select(table, names: list, here: Step) -> Table:
    """The table restricted to the given columns: table[[...]]."""
    if isinstance(table, Unknown):
        table = Table(rest=table.step or Step(here.module, here.line, "from"))
    result = Table(index=table.index)
    for name, conds in names:
        if name is SPLICE:  # some of the other columns, which ones is not known: keep them all
            for other, col in table.cols.items():
                result.cols.setdefault(other, copy.deepcopy(col))
            result.extras, result.rest = list(table.extras), table.rest
            continue
        key = key_of(name)
        col = column_of(table, key)  # possibly of the unknown part of the table (or one that the tracer missed)
        if isinstance(name, Dyn) and key not in table.cols:
            col.dyn = name
        col.conds = simplify(tuple(col.conds) + tuple(conds))
        result.cols[key] = col
    return result


def union(tables: list, here: Step, operation: str, conds: list | None = None, names: list | None = None) -> Table:
    """The columns of several tables put together by an operation (concat, join...).
    For the routes of the states of the columns: conds, the conditions under which each
    table is among them (added to a list in an if), and names, how the code names them."""
    result = Table()
    indexes = {tuple(col.name for col in table.index) for table in tables if isinstance(table, Table)}
    paths = {}  # name of a column -> [(states, route)]
    for i, table in enumerate(tables):
        if isinstance(table, Table):
            for name, col in table.cols.items():
                part = Part(here, operation, i, len(tables), names[i] if names else "")
                route = Route(tuple(conds[i]) if conds else (), (part,))
                if name not in result.cols:
                    result.cols[name] = copy.deepcopy(col)
                paths.setdefault(name, []).append((col.heads, route))
            result.extras += copy.deepcopy(table.extras)
            result.rest = result.rest or table.rest
            if len(indexes) == 1:  # tables with different indexes give an index that is not known
                result.index = result.index or table.index
        else:
            step = table.step if isinstance(table, Unknown) else None
            result.extras.append(Extra("the columns of a table that is not known"))
            result.rest = result.rest or step or Step(here.module, here.line, "from")
    for name, found in paths.items():
        if len(found) > 1:
            result.cols[name].heads = gather(found)
    result.extras = merge_extras(result.extras)
    return result


def merge(left, right, on, suffixes, here: Step, operation: str = "merge"):
    """Two tables joined on keys (pd.merge, join of polars, spatial joins: operation):
    the columns of both tables, the columns that are in both without being keys
    getting a suffix (suffixes: of the left and of the right table, "" for none). on:
    the keys, the columns that are in both tables when it is None. When one of the
    tables is not known, the union of their columns (UNKNOWN when neither is)."""
    if not isinstance(left, Table) or not isinstance(right, Table):
        if not isinstance(left, Table) and not isinstance(right, Table):
            return UNKNOWN
        return union([left, right], here, operation)
    # Without "on", the keys are the columns that are in both tables
    keys = [name for name in left.cols if name in right.cols]
    if on is not None:
        keys = [key_of(name) for name, _ in names_of(on) or [] if name is not SPLICE]
    result = Table(index=left.index)
    for side, other, suffix in ((left, right, suffixes[0]), (right, left, suffixes[1])):
        for name, col in side.cols.items():
            if name in other.cols and name not in keys:
                col = copy.deepcopy(col)
                if suffix:
                    rename(col, name + suffix, here)
                result.cols[name + suffix] = col
            elif name in result.cols:
                pass  # a key: the column of the left table
            else:
                result.cols[name] = copy.deepcopy(col)
        result.extras += copy.deepcopy(side.extras)
        result.rest = result.rest or side.rest
    return result
