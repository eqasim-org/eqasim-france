"""The names of the functions and methods of pandas, geopandas and polars that the
tracer recognises, grouped by what they do to the tables.

SAME_COLUMNS keeps the columns of the table: table_methods.py gives a copy of the
table. ROW_METHODS keeps its values: expressions.py follows a column that is read back
to the table it comes from (df.sort_values("x")["a"] reads df["a"]). ROW_METHODS thus
has all the methods of SAME_COLUMNS, and reset_index, set_index, groupby and group_by,
which keep the values but not the columns. What matters is which columns the values
come from, not which rows they are on: df.shift(1)["a"] reads df["a"]."""

# --- what a call does to the columns (table_methods.py and tracer.py)

# Methods that return a table with the same columns. filter keeps them with polars only
# (DataFrame.filter of pandas selects columns), and reindex with pandas only when it is
# not given columns
SAME_COLUMNS = {
    "copy", "sort_values", "sort_index", "drop_duplicates", "dropna", "fillna", "astype", "head", "tail", "sample",
    "query", "to_crs", "set_crs", "set_geometry", "reindex", "round", "infer_objects", "explode", "to_pandas", "cast",
    "filter", "unique", "collect", "lazy", "clip", "replace", "ffill", "bfill", "convert_dtypes", "shift", "sort",
}  # fmt: skip

# Methods of a groupby that give one row per group
AGGREGATIONS = {"sum", "mean", "count", "min", "max", "first", "last", "nunique", "median", "std", "prod", "any", "all"}

# Functions that read a table from a file
READERS = {
    "read_csv", "read_file", "read_dataframe", "read_parquet", "read_excel", "read_table", "read_feather", "read_fwf",
    "scan_parquet", "scan_csv",
}  # fmt: skip

# Methods that tell which columns a table has, even when its columns are not known
SHAPING = {"select", "with_columns", "rename", "drop", "join", "merge", "group_by", "groupby", "assign", "set_index"}

# Methods that write a table to a file
WRITERS = {"to_csv", "to_parquet", "to_file", "to_excel", "to_feather", "to_latex", "write_csv", "write_parquet"}

# --- what an expression reads (expressions.py)

# Methods whose result has the values of the table they are called on
ROW_METHODS = SAME_COLUMNS | {"reset_index", "set_index", "groupby", "group_by"}

# Functions of polars whose string arguments are column names: pl.col("a"),
# pl.when("a").then("b").otherwise("c") (pl.lit("a") is a value)
POLARS_COLUMN_FUNCTIONS = {"col", "when", "then", "otherwise"}

# Methods that call a function on the rows, the groups or the whole of a table: its
# argument has the columns of the table, whether it is a row, the table of a group or
# the table itself (df.apply(lambda row: row["a"], axis = 1), df.pipe(lambda d: d["a"]))
CALLBACK_METHODS = {"apply", "pipe", "transform", "agg", "aggregate", "assign"}
