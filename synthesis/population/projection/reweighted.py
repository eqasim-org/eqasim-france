"""
Replaces the census weights with the projected weights of
`synthesis.population.projection.ipu`, to generate the population of the
projection year.

Output: a DataFrame with the same rows and columns as `data.census.filtered`
(one row per census person), with the household `weight` replaced by the
projected one.
"""

import pandas as pd
import numpy as np

def configure(context):
    context.stage("data.census.filtered")
    context.stage("synthesis.population.projection.ipu")

def execute(context):
    df_census = context.stage("data.census.filtered")
    df_weights = context.stage("synthesis.population.projection.ipu")

    initial_size = len(df_census)

    df_census = df_census.drop(columns = "weight")
    df_census = pd.merge(df_census, df_weights, on = "household_id")

    final_size = len(df_census)
    assert initial_size == final_size

    return df_census
