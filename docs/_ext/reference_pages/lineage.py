"""Writing the lineage of a column, and the marks of the HTML that docs/_static/hts.js
reads to show the columns and lineages of one household travel survey."""

from __future__ import annotations

import dataclasses
import itertools
import re

import column_tracer
from column_tracer import unique

from .markup import dynamic_text, link_names, source_link, stage_ref
from .model import Stage, Surveys


LINEAGE_LIMIT = 250  # items of the lineage of a column, beyond which its sources are not detailed
# Depth of the lists of the lineage: beyond, markdown-it (maxNesting) drops the end of the
# cell of the table, which already uses some levels of nesting
LINEAGE_DEPTH = 6


def names_text(names) -> str:
    """The names of columns as Markdown: `a`, `b`, and a text for the names given by the
    configuration (dynamic_text)."""
    return ", ".join(dynamic_text(name) if name.startswith("{") else f"`{name}`" for name in names)


# Marks of the HTML that docs/_static/hts.js reads: the surveys for which an item
# of a lineage (eqasim-hts) or a row of a table (eqasim-hts-row) is shown, when it is not
# shown for all of them, and the labels of the cases (eqasim-case), whose numbers
# (eqasim-case-number) it gives again among the cases that are shown
CASE_GROUP = re.compile(r' data-case="\d+"')
CASE_GROUPS = itertools.count(1)  # numbers of the groups of cases, different in all the pages
# Marks replaced once the lineage of a column is written: the place of an item (\2
# number \3), which becomes an anchor when a "see above" links to it (\4 number \5)
ANCHOR = re.compile("\2(\\d+)\3")
SEE = re.compile("\4(\\d+)\5")
ITEMS = itertools.count(1)  # numbers of the items, different in all the pages


def ordinal(number: int) -> str:
    """1st, 2nd, 3rd, 4th... 11th, 12th, 13th... 21st, 22nd, 23rd..."""
    suffix = "th" if number % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def name_prefix(name: str) -> str:
    """The name that starts the text of an item of a lineage ("`a`: "), if any."""
    return f"{name}: " if name else ""


def common_conds(routes) -> tuple:
    """The conditions of all the routes that lead to a case."""
    if not routes:
        return ()
    return tuple(cond for cond in routes[0].conds if all(cond in route.conds for route in routes))


def survey_mark(shown: frozenset, values: tuple, kind: str = "eqasim-hts") -> str:
    """The mark of an item of a lineage (or of a row of a table, according to kind)
    shown for some of the surveys only, which docs/_static/hts.js reads; "" when it is
    shown for all of them."""
    if set(values) <= shown:
        return ""
    return f'<span class="{kind}" data-hts="{" ".join(value for value in values if value in shown)}"></span>'


def same_text(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """The lines without the numbers of their groups of cases nor of their items, to
    compare their texts."""
    return [(depth, ANCHOR.sub("", CASE_GROUP.sub("", text))) for depth, text in lines]


def anchors(lines: list[tuple[int, str]]) -> list[int]:
    """The numbers of the items of lines that a "see above" can link to."""
    return [int(match.group(1)) for _, text in lines for match in ANCHOR.finditer(text)]


class Lineage:
    """Writes the lineage of a column (its column_tracer.Version states) as a
    Markdown list, going back from the column of the output file. Each item tells
    what happens to the column in a stage, the most recent first, the steps before
    being introduced by ←, and lists below it the columns it reads (those it is
    computed from, and those that select the rows it changes), each with its own
    lineage, down to the files they are read from, or to the places where they are
    computed from nothing else. When the column comes from several paths of the code
    (one per survey, the branches of an if...), each path has its own item. When a
    state has several previous states, they are listed below it, after the columns
    it reads, labelled "before (case 1 of 2)". The label
    of a case tells how the code leads to it rather than to the others
    (column_tracer.Route): the conditions of its path, and the table it is when
    several tables are put together.

    Each item is shown for the surveys (values of SURVEY_OPTION) for which the item it
    depends on is shown, and for which the stages it names are used.

    A state reached in several places is detailed once (the columns it reads, its
    previous states): the other places write its steps on one line followed
    by "see above", a link to the item that details it. This item is shown for all the
    surveys for which the link is shown; otherwise the state is detailed again."""

    def __init__(self, stages: dict[str, Stage], options: set[str], conds: tuple = (), surveys: Surveys | None = None):
        self.stages = stages
        self.options = options
        self.conds = conds  # conditions that are not repeated (those under which the column exists)
        self.count = 0  # items written so far, compared with LINEAGE_LIMIT
        self.surveys = surveys or Surveys()
        self.all = frozenset(self.surveys.values)
        self.places = {}  # id of a state -> [(number of an item that details it, surveys for which it is shown)]
        self.same = {}  # number of an item written the same way as another, which is kept -> number of the other

    def write(self, heads) -> list[str]:
        """The items of the lineage of a column, as (depth, text)."""
        lines = self.column(heads, 0, "", self.all)
        linked = set()

        def link(match) -> str:
            number = int(match.group(1))
            while number in self.same:
                number = self.same[number]
            linked.add(number)
            return f'<a class="eqasim-see" href="#lineage-{number}">see above</a>'

        def anchor(match) -> str:
            number = int(match.group(1))
            return f'<span class="eqasim-anchor" id="lineage-{number}"></span>' if number in linked else ""

        lines = [(depth, SEE.sub(link, text)) for depth, text in lines]
        return [(depth, ANCHOR.sub(anchor, text)) for depth, text in lines]

    def merge(self, lines: list[tuple[int, str]], kept: list[tuple[int, str]]) -> None:
        """Records that lines are written the same way as other lines (kept), which
        replace them: the links to their items go to those of the others."""
        for number, other in zip(anchors(lines), anchors(kept)):
            self.same[number] = other

    def shown(self, shown: frozenset, modules) -> frozenset:
        """The surveys for which an item is shown, from those of the item it depends on
        and the modules it names."""
        for module in modules:
            shown = shown & self.surveys.stages.get(module, self.all)
        return shown

    def exists(self, version) -> frozenset:
        """The surveys for which a state of a column exists: those for which its stage is
        used and, when it comes from other states (its previous states, the columns it is
        computed from), one of them exists. A state computed in a module shared by the
        surveys (data.hts.hts) from the column of one survey only exists for this survey."""
        known = self.surveys.states
        pending = [version]
        while pending:  # without recursion: the lineages can be long
            current = pending[-1]
            inputs = [state for state in (*current.previous, *current.sources) if id(state) not in known]
            if inputs:
                pending += inputs
                continue
            pending.pop()
            if id(current) in known:
                continue
            values = self.all if current.step is None else self.surveys.stages.get(current.step.module, self.all)
            if current.previous or current.sources:
                values &= frozenset().union(*(known[id(state)] for state in (*current.previous, *current.sources)))
            known[id(current)] = values
        return known[id(version)]

    def column(self, heads, depth: int, name: str, shown: frozenset, readers: dict | None = None) -> list[tuple[int, str]]:
        """The items of a column whose last states are heads, named by `name`. readers:
        for the columns that a step is computed from, the steps that read each state."""
        if not heads:
            return [(depth, survey_mark(shown, self.surveys.values) + name_prefix(name) + "not followed.")]
        files = self.files(heads) if len(heads) > 1 else ""
        if files:
            shown = self.shown(shown, [heads[0].step.module])
            return [(depth, survey_mark(shown, self.surveys.values) + name_prefix(name) + files)]
        return self.paths(heads, depth, name, shown, readers)

    def paths(self, versions, depth: int, name: str, shown: frozenset, readers: dict | None = None) -> list[tuple[int, str]]:
        """The items of the paths of the code that lead to a column: one item per path,
        labelled "`x` (case 1 of 3, when ...)", at the same depth (nesting them would
        make the lists too deep for Markdown). The paths written the same way are
        written once. The conditions given by the label are not repeated in the steps.

        The states of a column that steps are computed from are not always paths of the
        code to choose from: a step can read several states of a column (through several
        variables), and the consecutive steps of a chain can each read a different one.
        These states are then all read: their labels give the steps that read them."""
        routes = dict(column_tracer.routes_of(versions))  # empty when they are not known
        read = {}  # id of a state -> steps that read it, when the states are all read
        if not routes and readers:
            by_steps = {}  # the states read by the same steps, which may be paths of the code
            for version in versions:
                read[id(version)] = tuple(readers.get(id(version), ()))
                by_steps.setdefault(read[id(version)], []).append(version)
            for states in by_steps.values():
                routes.update(column_tracer.routes_of(states))
        written = []  # (lines, states written by them)
        for version in versions:
            known = common_conds(routes.get(id(version), ()))
            lines = self.chain(version, depth, "\1", shown, known)  # \1: the label, once the paths are known
            same = next((other for other in written if same_text(other[0]) == same_text(lines)), None)
            if same is None:
                written.append((lines, [version]))
            else:
                self.merge(lines, same[0])
                same[1].append(version)
        group = next(CASE_GROUPS) if len(written) > 1 else 0
        result = []
        for i, (lines, states) in enumerate(written):
            case = f"case {i + 1} of {len(written)}"
            # The lines that the label gives are followed by their module when it is not the
            # one that the item names first
            module = states[0].step.module if states[0].step is not None else None
            reason = ", ".join(text for text in (self.read(states, read, module), self.reason(states, routes, module)) if text)
            reason = f", {reason}" if reason else ""
            if len(written) == 1:
                label = name_prefix(name)
            elif name:
                label = (
                    f'{name}<span class="eqasim-case" data-case="{group}"> '
                    f'(<span class="eqasim-case-number">{case}</span>{reason})</span>: '
                )
            else:
                label = (
                    f'<span class="eqasim-case eqasim-case-alone" data-case="{group}">'
                    f'<span class="eqasim-case-number">{case.capitalize()}</span>{reason}: </span>'
                )
            (level, text), rest = lines[0], lines[1:]
            result.append((level, text.replace("\1: ", label, 1)))
            result += rest
        return result

    def read(self, states, read: dict, module: str | None) -> str:
        """The steps that read a case, when the cases are all read: "read at l. 12 of
        `data.hts.hts`", or "read at l. 11 of `data.hts.hts` (called at l. 40)" when the
        line runs several times (a function called twice), each run reading another
        case. The module is not given when it is `module`, the one of the item."""
        steps = sorted(set(step for state in states for step in read.get(id(state), ())), key=lambda step: step[1:])
        if not steps:
            return ""
        by_module = {}
        for where, line, run in steps:
            by_module.setdefault(where, []).append((line, run))
        texts = []
        for where, lines in by_module.items():
            if any(run for _, run in lines):
                # Each line alone, followed by its module (when it is not `module`), then by
                # its run: "l. 11 of `data.hts.hts` (called at l. 40)"
                texts += [self.line_links(where, [line], module) + (f" ({run})" if run else "") for line, run in lines]
            else:
                texts.append(self.line_links(where, [line for line, _ in lines], module))
        return "read at " + ", ".join(texts)

    def run(self, version, given: list) -> str:
        """Which run of its line gives a state, when the line gives several states of
        the chain (given, in the order of the code): the calls of functions that tell
        the runs apart, "called at l. 40", the innermost first, each one followed by the
        call that leads to it ("called at l. 5, from l. 191 of `data.hts.egt.cleaned`");
        "called directly" when the run goes through no call other than those that all
        the runs share; "2nd run" when the calls do not tell the runs apart. "" when the
        line runs once."""
        if len(given) < 2:
            return ""
        stacks = [other.calls for other in given]
        if len(set(stacks)) < len(stacks):
            return f"{ordinal(next(i + 1 for i, other in enumerate(given) if other is version))} run"
        shared = 0  # the first calls, which all the runs share
        while all(len(stack) > shared for stack in stacks) and len({stack[shared] for stack in stacks}) == 1:
            shared += 1
        texts, current = [], version.step.module
        for module, line in reversed(version.calls[shared:]):
            texts.append(self.line_links(module, [line], current))
            current = module
        return "called at " + ", from ".join(texts) if texts else "called directly"

    def reason(self, states, routes: dict, module: str | None) -> str:
        """How the code leads to a case (states written the same way) rather than to the
        others: the conditions of its paths and the tables put together that it is
        among. "" when this is not known, or when the case is reached whatever the
        conditions, without other tables. module: the one of the item, which is not
        given after the lines of the operations."""
        if any(id(state) not in routes for state in states):
            return ""
        by_conds = {}  # the routes with the same conditions together
        for route in column_tracer.merge_routes([route for state in states for route in routes[id(state)]]):
            by_conds.setdefault(tuple(cond for cond in route.conds if cond not in self.conds), []).append(route.parts)
        texts = []
        for conds, parts in by_conds.items():
            pieces = []
            if conds:
                # An alternative among others is put between parentheses: a and (b or c)
                texts_of = [
                    f"({cond.render()})" if cond.kind == "any" and not cond.negated and len(conds) > 1 else cond.render()
                    for cond in conds
                ]
                pieces.append("when " + link_names(" and ".join(texts_of), self.stages, self.options))
            if any(parts):
                pieces.append(self.parts(parts, module))
            texts.append(", ".join(pieces) or "whatever the conditions")
        return "" if texts == ["whatever the conditions"] else "; or ".join(texts)

    def parts(self, parts: list, module: str | None) -> str:
        """The tables put together that a case is among, on any of its routes (tuples of
        Part, the last operation first), the first operation first: "rows of `df_last` in
        `concat` (l. 57)", "rows of `fake_education(...)` in `concat` (l. 85), then of
        `df_education_locations` in `concat` (l. 64)". The later operations that only add
        rows to those of the case (df = pd.concat([df, df_missing]), the case being in
        df) are left out: the labels of the cases that they add give them. The routes
        that differ only by the line of their first operation are given once."""
        steps = {}  # route without the place of its first operation -> places of this operation
        for route in parts:
            while len(route) > 1 and route[0].index == 0:
                route = route[1:]
            if route:
                steps.setdefault((dataclasses.replace(route[-1], step=None), route[:-1]), []).append(route[-1].step)
        return " or ".join(
            ", ".join([self.part(first, places, True, module)] + [self.part(part, [part.step], False, module) for part in reversed(later)])
            for (first, later), places in steps.items()
        )

    def part(self, part, steps: list, first: bool, module: str | None) -> str:
        """One of the tables put together: "rows of `df_last` in `concat` (l. 57)", or
        "then of ..." after the operation before it. The module of the operation is
        given after its lines when it is not `module`, the one of the item: "(l. 64 of
        `synthesis.population.spatial.locations`)"."""
        by_module = {}
        for step in sorted(set(steps), key=lambda step: step.line):
            by_module.setdefault(step.module, []).append(step.line)
        links = ", ".join(self.line_links(where, lines, module) for where, lines in by_module.items())
        table = f"`{part.name}`" if part.name else f"the {ordinal(part.index + 1)} of the {part.count} tables"
        if part.operation == "concat":
            table = ("rows of " if first else "then of ") + table
        elif not first:
            table = "then " + table
        return f"{table} in `{part.operation}` ({links})"

    def files(self, heads) -> str:
        """The text of states that are all read by the same stage from files that are
        all known (the same columns read from several files), "" otherwise."""
        steps = [head.step for head in heads]
        if any(head.previous or step is None or step.kind != "read" or not step.detail for head, step in zip(heads, steps)):
            return ""
        if len({step.module for step in steps}) > 1:
            return ""
        files = ", ".join(f"`{step.detail[0]}` ({source_link(step.module, [step.line], self.stages)})" for step in steps)
        return f"{self.where(steps[0].module)}: read from the files {files}."

    def chain(self, head, depth: int, name: str, shown: frozenset, known: tuple = ()) -> list[tuple[int, str]]:
        """The items of a state and of the states before it, up to a state with several
        previous states. known: the conditions already given by the label of the case."""
        prefix = name_prefix(name)
        versions = [head]
        while len(versions[-1].previous) == 1:  # the states that follow each other, back to a branching or a beginning
            versions.append(versions[-1].previous[0])
        groups = []  # consecutive states of the same stage
        for version in versions:
            module = version.step.module if version.step is not None else None
            if groups and groups[-1][0] == module:
                groups[-1][1].append(version)
            else:
                groups.append((module, [version]))
        text = " ← ".join(self.group(module, group, known) for module, group in groups)
        end = versions[-1].previous
        shown = self.shown(shown, [module for module, _ in groups if module]) & self.exists(head)
        mark = survey_mark(shown, self.surveys.values)
        self.count += 1

        # The columns it is computed from, each once, in the order of the code, and the
        # steps that read each of their states: module, line, and which run of the line
        # when it runs several times (a function called twice), "" otherwise
        runs = {}  # (module, line) -> the states that it gives, in the order of the code
        for version in reversed(versions):
            if version.step is not None:
                runs.setdefault((version.step.module, version.step.line), []).append(version)
        inputs, readers = {}, {}
        for version in reversed(versions):
            for source in (*version.sources, *version.filters):
                inputs.setdefault(source.name, [])
                if source not in inputs[source.name]:
                    inputs[source.name].append(source)
                if version.step is not None:
                    run = self.run(version, runs[(version.step.module, version.step.line)])
                    readers.setdefault(id(source), []).append((version.step.module, version.step.line, run))

        # Details already written above, in an item shown for all the surveys of this one
        detailed = next((number for number, where in self.places.get(id(head), ()) if shown <= where), None)
        if detailed is not None and (inputs or len(end) > 1):
            return [(depth, f"{mark}{prefix}{text}, \4{detailed}\5.")]
        number = next(ITEMS)
        for version in versions:
            self.places.setdefault(id(version), []).append((number, shown))
        lines = [(depth, f"{mark}\2{number}\3{prefix}{text}.")]
        # The columns it is computed from, then the states before it when there are several,
        # are written below it; at the same depth when Markdown cannot nest the lists deeper
        below = depth + 1 if depth < LINEAGE_DEPTH else depth

        if inputs and self.count > LINEAGE_LIMIT:
            lines.append((below, f"{names_text(inputs)}: not detailed, the lineage being too long."))
            inputs = {}
        written = []  # (names, lines) of the columns it reads, those with the same single line together
        for source, heads in inputs.items():
            column = self.column(tuple(heads), below, "\0", shown, readers)  # \0: the names, once known
            if len(column) == 1 and written and len(written[-1][1]) == 1 and same_text(written[-1][1]) == same_text(column):
                self.merge(column, written[-1][1])
                written[-1][0].append(source)
            else:
                written.append(([source], column))
        for names, column in written:
            lines += [(at, text.replace("\0", names_text(names))) for at, text in column]
        if len(end) > 1:
            lines += self.paths(end, below, "before", shown)
        return lines

    def where(self, module: str | None) -> str:
        """The stage or module of a step, as a link to its reference; "not followed" for
        a state that the tracer could not follow."""
        if module is None:
            return "not followed"
        return stage_ref(module, self.stages, missing="")

    def line_links(self, where: str, lines: list[int], module: str | None) -> str:
        """Links to lines of the module `where`, one per line ("l. 12, l. 40"), followed
        by the module when it is not `module`, the one of the item: "l. 12 of
        `data.hts.hts`"."""
        links = ", ".join(source_link(where, [line], self.stages) for line in lines)
        return links + (f" of {self.where(where)}" if where != module else "")

    def group(self, module: str | None, versions: list, known: tuple = ()) -> str:
        """What happens to a column in a stage: the steps of consecutive states, the
        most recent first. Consecutive steps of the same kind, under the same
        conditions, are written together, with the columns read by any of them; the
        steps that read a file or that are returned by a function that is not followed
        must also have the same detail (the file, the function), and the renamings are
        never put together. known: conditions that are not repeated."""
        if module is None:
            return "not followed"
        runs = []
        for version in versions:
            step = version.step
            key = (step.kind, step.detail if step.kind in ("renamed", "read", "returned") else (), version.conds)
            if runs and runs[-1][0] == key and step.kind != "renamed":
                runs[-1][1].append(version)
            else:
                runs.append((key, [version]))
        pieces = []
        for (kind, detail, conds), run in runs:
            lines = [version.step.line for version in run]
            if kind == "from":
                lines = [line for line in lines if line]
                pieces.append("taken from a table that is not followed" if lines else "taken from its result, whose columns are not followed")
            elif kind == "read":
                pieces.append(f"read from the file `{detail[0]}`" if detail and detail[0] else "read from a file")
            elif kind == "returned":
                pieces.append(f"returned by `{detail[0]}`, which is not followed")
            elif kind == "renamed":
                pieces.append(f"renamed from `{detail[0]}`")
            else:
                names = unique(source.name for version in reversed(run) for source in version.sources)
                filters = unique(source.name for version in reversed(run) for source in version.filters)
                text = kind + (f" {'from' if kind == 'created' else 'with'} {names_text(names)}" if names else "")
                if filters:
                    text += f", on the rows selected by {names_text(filters)}"
                pieces.append(text)
            conds = [cond for cond in conds if cond not in self.conds and cond not in known]
            if conds:
                pieces[-1] += " when " + link_names(" and ".join(cond.render() for cond in conds), self.stages, self.options)
            link = source_link(module, lines, self.stages)
            if link:
                pieces[-1] += f" ({link})"
        return f"{self.where(module)}: " + ", ".join(pieces)


def lineage_text(items: list[tuple[int, str]], indent: str = "    ") -> str:
    """The lineage of a column in a cell of a list table: on one line when it is a
    single item, otherwise as a list that the reader unfolds."""
    if len(items) == 1:
        return f"\n{indent}*In the code:* {items[0][1]}\n"
    lines = "".join(f"{indent}{'  ' * depth}- {text}\n" for depth, text in items)
    return f"\n{indent}<details><summary><em>In the code</em></summary>\n\n{lines}\n{indent}</details>\n"
