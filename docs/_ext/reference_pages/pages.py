"""The pages of the folders of stages, of the options, of the configuration file and the
index of the references."""

from __future__ import annotations

from collections import defaultdict

from .markup import cell, file_ref, label, link_stages, option_ref, stage_ref
from .model import OptionDoc, OutputFile, RunEntry, Stage, Utility
from .pipeline import UTILITIES
from .settings import HEADER, OPTIONS_FILE, OUTPUTS_NAME, SOURCE_URL, STAGE_ROOTS
from .texts import read_text, root_description


def stage_page(
    root: str, stages: dict[str, Stage], users: dict[str, list[str]], written: dict[str, list[OutputFile]]
) -> str:
    """The page of a folder of stages: its introduction (texts/stages/<folder>.md), then
    its stages and utility modules, by subfolder, with their descriptions, dependencies,
    users, options and output files."""
    selected = [stage for stage in stages.values() if stage.name.split(".")[0] == root]
    utilities = [utility for utility in UTILITIES.values() if utility.name.split(".")[0] == root]
    groups = defaultdict(list)
    for item in selected + utilities:
        parts = item.name.split(".")
        groups[".".join(parts[:2]) if len(parts) > 2 else root].append(item)

    text = HEADER + f"({label('reference-stages', root)})=\n# Stages: `{root}`\n\n"
    description = root_description(root)
    if description is not None:
        text += link_stages(description, stages) + "\n"
    text += (
        f"{len(selected)} stages are defined in the `{root}/` folder. For each stage, the "
        "description comes from the docstring of its module; the dependencies and options "
        "are read from its `configure` function.\n"
    )
    if utilities:
        text += (
            f"\nThe folder also contains {len(utilities)} utility "
            f"module{'s' if len(utilities) > 1 else ''}, listed with the stages. A utility "
            "module is not a stage, as it has no `execute` function: it provides functions "
            "or data to the modules that import it.\n"
        )

    for group in sorted(groups):
        text += f"\n## `{group}`\n"
        for stage in sorted(groups[group], key=lambda s: s.name):
            if isinstance(stage, Utility):
                text += utility_section(stage, stages)
                continue
            text += f"\n({label('stage', stage.name)})=\n### `{stage.name}`\n\n"
            text += module_text(stage, "stage")
            if stage.writes_output:
                text += f":Writes files to: {option_ref('output_path')}\n"
            if written.get(stage.name):
                text += ":Output files: " + ", ".join(file_ref(file) for file in written[stage.name]) + "\n"

            if stage.dependencies:
                items = []
                for dependency in stage.dependencies.values():
                    item = stage_ref(dependency.stage, stages)
                    if dependency.alias:
                        item += f" as `{dependency.alias}`"
                    if dependency.conditional:
                        item += " (conditional)"
                    items.append(item)
                text += ":Depends on: " + ", ".join(items) + "\n"

            if users.get(stage.name):
                text += ":Used by: " + ", ".join(stage_ref(n, stages) for n in users[stage.name]) + "\n"

            if stage.options:
                items = []
                for option in sorted(stage.options.values(), key=lambda o: o.name):
                    details = []
                    if option.default is not None:
                        details.append(f"default `{option.default}`")
                    if option.conditional:
                        details.append("conditional")
                    items.append(option_ref(option.name) + (f" ({', '.join(details)})" if details else ""))
                text += ":Options: " + ", ".join(items) + "\n"

            text += includes_field(stage, stages)
            if stage.dynamic:
                text += ":Computed names (not documented): " + ", ".join(f"`{c}`" for c in stage.dynamic) + "\n"
    return text


def module_text(item: Stage, kind: str) -> str:
    """The docstring of a stage or of a utility module (kind), then the first field,
    the link to its source: a field list, so that it does not merge with a list that
    ends the docstring."""
    doc = item.doc.strip() if item.doc else f"*This {kind} has no description yet.*"
    return f"{doc}\n\n:Source: [{item.path}]({SOURCE_URL}{item.path})\n"


def includes_field(item: Stage, stages: dict[str, Stage]) -> str:
    """The field of the modules whose configure function a stage or a utility module
    calls in its own, if any."""
    if not item.includes:
        return ""
    return ":Includes the configuration of: " + ", ".join(stage_ref(m, stages, missing="") for m in item.includes) + "\n"


def utility_section(utility: Utility, stages: dict[str, Stage]) -> str:
    """The section of a utility module on the page of its folder."""
    text = f"\n({label('module', utility.name)})=\n### `{utility.name}` (utility module)\n\n"
    text += module_text(utility, "module")
    if utility.importers:
        text += ":Imported by: " + ", ".join(stage_ref(name, stages) for name in utility.importers) + "\n"
    else:
        text += ":Imported by: no module of the pipeline\n"
    if utility.options:
        items = []
        for option in sorted(utility.options.values(), key=lambda o: o.name):
            items.append(option_ref(option.name) + (f" (default `{option.default}`)" if option.default is not None else ""))
        text += ":Options of its `configure` function: " + ", ".join(items) + "\n"
    return text + includes_field(utility, stages)


def options_page(stages: dict[str, Stage], docs: dict[str, OptionDoc]) -> str:
    """The page of the configuration options: for each option that the stages declare,
    its description in config_full.yml, its default values, its possible values,
    whether it is volatile and the stages that use it."""
    uses = defaultdict(list)  # option name -> [(stage, option)]
    for stage in stages.values():
        for option in stage.options.values():
            uses[option.name].append((stage, option))

    text = HEADER + "(reference-options)=\n# Configuration options\n\n"
    text += (
        f"These are the options of the `config` section of the "
        f"{{ref}}`configuration file <reference-configuration>`. {len(uses)} options are "
        "declared by the stages of the pipeline. Default values are read from the code. "
        "Descriptions and possible values come from the comments of "
        f"[`{OPTIONS_FILE}`]({SOURCE_URL}{OPTIONS_FILE}).\n"
    )

    for name in sorted(uses):
        text += f"\n({label('option', name)})=\n## `{name}`\n\n"
        doc = docs.get(name)
        if doc and doc.description:
            text += doc.description + "\n\n"
        else:
            text += f"*No description in `{OPTIONS_FILE}`.*\n\n"

        defaults = defaultdict(list)
        for stage, option in uses[name]:
            defaults[option.default].append(stage.name)
        given = [d for d in defaults if d is not None]
        if not given:
            text += "- Default: none, the option must be set\n"
        elif len(given) == 1 and None not in defaults:
            text += f"- Default: `{given[0]}`\n"
        else:
            for default, names in defaults.items():
                shown = "none" if default is None else f"`{default}`"
                text += f"- Default {shown} in: " + ", ".join(stage_ref(n, stages) for n in names) + "\n"

        if doc and doc.values:
            text += f"- Possible values: {doc.values}\n"
        if any(option.volatile for _, option in uses[name]):
            text += "- Volatile: changing it does not invalidate the cached results\n"

        names = sorted(stage.name for stage, _ in uses[name])
        text += f"- Used by ({len(names)}): " + ", ".join(stage_ref(n, stages) for n in names) + "\n"
    return text


def configuration_page(stages: dict[str, Stage], run_entries: list[RunEntry]) -> str:
    """The page of the configuration file: its text (texts/configuration.md), then the
    tables of the stages that write files outside the cache or that are listed in the
    run section, by folder."""
    listed = {entry.stage for entry in run_entries}
    targets = [stage for stage in stages.values() if stage.writes_output or stage.name in listed]

    text = HEADER + read_text("configuration.md")
    for root in STAGE_ROOTS:
        selected = sorted((s for s in targets if s.name.split(".")[0] == root), key=lambda s: s.name)
        if not selected:
            continue
        text += f"\n### `{root}`\n\n| Stage | Description |\n|---|---|\n"
        for stage in selected:
            text += f"| {stage_ref(stage.name, stages)} | {cell(stage.summary)} |\n"

    return text


def index_page(with_outputs: bool) -> str:
    """The index page of the references: what they are made from, and the table of
    contents of the other pages."""
    pages = ["configuration.md", "options.md"] + ["outputs/index.md"] * with_outputs
    entries = "\n".join(pages + [f"stages/{root}.md" for root in STAGE_ROOTS])
    outputs = (
        " The output files and their columns are read from the code when possible, and described "
        f"in `{OUTPUTS_NAME}`."
    ) * with_outputs
    return (
        HEADER + "(references)=\n# References\n\n"
        "These pages are generated from the code at every build of the documentation. "
        "The stages are described by the docstrings of their modules, and their "
        "dependencies and options are read from their `configure` functions. The option "
        f"descriptions come from the comments of `{OPTIONS_FILE}`.{outputs}\n\n"
        f"```{{toctree}}\n:maxdepth: 1\n\n{entries}\n```\n"
    )
