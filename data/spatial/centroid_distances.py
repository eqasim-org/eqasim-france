"""
Computes the distance between the centroids of every pair of municipalities of the
study area.

Output: a DataFrame of distances, one row per ordered pair of municipalities
(including each municipality with itself), with columns `origin_id`,
`destination_id` and `centroid_distance` (in the units of the coordinate reference
system, metres with the default EPSG:2154).
"""

import pandas as pd

def configure(context):
    context.stage("data.spatial.municipalities")

def execute(context):
    df = context.stage("data.spatial.municipalities")
    records = []

    with context.progress(total = len(df)**2, label = "Calculating centroid distances ...") as progress:
        for origin_id, origin_geometry in zip(df["commune_id"], df["geometry"]):
            for destination_id, destination_geometry in zip(df["commune_id"], df["geometry"]):
                records.append((
                    origin_id, destination_id, origin_geometry.centroid.distance(destination_geometry.centroid)
                ))
                progress.update()

    return pd.DataFrame.from_records(records, columns = ["origin_id", "destination_id", "centroid_distance"])
