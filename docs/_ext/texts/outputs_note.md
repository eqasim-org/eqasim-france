:::{note}
Unless stated otherwise, the following is read from the code at every build of this
documentation: the files, their formats and the conditions under which they are written,
and their columns, in order, with the conditions under which each one is present. The
types and the descriptions are written by hand, once per column; *Also in* lists the other
files that have the same column.

*In the code* gives the lineage of each column, from the file back to the input data:

- each item tells what one or several stages do to the column, the most recent first
  (← introduces the stage before), and lists below it the columns used by these steps,
  each with its own lineage;
- a lineage ends at a file, at a value computed from nothing else (identifier, random
  draw, constant), or at code that is not followed (*… not followed*);
- when the column comes from several paths of the code, each one is a case, labelled by
  the conditions that lead to it (*when*) or by the table it comes from when several
  tables are put together (*rows of*);
- when a step reads several states of a column, *read at* and *called at* tell where each
  one is read;
- *see above* links to the details of a step already given in the same lineage.
:::
