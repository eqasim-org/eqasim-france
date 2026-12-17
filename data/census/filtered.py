"""
Keeps the census persons who live in the requested departments and checks that
their municipality and IRIS belong to the study area.

Fails if a municipality or an IRIS of these persons (other than `undefined`) is not
in the spatial codes of the study area.

Output: a DataFrame of persons with the same columns as `data.census.cleaned`,
restricted to the requested departments.
"""

from tqdm import tqdm
import pandas as pd
import numpy as np

def configure(context):
    context.stage("data.census.cleaned")
    context.stage("data.spatial.codes")

def execute(context):
    df = context.stage("data.census.cleaned")

    # Filter requested codes
    df_codes = context.stage("data.spatial.codes")

    requested_departements = df_codes["departement_id"].unique()
    df = df[df["departement_id"].isin(requested_departements)]

    excess_communes = set(df["commune_id"].unique()) - set(df_codes["commune_id"].unique())
    if len(excess_communes) > 0 and not excess_communes == {"undefined"}:
        raise RuntimeError("Found additional communes: %s" % excess_communes)

    excess_iris = set(df["iris_id"].unique()) - set(df_codes["iris_id"].unique())
    if len(excess_iris) > 0 and not excess_iris == {"undefined"}:
        raise RuntimeError("Found additional IRIS: %s" % excess_iris)

    return df
