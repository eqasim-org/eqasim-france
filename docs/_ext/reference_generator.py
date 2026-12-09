"""Generate the reference of the eqasim pipeline from the code.

Every module that defines ``execute(context)`` is a synpp stage. Its module
docstring describes what it does and what it outputs. Its ``configure(context)``
function is read statically (the code is never imported or run): calls to
``context.stage(...)`` give the dependencies of the stage and calls to
``context.config(...)`` give its configuration options and their default values.
Calls such as ``java.configure(context)`` are followed into the imported module,
with the string arguments they pass (``bootstrapping.configure(context, "a.stage")``
declares a dependency on ``a.stage``). A name built from a string with replacement
fields (``"a.b.{}".format(x)``) gives a conditional dependency on every stage whose
name it can produce. Option descriptions and the stages listed in the ``run``
section come from ``config_full.yml``. The introduction of the page of each folder
of stages is written in ``texts/stages/<folder>.md``, next to this file.

The other modules of the folders of stages are utility modules: they provide
functions or data to the modules that import them. They are documented next to
the stages, with their docstring, the modules that import them and the options
declared by their ``configure`` function, if any.

The folders of stages have no ``__init__.py`` file (they are namespace packages),
and the generator relies on it: the code of an ``__init__.py`` would not be
documented as a utility module nor counted among the modules that import the others,
the links to its lines would be wrong, and its relative imports would be resolved
one level too high. Such a file is reported as an inconsistency.

The pages on the output files combine the code and ``outputs.yml``, next to
this file. The ``column_tracer`` package follows the tables through the stages
without running them, and gives the files that each stage writes, their formats, the
conditions under which they are written, the names of their columns, the
conditions under which each column is present, and the lineage of each column,
back to the files it comes from. ``outputs.yml`` gives what the code cannot: the
summary of each file, and one description per column, used in every file that has
the column; it lists the columns only for the files whose columns the code does
not name. The differences between the code and the description are reported:
undescribed stages, files or columns, descriptions that no file uses, file names
missing from the docstring of their stage...

The code is next to this file:

- ``reference_pages/``: reading the pipeline and writing the pages (see its
  ``__init__.py``);
- ``column_tracer/``: following the columns of the tables through the code;
- ``texts/``: the texts written by hand that the pages copy as they are: the
  introductions of the folders of stages, the page of the configuration file and
  the note at the top of the pages of the output files;
- ``outputs.yml``: the description of the output files.

As a Sphinx extension (``"reference_generator"`` in ``extensions``), the pages are
written to ``docs/references/`` at the start of every build. Two values of ``conf.py``
set it: ``eqasim_repository``, the repository relative to ``conf.py`` (``".."`` by
default; not to be confused with the pipeline option of the same name), and
``eqasim_reference_warnings``, which reports the inconsistencies as Sphinx warnings
(``False`` by default: only their number is logged).

From the command line, it writes the pages and prints a consistency report:

    python docs/_ext/reference_generator.py <repository> <output directory>"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

from reference_pages.checks import check, check_outputs
from reference_pages.config_file import read_option_docs, read_run_entries
from reference_pages.output_pages import outputs_index_page, outputs_page
from reference_pages.outputs import attach_traces, build_rows, column_index, read_outputs
from reference_pages.pages import configuration_page, index_page, options_page, stage_page
from reference_pages.pipeline import UTILITIES, read_stages, read_utilities
from reference_pages.settings import OPTIONS_FILE, OUTPUTS_FILE, STAGE_ROOTS


def write(path: Path, text: str):
    """Writes a page, only when its text changes, so that Sphinx does not rebuild the
    pages that did not change."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def generate(repository: Path, output: Path, docs: Path | None = None) -> list[str]:
    """Writes the reference pages of the repository to the folder output, and returns the
    list of inconsistencies found. docs: the folder of the documentation, whose pages are
    checked for unknown stage names (<repository>/docs by default)."""
    docs = docs or repository / "docs"
    stages = read_stages(repository)
    UTILITIES.clear()
    UTILITIES.update(read_utilities(repository))
    options_docs, blocks = read_option_docs(repository / OPTIONS_FILE)
    run_entries = read_run_entries(repository / OPTIONS_FILE)

    users = defaultdict(list)
    for stage in stages.values():
        for dependency in stage.dependencies:
            users[dependency].append(stage.name)

    # The output files: their columns are read from the code when possible, and
    # paired with their descriptions
    introduction, column_docs, groups = read_outputs(OUTPUTS_FILE)
    output_problems = attach_traces(repository, groups, stages) if groups else []
    for group in groups:
        for file in group.files:
            output_problems += build_rows(file, column_docs)
    index = column_index(groups)
    options = {option for stage in stages.values() for option in stage.options}
    written = defaultdict(list)  # stage name -> the files it writes
    for group in groups:
        for file in group.files:
            written[file.stage].append(file)

    write(output / "index.md", index_page(with_outputs=bool(groups)))
    write(output / "configuration.md", configuration_page(stages, run_entries))
    write(output / "options.md", options_page(stages, options_docs))
    for root in STAGE_ROOTS:
        write(output / "stages" / f"{root}.md", stage_page(root, stages, users, written))

    pages = {}
    if groups:
        pages["index.md"] = outputs_index_page(introduction, groups, stages, options)
        pages.update({f"{group.id}.md": outputs_page(group, stages, options, index) for group in groups})
    for name, text in pages.items():
        write(output / "outputs" / name, text)
    for path in (output / "outputs").glob("*.md"):  # pages of groups that no longer exist
        if path.name not in pages:
            path.unlink()

    problems = check(repository, docs, output, stages, users, options, options_docs, blocks, run_entries)
    return problems + output_problems + check_outputs(repository, column_docs, groups, stages, options)


def on_builder_inited(app):
    """Generates the pages at the start of a Sphinx build, in <srcdir>/references."""
    from sphinx.util import logging

    logger = logging.getLogger(__name__)
    repository = (Path(app.confdir) / app.config.eqasim_repository).resolve()
    problems = generate(repository, Path(app.srcdir) / "references", Path(app.srcdir))
    logger.info(f"[reference_generator] references generated, {len(problems)} inconsistencies")
    if app.config.eqasim_reference_warnings:
        for problem in problems:
            logger.warning(f"[reference_generator] {problem}")


def setup(app):
    """Entry point of the Sphinx extension: its configuration values and its event."""
    app.add_config_value("eqasim_repository", "..", "env")
    app.add_config_value("eqasim_reference_warnings", False, "env")
    app.connect("builder-inited", on_builder_inited)
    return {"version": "0.3", "parallel_read_safe": True, "parallel_write_safe": True}


if __name__ == "__main__":
    problems = generate(Path(sys.argv[1]), Path(sys.argv[2]))
    print("\n".join(problems))
    print(f"{len(problems)} inconsistencies")
