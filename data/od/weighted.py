"""
Turns the census commuting flows into destination weights by origin municipality,
for work and for education.

For each origin municipality and each commute mode or age range without any flow, a
flow of weight 1 to the municipality itself is added, so that every origin has at
least one destination. Work flows are summed over the commute modes (modes are not
distinguished yet).

Output: a tuple of two DataFrames:

- work, one row per origin and destination, with columns `origin_id`,
  `destination_id` and `weight` (share of the commuters of the origin going to the
  destination);
- education, one row per origin, destination and age range, with columns
  `origin_id`, `destination_id`, `age_range` and `weight` (share of the students of
  the origin and age range going to the destination). When
  `education_location_source` is `bpe` (the default), `age_range` is dropped and
  the total of each destination only includes the age ranges with a flow to it, so
  the weights of an origin do not sum to one.
"""

from tqdm import tqdm
import pandas as pd
import numpy as np
from itertools import product

def configure(context):
    context.stage("data.od.cleaned")
    context.stage("data.spatial.codes")

    context.config("education_location_source","bpe")

def fix_origins(df, commune_ids, purpose,category): 
    df_existing = df.groupby(["origin_id", category])["weight"].sum()

    # find missing origin x category combinations
    existing = set(df_existing[df_existing > 0.0].index)
    missing = np.array(list(set(product(
        commune_ids, df[category].cat.categories.values)) - existing))

    if len(missing) == 0:
        return df

    # for each missing origin x category we create a flow to itself
    df_missing = pd.DataFrame({
        "origin_id": pd.Categorical(missing[:, 0], dtype = df["origin_id"].dtype),
        "destination_id": pd.Categorical(missing[:, 0], dtype = df["destination_id"].dtype),
        category: pd.Categorical(missing[:, 1], dtype = df[category].dtype),
        "weight": 1.0
    }).sort_values(by = ["origin_id", "destination_id", category])

    print("Fixed {} origins for {}".format(len(df_missing), purpose))
    return pd.concat([df, df_missing])

def execute(context):
    df_codes = context.stage("data.spatial.codes")
    commune_ids = set(df_codes["commune_id"].unique())

    # Load data
    df_work, df_education = context.stage("data.od.cleaned")

    # Add missing origins
    df_work = fix_origins(df_work, commune_ids, "work","commute_mode")
    df_education = fix_origins(df_education, commune_ids, "education","age_range")

    # Aggregate work (we do not consider different modes at the moment)
    df_work = df_work[["origin_id", "destination_id", "weight"]].groupby(["origin_id", "destination_id"]).sum().reset_index()
   
    # Compute totals
    df_total = df_work[["origin_id", "weight"]].groupby("origin_id").sum().reset_index().rename({ "weight" : "total" }, axis = 1)
    df_work = pd.merge(df_work, df_total, on = "origin_id")

    df_total = df_education[["origin_id","age_range", "weight"]].groupby(["origin_id","age_range"]).sum().reset_index().rename({ "weight" : "total" }, axis = 1)
    df_education = pd.merge(df_education, df_total, on = ["origin_id","age_range"])
    
    if context.config("education_location_source") == 'bpe':
        # Aggregate education (we do not consider different age range with bpe source)
        df_education = df_education[["origin_id", "destination_id", "weight","total"]].groupby(["origin_id", "destination_id"]).sum().reset_index()    
    # Compute weight
    df_work["weight"] /= df_work["total"]
    df_education["weight"] /= df_education["total"]

    del df_work["total"]
    del df_education["total"]

    assert not np.any(df_work["weight"].isna())
    assert not np.any(df_education["weight"].isna())

    # at this point, we have a SPARSE flow matrix with the following properties:
    # each origin x category combination exists at least once with a flow to itself
    # each origin x category combination, however, may have multiple destinations
    
    return df_work, df_education
