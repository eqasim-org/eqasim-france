"""
Provides the candidate work locations, from the establishments of the SIRENE
enterprise database.

Each establishment is weighted by the minimum number of employees of its size
class (1 when the class is `00` or unknown). Municipalities without any
establishment get a fake work place at their centroid, with a weight of 1, to
be in line with the INSEE commuting (OD) data.

Output: a GeoDataFrame of work locations, one row per establishment, with
columns `location_id` (`work_` followed by a number), `commune_id`, `employees`
(weight), `fake` (true for the centroid locations) and `geometry`.
"""

import pandas as pd
import tqdm
import numpy as np
import geopandas as gpd

def configure(context):
    context.stage("data.sirene.localized")
    context.stage("data.spatial.municipalities")

def execute(context):
    df_workplaces = context.stage("data.sirene.localized")[[
        "commune_id", "minimum_employees", "maximum_employees", "geometry"
    ]].copy()

    # Use minimum number of employees as weight
    df_workplaces["employees"] = df_workplaces["minimum_employees"]
    df_workplaces["fake"] = False

    ## Use centroids for municipalities where no work places exist
    df_zones = context.stage("data.spatial.municipalities")
    required_communes = set(df_zones["commune_id"].unique())
    missing_communes = required_communes - set(df_workplaces["commune_id"].unique())

    if len(missing_communes) > 0:
        print("Adding work places at the centroid of %d/%d communes without SIRENE observations" % (
            len(missing_communes), len(required_communes)))

        df_added = []

        for commune_id in missing_communes:
            centroid = df_zones[df_zones["commune_id"] == commune_id]["geometry"].centroid.iloc[0]

            df_added.append({
                "commune_id": commune_id, "employees": 1.0, "geometry": centroid,
            })

        df_added = gpd.GeoDataFrame(pd.DataFrame.from_records(df_added), crs = df_workplaces.crs)
        df_added["fake"] = True

        df_workplaces = pd.concat([df_workplaces, df_added])

    # Add work identifier
    df_workplaces["location_id"] = np.arange(len(df_workplaces))
    df_workplaces["location_id"] = "work_" + df_workplaces["location_id"].astype(str)

    return df_workplaces[["location_id", "commune_id", "employees", "fake", "geometry"]]
