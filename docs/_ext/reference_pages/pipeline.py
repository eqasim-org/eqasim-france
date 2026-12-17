"""Reading the code of the stages and of the utility modules, without running it: their
docstrings, and what their ``configure`` function declares (dependencies, options)."""

from __future__ import annotations

import ast
import re
from functools import lru_cache
from pathlib import Path

from column_tracer import module_path

from .model import Dependency, Option, Stage, Utility
from .settings import STAGE_ROOTS


@lru_cache(maxsize=None)
def parse(path: Path) -> ast.Module:
    """The syntax tree of a Python file, read once."""
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


@lru_cache(maxsize=None)
def code_names(path: Path) -> frozenset[str]:
    """The string constants and the keyword argument names of a module: the names that
    its code can give to the columns of a table."""
    names = set()
    for node in ast.walk(parse(path)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            names.add(node.value)
        elif isinstance(node, ast.keyword) and node.arg:
            names.add(node.arg)
    return frozenset(names)


def functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    """The functions defined at the top of a module, by name."""
    return {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


def read_stages(repository: Path) -> dict[str, Stage]:
    """The stages of the folders of STAGE_ROOTS (the modules that define execute), by
    name, with the dependencies given by templates resolved."""
    stages = {}
    for root in STAGE_ROOTS:
        for path in sorted((repository / root).rglob("*.py")):
            stage = read_stage(repository, path)
            if stage is not None:
                stages[stage.name] = stage
    for stage in stages.values():
        resolve_patterns(stage, stages)
    return stages


def resolve_patterns(stage: Stage, names) -> None:
    """Turns the calls whose name is built from a template into conditional
    dependencies on the stages that the template can name. A template that names no
    stage stays a computed name."""
    for pattern, alias, call in stage.patterns:
        matches = sorted(name for name in names if re.fullmatch(pattern, name))
        if not matches:
            stage.dynamic.append(call)
        for name in matches:
            if name not in stage.dependencies:
                stage.dependencies[name] = Dependency(name, True, alias)
    stage.patterns.clear()


def read_stage(repository: Path, path: Path) -> Stage | None:
    """The stage that a module defines, None if it has no execute function."""
    tree = parse(path)
    if "execute" not in functions(tree):
        return None

    relative = path.relative_to(repository)
    parts = list(relative.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()

    stage = Stage(".".join(parts), relative.as_posix(), ast.get_docstring(tree), writes_output(tree))
    read_configure(repository, stage, path, conditional=False, visited=set())
    return stage


# The utility modules, read by generate(): stage_ref and link_names link to them too
UTILITIES: dict[str, Utility] = {}


def read_utilities(repository: Path) -> dict[str, Utility]:
    """Reads the modules of the folders of stages that are not stages, with the
    modules that import them and the options and included modules of their configure
    function. The stages that this function declares are not documented with the
    module: they are dependencies of the stages that call it, listed with them."""
    modules = {}  # name -> (path, tree) of every module of the folders of stages
    for root in STAGE_ROOTS:
        for path in sorted((repository / root).rglob("*.py")):
            relative = path.relative_to(repository)
            parts = list(relative.with_suffix("").parts)
            if parts[-1] != "__init__":  # __init__.py not handled, see the docstring of reference_generator.py
                modules[".".join(parts)] = (path, parse(path))

    utilities = {}
    for name, (path, tree) in modules.items():
        if "execute" not in functions(tree):
            relative = path.relative_to(repository).as_posix()
            utility = Utility(name, relative, ast.get_docstring(tree), writes_output(tree))
            read_configure(repository, utility, path, conditional=False, visited=set())
            utilities[name] = utility
    for name, (_, tree) in modules.items():
        for imported in sorted(imported_modules(tree, name)):
            if imported in utilities and imported != name and name not in utilities[imported].importers:
                utilities[imported].importers.append(name)
    return utilities


def imported_modules(tree: ast.Module, module: str) -> set[str]:
    """The names that the imports of a module refer to: the imported modules, and the
    objects imported from modules with the module itself (data.hts.hts.check and
    data.hts.hts for from data.hts.hts import check). Relative imports are resolved."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:  # from .format import ..., relative to the package of the module
                package = module.split(".")[: -node.level]
                base = ".".join(package + ([base] if base else []))
            names.add(base)
            names |= {f"{base}.{alias.name}" for alias in node.names}
    return names


def writes_output(tree: ast.Module) -> bool:
    """Whether the module reads the output_path option outside of configure and validate."""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("configure", "validate"):
            continue
        for child in ast.walk(node):
            if context_method(child) == "config" and literal(argument(child, 0, "option")) == "output_path":
                return True
    return False


def read_imports(tree: ast.Module) -> dict[str, str]:
    """Maps the names bound by the absolute imports at the top of a module to what they
    import: a module, or an object of a module (a.b.c for from a.b import c). The
    relative imports are left out."""
    imports = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                imports[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return imports


# For these nodes, the guard is always evaluated but the other parts only sometimes.
GUARDS = {ast.If: "test", ast.IfExp: "test", ast.While: "test", ast.For: "iter"}


def read_configure(
    repository: Path, stage: Stage, path: Path, conditional: bool, visited: set, bindings: dict | None = None
):
    """Records in stage what the configure function of a module declares, following the
    calls to the configure functions of other modules of the repository. conditional:
    whether the call that leads there runs under conditions only. visited: the modules
    already read, with their bindings. bindings: the string values that the caller
    passes to the parameters of the function."""
    bindings = bindings or {}
    key = (path, tuple(sorted(bindings.items())))
    if key in visited:
        return
    visited.add(key)
    tree = parse(path)
    configure = functions(tree).get("configure")
    if configure is None:
        return
    imports = read_imports(tree)

    def visit(node: ast.AST, conditional: bool):
        guard = GUARDS.get(type(node))
        if guard is not None:
            visit(getattr(node, guard), conditional)
            for name, value in ast.iter_fields(node):
                if name != guard:
                    for child in value if isinstance(value, list) else [value]:
                        if isinstance(child, ast.AST):
                            visit(child, True)
            return

        method = context_method(node)
        if method is not None:
            record(stage, node, method, conditional, bindings)

        included = included_module(node, imports)
        target = None if included is None else module_path(repository, included)
        if target is not None:
            if included not in stage.includes:
                stage.includes.append(included)
            read_configure(repository, stage, target, conditional, visited, call_bindings(node, target, bindings))

        for child in ast.iter_child_nodes(node):
            visit(child, conditional)

    for statement in configure.body:
        visit(statement, conditional)


def context_method(node: ast.AST) -> str | None:
    """The method called, "stage" or "config", if the node is context.stage(...) or
    context.config(...); None otherwise."""
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "context"
        and node.func.attr in ("stage", "config")
    ):
        return node.func.attr
    return None


def included_module(node: ast.AST, imports: dict[str, str]) -> str | None:
    """The module whose configure function the node calls (java.configure(context)),
    None if it is not such a call."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "configure":
        name = ast.unparse(node.func.value)
        return imports.get(name, name)
    return None


def argument(call: ast.Call, position: int, keyword: str) -> ast.expr | None:
    """An argument of a call, given by its position or by its keyword; None if it is not
    given."""
    if len(call.args) > position:
        return call.args[position]
    for item in call.keywords:
        if item.arg == keyword:
            return item.value
    return None


def literal(node: ast.expr | None):
    """The value of a constant, None for the other expressions."""
    return node.value if isinstance(node, ast.Constant) else None


def string_value(node: ast.expr | None, bindings: dict[str, str]) -> str | None:
    """The value of a string constant, or of a parameter that the caller sets to one."""
    if isinstance(node, ast.Name):
        return bindings.get(node.id)
    value = literal(node)
    return value if isinstance(value, str) else None


def call_bindings(call: ast.Call, target: Path, bindings: dict[str, str]) -> dict[str, str]:
    """The string values that a call like bootstrapping.configure(context, "a.stage")
    gives to the parameters of the configure function of the called module. The
    parameters that the function assigns are left out: their value can change."""
    configure = functions(parse(target)).get("configure")
    if configure is None:
        return {}
    parameters = [item.arg for item in configure.args.posonlyargs + configure.args.args]
    assigned = {
        node.id for node in ast.walk(configure) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }
    values = dict(zip(parameters, call.args))
    values.update({item.arg: item.value for item in call.keywords if item.arg})
    result = {}
    for name, node in values.items():
        value = string_value(node, bindings)
        if value is not None and name not in assigned:
            result[name] = value
    return result


NAME_PART = "[a-z0-9_]+"  # what a replacement field stands for in a stage name


def name_pattern(node: ast.expr | None, bindings: dict[str, str]) -> str | None:
    """A regular expression for a name built from a string with replacement fields,
    like "a.b.{}".format(x), f"a.b.{x}", "a.b.%s" % x or "a.b." + x, where each field
    stands for one part of the dotted name. None if the name has no fixed part."""

    def pieces(node) -> list:  # strings for the fixed parts, None for the fields
        value = string_value(node, bindings)
        if value is not None:
            return [value]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            template = string_value(node.func.value, bindings)
            if template is not None:
                parts = re.split(r"\{[^{}]*\}", template)
                return [item for part in parts for item in (part, None)][:-1]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            template = string_value(node.left, bindings)
            if template is not None:
                parts = re.split(r"%[sd]", template)
                return [item for part in parts for item in (part, None)][:-1]
        if isinstance(node, ast.JoinedStr):
            return [value.value if isinstance(value, ast.Constant) else None for value in node.values]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return pieces(node.left) + pieces(node.right)
        return [None]

    parts = pieces(node)
    if not any(parts):
        return None
    return "".join(NAME_PART if part is None else re.escape(part) for part in parts)


def record(stage: Stage, call: ast.Call, method: str, conditional: bool, bindings: dict[str, str]):
    """Records a call to context.stage or context.config of a configure function: a
    dependency or an option of the stage, or a name that is computed (dynamic) or built
    from a template (patterns)."""
    # Signatures in synpp: stage(descriptor, config, alias) and config(option, default, volatile)
    descriptor = argument(call, 0, "descriptor" if method == "stage" else "option")
    name = string_value(descriptor, bindings)
    if name is None:
        pattern = name_pattern(descriptor, bindings) if method == "stage" else None
        if pattern is None:
            stage.dynamic.append(ast.unparse(call))
        else:
            stage.patterns.append((pattern, literal(argument(call, 2, "alias")), ast.unparse(call)))
        return

    if method == "stage":
        alias = literal(argument(call, 2, "alias"))
        previous = stage.dependencies.get(name)
        if previous is None:
            stage.dependencies[name] = Dependency(name, conditional, alias)
        else:
            previous.conditional = previous.conditional and conditional
            previous.alias = previous.alias or alias
        return

    default = argument(call, 1, "default")
    default = None if default is None else ast.unparse(default)
    volatile = literal(argument(call, 2, "volatile")) is True
    previous = stage.options.get(name)
    if previous is None:
        stage.options[name] = Option(name, default, conditional, volatile)
    else:
        previous.conditional = previous.conditional and conditional
        previous.volatile = previous.volatile or volatile
        previous.default = previous.default or default
