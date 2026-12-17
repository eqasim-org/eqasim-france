"""Trace the tables of the pipeline through the code, without running it.

The ``execute`` function of a stage is followed statement by statement, the way one
reads it by hand: every table (pandas, geopandas or polars DataFrame) is replaced
by the list of its columns, and each operation updates this list (``df["x"] = ...``
adds a column, ``rename`` renames, ``merge`` unites, ``df[[...]]`` restricts...).
``context.stage(...)`` gives what the ``execute`` function of the other stage
returns, so the columns are followed from stage to stage.

For each column, the tracer keeps its lineage: the graph of its successive states
(``Version``), each one telling what happened to the column (read from a file,
created, modified, renamed: stage and line), the state it comes from, and the states
of the other columns read by the instruction. The lineage follows the values
wherever they go: from a table to a variable (an array, a mask, a series), into and
out of the functions, from a dictionary to a new table... so that a column of an
output file can be followed back to the columns of the files it comes from, or to
the place of the pipeline where it is computed from nothing else (identifiers,
random draws, constants). The tracer also keeps the conditions on the configuration
under which each column exists (``if context.config(...)``). When the code can lead
a column to several states (branches of an if, returns of a function, stages chosen
in ``configure``, tables put together by ``concat``), it records what leads to each
of them (``Route``: the conditions of its path, its table among those put together),
which ``routes_of`` gives. When a table is written to a file (``to_csv``,
``to_parquet``, ``to_file``...), the file name, the conditions and the columns at that
point are recorded; a file copied (``shutil.copy``...) or opened for writing
(``open(path, "w")``) is recorded without columns.

The code is never imported nor run. What cannot be known by reading it is reported
as such instead of being guessed: the columns of a file that the code does not name,
results of operations that are not modelled here, column names taken from the data.
A column that the code takes by name from such a table is traced back to where the
table comes from: the file it is read from or, for the result of an operation that
is not modelled, the stage that returns it.

Use ``Tracer(repository).writes("synthesis.output")``.

The package:

- values.py: what the tracer knows about the values of the program (tables, columns
  and their states, conditions...);
- conditions.py: operations on the conditions on the configuration;
- routes.py: what leads to each of the states that a column can be in;
- tables.py: operations on the tables (selection, concat, merge...);
- method_names.py: the names of the functions and methods of pandas, geopandas and
  polars that the tracer recognises;
- expressions.py: the columns that an expression reads, without running it;
- tracer.py: Tracer, which follows the code of the stages;
- table_methods.py: the methods of Tracer that model pandas, geopandas and polars.
"""

from .conditions import holds
from .routes import merge_routes, routes_of
from .tables import column_order, merge_extras
from .tracer import Tracer, module_path
from .values import unique

__all__ = ["Tracer", "column_order", "holds", "merge_extras", "merge_routes", "module_path", "routes_of", "unique"]
