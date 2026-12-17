"""
Provides the candidate locations for secondary activities (activities other
than home, work and education), from all the BPE facilities.

Each facility offers the purpose of its BPE activity type (`leisure`, `shop` or
`task`), and all facilities offer the `escort` and `other` purposes.

Output: a GeoDataFrame of secondary locations, one row per BPE facility, with
columns `enterprise_id`, `activity_type`, `commune_id`, `geometry`,
`destination_id` (row number), the booleans `offers_leisure`, `offers_shop`,
`offers_task`, `offers_escort` and `offers_other`, and `location_id` (`sec_`
followed by a number).
"""

import shapely.geometry as geo
import numpy as np
import pandas as pd
import geopandas as gpd

def configure(context):
    context.stage("data.bpe.cleaned")
    context.stage("data.spatial.municipalities")

def execute(context):
    df_locations = context.stage("data.bpe.cleaned")[[
        "enterprise_id", "activity_type", "commune_id", "geometry"
    ]].copy()
    df_locations["destination_id"] = np.arange(len(df_locations))

    # Attach attributes for activity types
    df_locations["offers_leisure"] = df_locations["activity_type"] == "leisure"
    df_locations["offers_shop"] = df_locations["activity_type"] == "shop"
    df_locations["offers_task"] = df_locations["activity_type"] == "task"
    # All locations are supposed to offer the "escort" and "other" activity purposes.
    df_locations["offers_escort"] = True
    df_locations["offers_other"] = True

    # Define new IDs
    df_locations["location_id"] = np.arange(len(df_locations))
    df_locations["location_id"] = "sec_" + df_locations["location_id"].astype(str)

    return df_locations
