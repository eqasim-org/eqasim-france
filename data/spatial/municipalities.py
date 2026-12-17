"""
Builds the municipalities of the study area by merging the contours of their IRIS.

Output: a GeoDataFrame of municipalities, one row per municipality, with columns
`commune_id`, `geometry`, `departement_id`, `region_id` and `has_iris` (false when
the municipality is not divided into IRIS, its only IRIS code ending with `0000`).
"""

import numpy as np
import pandas as pd
import geopandas as gpd
import os

def configure(context):
    context.stage("data.spatial.iris")

def execute(context):
    df_iris = context.stage("data.spatial.iris")
    df_iris["has_iris"] = ~df_iris["iris_id"].astype(str).str.endswith("0000")

    df_municipalities = context.stage("data.spatial.iris").dissolve(
        by = "commune_id").drop(columns = ["iris_id"]).reset_index()

    return df_municipalities
