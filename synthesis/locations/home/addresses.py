"""
Assigns BAN addresses to the BD TOPO buildings with housing units, to obtain
the candidate home locations.

Each building is buffered by `home_address_buffer` meters and the addresses
inside the buffer are assigned to it. Buildings without address, or all
buildings when `home_location_source` is `buildings`, get their centroid as
unique address. With `home_location_weight` set to `housing`, the housing units
of a building are distributed evenly among its addresses (a building with 10
units and 2 addresses gives two addresses of weight 5); with `uniform`, every
address has a weight of 1.

Output: a GeoDataFrame with one row per address (one or several per building),
with columns `building_id`, `housing` (housing units of the building), `weight`
and `geometry` (address point or building centroid).
"""

import pandas as pd
import numpy as np
import geopandas as gpd
import numpy as np

def configure(context):
    context.stage("data.bdtopo.raw")
    
    context.config("home_address_buffer", 5.0)

    context.config("home_location_weight", "housing")
    if context.config("home_location_source", "addresses") == "addresses":
        context.stage("data.ban.raw")

def execute(context):
    # Load buildings
    df_buildings = context.stage("data.bdtopo.raw")
    print("Number of buildings:", + len(df_buildings))

    if context.config("home_location_source") == "buildings":
        df_addresses = pd.DataFrame({
            "building_id": [], "housing": [], "geometry": []
        })

    else: # addresses
        # Load addresses
        df_addresses = context.stage("data.ban.raw")[["geometry"]].copy()
        print("Number of addresses:", + len(df_addresses))

        # Buffer buildings to capture adresses in their vicinity
        df_buffer = df_buildings[["building_id", "housing", "geometry"]].copy()
        df_buffer["geometry"] = df_buffer.buffer(context.config("home_address_buffer"))

        # Find close-by addresses
        df_addresses = gpd.sjoin(df_addresses, df_buffer, predicate = "within")[[
            "building_id", "housing", "geometry"]]
    
    # Create missing addresses by using centroids
    df_missing = df_buildings[~df_buildings["building_id"].isin(df_addresses["building_id"])].copy()
    df_missing["geometry"] = df_missing["geometry"].centroid
    df_missing = df_missing[["building_id", "housing", "geometry"]]

    # Put together matched and missing addresses
    df_addresses = pd.concat([df_addresses, df_missing])
    df_addresses = gpd.GeoDataFrame(df_addresses, crs = df_buildings.crs)

    # Obtain weights for all addresses
    if context.config("home_location_weight") == "housing":
        df_count = df_addresses.groupby("building_id").size().reset_index(name = "count")
        df_addresses = pd.merge(df_addresses, df_count, on = "building_id")
        df_addresses["weight"] = df_addresses["housing"] / df_addresses["count"]
    else:
        df_addresses["weight"] = 1.0
    
    return df_addresses[["building_id", "housing", "weight", "geometry"]]

def validate(context):
    assert context.config("home_location_source") in ("addresses", "buildings","tiles")
    assert context.config("home_location_weight") in ("uniform", "housing")
