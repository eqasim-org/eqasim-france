"""
Assigns to each synthetic household the urban unit status (unité urbaine,
INSEE) of its home municipality. The stage is only run with `use_urban_type`.

The municipality is the one of `synthesis.population.spatial.home.zones`, not
the one of the census: households living in a municipality without IRIS are
only located by département in the census, and get the status of the
municipality drawn for them.

Output: a DataFrame with one row per household, with columns `household_id`
and `urban_type` (`central_city`, `suburb`, `isolated_city` or `none`).
"""

import numpy as np
import pandas as pd

def configure(context):
    context.stage("synthesis.population.spatial.home.zones")

    context.stage("data.spatial.urban_type")

def execute(context):
    df_households = context.stage("synthesis.population.spatial.home.zones")[["household_id", "commune_id"]].copy()

    # Impute urban type from the (possibly sampled) municipality
    df_urban_type = context.stage("data.spatial.urban_type")[["commune_id", "urban_type"]].copy()

    # Same categorical dtype on both sides so that commune_id keeps its categories after the merge
    df_urban_type["commune_id"] = df_urban_type["commune_id"].astype(df_households["commune_id"].dtype)

    df_households = pd.merge(df_households, df_urban_type, on = "commune_id", how = "left")
    assert not np.any(df_households["urban_type"].isna())

    return df_households[["household_id", "urban_type"]]
