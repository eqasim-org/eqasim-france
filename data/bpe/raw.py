"""
Loads the raw records of the permanent database of facilities (BPE, Base permanente
des équipements, INSEE) for the requested departments.

Reads the Parquet file `bpe_path` and keeps the facilities whose department (`DEP`)
is requested.

Output: a DataFrame of raw BPE records, one row per facility, with the BPE columns
`CAPACITE`, `DCIRIS`, `LAMBERT_X`, `LAMBERT_Y`, `EPSG`, `TYPEQU`, `DEPCOM` and `DEP`.
"""

import pandas as pd
import os
import zipfile
import polars as pl

def configure(context):
    context.config("data_path")
    context.config("bpe_path", "bpe_2025/BPE25.parquet")
    context.stage("data.spatial.codes")

def execute(context):
    df_records = []

    df_codes = context.stage("data.spatial.codes")
    requested_departements = df_codes["departement_id"].unique()

    with context.progress(label = "Reading BPE ...") as progress:
        parquet = pl.read_parquet("{}/{}".format(context.config("data_path"), context.config("bpe_path")), columns = [ "CAPACITE",
                        "DCIRIS", "LAMBERT_X", "LAMBERT_Y", "EPSG",
                        "TYPEQU", "DEPCOM", "DEP"
                    ],
                )

        parquet = parquet.cast( dict(DEPCOM = str, DEP = str, DCIRIS = str))
        parquet = parquet.filter(pl.col("DEP").is_in(requested_departements))

        progress.update(len(parquet))

    return parquet.to_pandas()

def validate(context):
    if not os.path.exists("%s/%s" % (context.config("data_path"), context.config("bpe_path"))):
        raise RuntimeError("BPE data is not available")

    return os.path.getsize("%s/%s" % (context.config("data_path"), context.config("bpe_path")))
