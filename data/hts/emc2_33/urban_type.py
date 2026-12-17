"""
Assigns to each zone of the EMC2 Gironde the urban type of its municipality, so
that the survey households can get an urban type.

The zones whose municipality has no urban type get `none`.

Output: a GeoDataFrame of the survey zones, one row per zone, with columns
`commune_id`, `zone_id`, `geometry` and `urban_type` (categorical).
"""

# Adapted from the first implementation by Valentin Le Bescond (IFSTTAR Nantes)
# and the second implementation by Sebastian Hörl.

import pandas as pd
import geopandas as gpd
import os
import numpy as np

def configure(context):
    context.stage("data.hts.emc2_33.spatial")
    context.stage("data.spatial.urban_type")
    
       
def execute(context):
    df_spatial = context.stage("data.hts.emc2_33.spatial")
    df_urban_types = context.stage("data.spatial.urban_type")
    
    df_spatial = df_spatial.merge(df_urban_types,on="commune_id",how="left")
    df_spatial.loc[df_spatial["urban_type"].isna(),"urban_type"] = "none"
    print(df_spatial.loc[df_spatial["urban_type"].isna()])
    df_spatial["urban_type"] = df_spatial["urban_type"].astype("category")
    
    return df_spatial
