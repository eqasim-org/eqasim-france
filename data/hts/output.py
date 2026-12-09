"""
Writes the processed HTS to CSV files, so that it can be used outside of the
pipeline for additional analyses, for instance the calibration of mode shares.

Output files, written to `output_path` with the `output_prefix` prefix:

- `hts_households.csv`: the households of `data.hts.processed`;
- `hts_persons.csv`: the persons;
- `hts_trips.csv`: the trips.

The files are separated by semicolons and contain all the columns, without index.
The stage itself returns nothing.
"""

import pandas as pd
import tqdm
import numpy as np
import geopandas as gpd

def configure(context):
    context.stage("data.hts.processed")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

def execute(context):
    df_households, df_persons, df_trips = context.stage("data.hts.processed")

    df_households.to_csv("%s/%shts_households.csv" % (
        context.config("output_path"), context.config("output_prefix")
    ), sep = ";", index = False)

    df_persons.to_csv("%s/%shts_persons.csv" % (
        context.config("output_path"), context.config("output_prefix")
    ), sep = ";", index = False)

    df_trips.to_csv("%s/%shts_trips.csv" % (
        context.config("output_path"), context.config("output_prefix")
    ), sep = ";", index = False)
