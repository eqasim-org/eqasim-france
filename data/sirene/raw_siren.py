"""
Loads the legal units (SIREN) of the SIRENE enterprise registry that own at least
one establishment of `data.sirene.raw_siret`.

Reads the Parquet stock file of legal units `siren_path`.

Output: a DataFrame of legal units, one row per legal unit, with columns `siren` and
`categorieJuridiqueUniteLegale` (legal category).
"""

import os
import polars as pl


def configure(context):
    context.config("data_path")
    context.config("siren_path", "sirene/stock-stockunitelegale-parquet.parquet")
    context.stage("data.sirene.raw_siret")


def execute(context):
    relevant_siren = pl.from_pandas(context.stage("data.sirene.raw_siret"))

    filename = os.path.join(context.config("data_path"), context.config("siren_path"))
    df_siren = (
        pl.scan_parquet(filename)
        .join(relevant_siren.lazy(), on="siren", how="semi")
        .select("siren", "categorieJuridiqueUniteLegale")
        .collect()
    )
    return df_siren.to_pandas()


def validate(context):
    filename = os.path.join(context.config("data_path"), context.config("siren_path"))
    if not os.path.isfile(filename):
        raise RuntimeError("SIRENE: SIREN data is not available")
    return os.path.getsize(filename)
