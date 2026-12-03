"""Operations on the conditions on the configuration (Cond): simplifying them, combining
alternatives, telling whether they hold for a value of an option."""

from __future__ import annotations

from .values import NEVER, Cond, unique


def simplify(conds) -> tuple:
    """Removes the repeated conditions, and the "option is not a" conditions of an
    elif chain when "option is b" holds."""
    conds = unique(conds)
    equal = {cond.option for cond in conds if cond.kind == "eq" and not cond.negated}
    return tuple(c for c in conds if not (c.kind == "eq" and c.negated and c.option in equal))


def any_of(alternatives: list) -> tuple:
    """Conditions under which at least one of the alternatives (tuples of conditions) holds."""
    alternatives = [simplify(conds) for conds in alternatives]
    common = tuple(c for c in alternatives[0] if all(c in conds for conds in alternatives))
    rests = unique(tuple(c for c in conds if c not in common) for conds in alternatives)
    if any(not rest for rest in rests):
        return common
    if len(rests) == 2 and len(rests[0]) == len(rests[1]) == 1 and rests[0][0] == rests[1][0].negate():
        return common
    # (a and b) or c: parentheses around the alternatives made of several conditions
    text = " or ".join(
        f"({' and '.join(c.render() for c in rest)})" if len(rest) > 1 else rest[0].render() for rest in rests
    )
    return common + (Cond("any", text=text, alternatives=tuple(rests)),)


def holds(conds, option: str, value) -> bool | None:
    """Whether conditions hold when an option has a value: True, False, or None when
    it depends on other options or on the data."""

    def one(cond: Cond) -> bool | None:
        if cond.kind == "never":
            result = False
        elif cond.kind == "eq" and cond.option == option:
            result = cond.value == value
        elif cond.kind == "any" and cond.alternatives:
            result = either(all_of(alternative) for alternative in cond.alternatives)
        else:
            return None
        return (not result if result is not None else None) if cond.negated else result

    def all_of(conds) -> bool | None:
        results = [one(cond) for cond in conds]
        return False if False in results else (None if None in results else True)

    def either(results) -> bool | None:
        results = list(results)
        return True if True in results else (None if None in results else False)

    return all_of(conds)


def either(alternatives: list) -> tuple:
    """The conditions under which one of the alternatives (tuples of conditions) holds,
    as any_of, once simplified: a or (not a and b) is a or b, a or not a always holds."""
    alternatives = unique(simplify(conds) for conds in alternatives)
    common = tuple(c for c in alternatives[0] if all(c in conds for conds in alternatives))
    rests = unique(tuple(c for c in conds if c not in common) for conds in alternatives)
    while True:
        alone = [rest[0] for rest in rests if len(rest) == 1]
        if any(not rest for rest in rests) or any(c.negate() in alone for c in alone):
            return common
        simpler = unique(tuple(c for c in rest if len(rest) == 1 or c.negate() not in alone) for rest in rests)
        if simpler == rests:
            return any_of([common + rest for rest in rests])
        rests = simpler


def impossible(conds) -> bool:
    """Whether conditions on the configuration contradict each other (the tests of the
    data are not compared: the same text can test different values)."""
    for cond in conds:
        if cond.kind == "never" or (cond.kind in ("set", "eq", "in", "item") and cond.negate() in conds):
            return True
        if cond.kind == "eq" and not cond.negated and any(
            other.kind == "eq" and not other.negated and other.option == cond.option and other.value != cond.value
            for other in conds
        ):
            return True
    return False


def reduce(conds) -> tuple:
    """The conditions without the alternatives (of an "any" condition) that the other
    conditions exclude: a and (b or (c and not a)) is a and b."""
    conds = simplify(conds)
    result = []
    for cond in conds:
        if cond.kind == "any" and not cond.negated and cond.alternatives:
            others = tuple(other for other in conds if other is not cond)
            kept = [alternative for alternative in cond.alternatives if not impossible(others + tuple(alternative))]
            if not kept:
                return NEVER
            if len(kept) < len(cond.alternatives):
                result += [c for c in any_of(kept) if c not in others]
                continue
        result.append(cond)
    return simplify(result)
