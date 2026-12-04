"""
Loads the raw person records of the French population census (RP, individual
records file) for the requested departments.

Reads the Parquet file `census_path`, keeps the persons whose department (`DEPT`) is
requested and converts every column to string.

Output: a DataFrame of raw census records, one row per person record, with the
census columns `CANTVILLE`, `NUMMI`, `AGEREV`, `COUPLE`, `GS`, `STAT_GSEC`, `DEPT`,
`ETUD`, `IPONDI`, `IRIS`, `REGION`, `SEXE`, `TACT`, `TP`, `TRANS`, `VOIT`, `DEROU`
and `TYPC`, plus the raw columns requested in `census_attributes`.
"""

import os
import polars as pl

def configure(context):
    context.stage("data.spatial.codes")

    context.config("data_path")
    context.config("census_path", "rp_2022/RP2022_indcvi.parquet")

    context.config("census_attributes", [])

COLUMNS = {
    "CANTVILLE",
    "NUMMI",
    "AGEREV",
    "COUPLE",
    "GS",
    "STAT_GSEC",
    "DEPT",
    "ETUD",
    "IPONDI",
    "IRIS",
    "REGION",
    "SEXE",
    "TACT",
    "TP",
    "TRANS",
    "VOIT",
    "DEROU",
    "TYPC"
}


def execute(context):
    df_codes = context.stage("data.spatial.codes")

    requested_departements = df_codes["departement_id"].unique()
    census_attributes = { attribute["raw"] for attribute in context.config("census_attributes") }

    with context.progress(label = "Reading census ...") as progress:
        parquet = pl.read_parquet( "{}/{}".format(context.config("data_path"), context.config("census_path")),
                        columns=COLUMNS | census_attributes)

        parquet = parquet.cast(pl.String)
        parquet = parquet.filter(pl.col("DEPT").is_in(requested_departements))

        progress.update(len(parquet))


    return parquet.to_pandas()

def validate(context):
    if not os.path.exists("{}/{}".format(context.config("data_path"), context.config("census_path"))):
        raise RuntimeError("RP 2022 data is not available")

    return os.path.getsize("{}/{}".format(context.config("data_path"), context.config("census_path")))
