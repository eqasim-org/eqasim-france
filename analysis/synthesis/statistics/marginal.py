"""
Counts the persons of one sampled census population per stratum, for the Monte Carlo
analysis of the sampling error.

The population is the one of `synthesis.population.sampled` for the given
`random_seed`. Strata are defined by `MARGINALS` in this module: age class, sex,
employment, studies, socioprofessional class, and age class crossed with employment.

Output: a dict that maps each marginal (tuple of column names) to a DataFrame with one
row per combination of values, the marginal columns and `weight` (unweighted number of
sampled persons).
"""

import numpy as np
import pandas as pd

import analysis.marginals as marginals
import analysis.statistics as stats

MARGINALS = [
    ("age_class",), ("sex",), ("employed",), ("studies",),
    ("socioprofessional_class",), ("age_class", "employed")
]

def configure(context):
    context.config("random_seed")
    context.stage("synthesis.population.sampled", dict(
        random_seed = context.config("random_seed")
    ), alias = "sample")

def execute(context):
    df = context.stage("sample")
    marginals.prepare_classes(df)
    return stats.marginalize(df, MARGINALS, weight_column = None)
