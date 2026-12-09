"""
Loads the address points of the national address database (BAN, Base Adresse
Nationale) for the requested departments, as candidates for home locations.

Reads the `adresses-<department>.csv.gz` files of `ban_path` that match a requested
department, keeps the addresses whose municipality code belongs to a requested
department and projects their coordinates to `crs`. Fails if a requested department
has no address.

Output: a GeoDataFrame of addresses, one row per address, with the single column
`geometry` (address point).
"""

import os, glob
import pandas as pd
import geopandas as gpd
import numpy as np

def configure(context):
    context.stage("data.spatial.codes")

    context.config("data_path")
    context.config("ban_path", "ban_idf")
    context.config("crs", "EPSG:2154")

BAN_DTYPES = {
    "code_insee": str,
    "lon": float,
    "lat": float
}

def execute(context):
    # Find relevant departments.
    df_codes = context.stage("data.spatial.codes")
    requested_departments = set(df_codes["departement_id"].astype(str).unique())

    # Load BAN
    df_ban = []

    source_paths = find_ban("{}/{}".format(context.config("data_path"), context.config("ban_path")))
    source_paths = [
        source_path for source_path in source_paths
        if any(f"adresses-{department_id}.csv.gz" in os.path.basename(source_path) for department_id in requested_departments)
    ]

    if len(source_paths) == 0:
        raise RuntimeError("No BAN files match the requested departments")

    for source_path in source_paths:
        print("Reading {} ...".format(source_path))

        dep = os.path.basename(source_path).split(".")[0].split("-")[1]
        assert len(dep) in [2, 3]

        df_partial = pd.read_csv(source_path, 
            compression = "gzip", sep = ";", usecols = BAN_DTYPES.keys(), dtype = BAN_DTYPES)

        # Filter by departments
        df_partial["department_id"] = df_partial["code_insee"].str[:len(dep)]
        df_partial = df_partial[["department_id", "lon", "lat"]]
        df_partial = df_partial[df_partial["department_id"].isin(requested_departments)]

        if len(df_partial) > 0:
            df_ban.append(df_partial)
    
    df_ban = pd.concat(df_ban)
    df_ban = gpd.GeoDataFrame(
        df_ban, geometry = gpd.points_from_xy(df_ban.lon, df_ban.lat), crs = "EPSG:4326")

    df_ban = df_ban.to_crs(context.config("crs"))
    
    # Check that we cover all requested departments at least once
    for department_id in requested_departments:
        assert np.count_nonzero(df_ban["department_id"] == department_id) > 0

    return df_ban[["geometry"]]

def find_ban(path):
    candidates = sorted(list(glob.glob("{}/*.csv.gz".format(path))))

    if len(candidates) == 0:
        raise RuntimeError("BAN data is not available in {}".format(path))
    
    return candidates

def validate(context):
    paths = find_ban("{}/{}".format(context.config("data_path"), context.config("ban_path")))
    return sum([os.path.getsize(path) for path in paths])
