"""
Writes the consolidated GTFS feed of `data.gtfs.cleaned` to the output folder.

Output files, written to `output_path` with the `output_prefix` prefix:

- `gtfs.zip`: the GTFS feed cut to the study area and merged.

The stage returns nothing.
"""

import shutil

def configure(context):
    context.config("output_path")
    context.config("output_prefix")

    context.stage("data.gtfs.cleaned")

def execute(context):
    source_path = "{}/gtfs.zip".format(context.path("data.gtfs.cleaned"))
    output_path = "{}/{}gtfs.zip".format(
        context.config("output_path"), context.config("output_prefix"))
    shutil.copyfile(source_path, output_path)
