"""
Builds the departments of the study area by merging the contours of their
municipalities.

Output: a GeoDataFrame of departments, one row per department, with columns
`departement_id`, `geometry` and `region_id`.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
import os

def configure(context):
    context.stage("data.spatial.municipalities")

def execute(context):
    df_departements = context.stage("data.spatial.municipalities").dissolve(
        by = "departement_id").drop(columns = ["commune_id", "has_iris"]).reset_index()

    return df_departements
