"""What leads to each of the states that a column can be in (Route): the conditions of its
path of the code, and the tables put together that it is among (Part)."""

from __future__ import annotations

from dataclasses import dataclass

from .conditions import either, impossible, reduce
from .values import Step, ancestors, prune


@dataclass(frozen=True)
class Part:
    """One of the tables that an operation puts together (concat, join...), whose
    rows are all kept."""

    step: Step  # where the operation is
    operation: str  # concat, join, merge...
    index: int  # position of the table among those put together, from 0
    count: int  # number of tables put together
    name: str = ""  # how the code names the table (df_last, fake_education(...)), "" if it does not


@dataclass(frozen=True)
class Route:
    """How the code leads to one of the states that a column can be in at some point
    (a case of its lineage): the conditions under which the path that leads to it is
    taken rather than the other ones (branch of an if, return of a function, stage
    chosen in configure), and the tables put together (Part) that it is the column
    of, the last operation first. Only the conditions that tell the paths apart are
    kept: those under which all of them run are left out."""

    conds: tuple = ()
    parts: tuple = ()


ROUTE = Route()

# The routes of the states that a column can be in at some point of the code, when
# there are several: set of the ids of the states -> (states, {id of a state: tuple of
# the routes that lead to it, any of them}). The states are kept so that their ids are
# not given to other objects. Filled by gather, emptied by the tracer, read by routes_of.
CASES: dict = {}


def routes_of(heads) -> dict:
    """The routes of each of the states that a column can be in: id of a state ->
    tuple of Route. Empty when they are not known."""
    entry = CASES.get(frozenset(id(head) for head in heads))
    return entry[1] if entry is not None else {}


def merge_routes(routes) -> tuple:
    """The routes that lead to a state, without those that cannot be taken: those that
    go through the same tables put together are merged, the state being reached under
    any of their conditions, and so are a route on which the state is the first of the
    tables put together (df = pd.concat([df, other]) under a condition) and the route
    that skips this operation: the state is there in both cases, what tells it apart
    is in the other routes."""
    routes = [Route(reduce(route.conds), route.parts) for route in routes]
    routes = [route for route in routes if not impossible(route.conds)] or list(routes)
    while True:
        by_parts = {}
        for route in routes:
            by_parts.setdefault(route.parts, []).append(route.conds)
        merged = [Route(reduce(either(conds)), parts) for parts, conds in by_parts.items()]
        routes = [route for route in merged if not impossible(route.conds)] or merged
        first = next((
            (route, other) for route in routes if route.parts and route.parts[0].index == 0
            for other in routes if other.parts == route.parts[1:]
        ), None)
        if first is None:
            return tuple(routes)
        route, other = first
        routes = [r for r in routes if r is not route and r is not other] + [Route(either([route.conds, other.conds]), other.parts)]


def gather(paths) -> tuple:
    """The states of a column that several paths of the code lead to. paths is
    [(states, route)]: the states that a path leads to, and the route of this path (its
    conditions, the table it is among those put together), which comes before the
    routes of these states when they are already several. A state that all the paths
    lead to does not get their routes, which do not tell it apart. Returns the states,
    without those that lead to another one (the state before a change made in one
    branch of an if, whose routes go to the changed state), and records their routes."""
    states, reached = [], {}  # id of a state -> {route of the state: indices of the paths that lead to it}
    for i, (heads, _) in enumerate(paths):
        known = routes_of(heads)
        for head in heads:
            if all(head is not state for state in states):
                states.append(head)
            for own in known.get(id(head), (ROUTE,)):
                found = reached.setdefault(id(head), {}).setdefault(own, [])
                if i not in found:
                    found.append(i)
    heads = prune(states)
    if len(heads) < 2:
        return heads
    kept = {id(head) for head in heads}
    for state in states:
        if id(state) not in kept:
            for head in heads:
                if id(state) in ancestors(head):
                    for own, indices in reached[id(state)].items():
                        found = reached[id(head)].setdefault(own, [])
                        found += [i for i in indices if i not in found]
    routes = {}
    for head in heads:
        found = []
        for own, indices in reached[id(head)].items():
            if len(indices) == len(paths):
                found.append(own)
            else:
                found += [Route(paths[i][1].conds + own.conds, paths[i][1].parts + own.parts) for i in indices]
        routes[id(head)] = merge_routes(found)
    CASES[frozenset(kept)] = (heads, routes)
    return heads
