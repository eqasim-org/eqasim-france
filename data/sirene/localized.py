"""
Adds the coordinates of the geolocation file to the cleaned SIRENE establishments.

Establishments are matched by SIRET number, and those without coordinates are
dropped. The points are converted from the coordinate reference system of each
record to `crs`.

Output: a GeoDataFrame of establishments, one row per establishment, with a
two-level index (`epsg`, the EPSG code of the original coordinates, then `siret`)
and columns `commune_id`, `minimum_employees`, `maximum_employees`, `ape`,
`law_status`, `x`, `y` (not reprojected) and `geometry` (point in `crs`).
"""

import geopandas as gpd

def configure(context):
    context.stage("data.sirene.cleaned")
    context.stage("data.sirene.raw_geoloc")
    context.config("crs", "EPSG:2154")


def execute(context):
    df_sirene = context.stage("data.sirene.cleaned")
    df_siret_geoloc = context.stage("data.sirene.raw_geoloc")


    # merging geographical SIREN file (containing only SIRET and location) with full SIREN file (all variables and processed)
    df_siret_geoloc.set_index(("siret"),inplace=True,verify_integrity=True)
    df_sirene.set_index(("siret"),inplace=True,verify_integrity=True)
    df_siret_geoloc.sort_index(inplace=True)
    df_sirene.sort_index(inplace=True)

    df_sirene = df_sirene.join(df_siret_geoloc,how="left")
    df_sirene.dropna(subset=['x', 'y'],inplace=True)

    df_sirene = df_sirene.groupby("epsg")[df_sirene.columns].apply(lambda df: gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.x, df.y),
                                                                              crs="EPSG:" + df["epsg"].iloc[0]).to_crs(context.config("crs")))

    df_sirene = gpd.GeoDataFrame(df_sirene.drop(columns="epsg"), crs=context.config("crs"))
    return df_sirene
