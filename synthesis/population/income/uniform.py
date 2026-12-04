"""
Assigns a household income to each household from the income deciles of its
municipality of residence (Filosofi).

For each household, an interval between two deciles is drawn at random, then an
income is drawn uniformly within it (from 0 for the first interval, up to 1.2
times the ninth decile for the last one). The Filosofi incomes are yearly
incomes per consumption unit: they are divided by 12 and multiplied by the
consumption units of the household.

Output: a DataFrame with one row per household, with columns `household_id`,
`household_income` (monthly household income) and `consumption_units`.
"""

import numpy as np
import pandas as pd
from synthesis.population.income.utils import income_uniform_sample
import multiprocessing as mp
from tqdm import tqdm

def configure(context):
    context.stage("data.income.municipality")
    context.stage("synthesis.population.sampled")
    context.stage("synthesis.population.spatial.home.zones")

    context.config("random_seed")


def _sample_income(context, args):
    commune_id, random_seed = args
    df_households, df_income = context.data("households"), context.data("income")

    random = np.random.default_rng(random_seed)

    f = df_households["commune_id"] == commune_id
    df_selected = df_households[f]

    centiles = list(df_income[df_income["commune_id"] == commune_id][["q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8", "q9"]].iloc[0].values / 12)

    incomes = income_uniform_sample(random, centiles, len(df_selected))

    return f, incomes

def execute(context):
    random = np.random.default_rng(context.config("random_seed"))

    # Load data
    df_income = context.stage("data.income.municipality")
    df_income = df_income[(df_income["attribute"] == "all") & (df_income["value"] == "all")]

    df_households = context.stage("synthesis.population.sampled")[[
        "household_id", "consumption_units"
    ]].drop_duplicates("household_id")

    df_homes = context.stage("synthesis.population.spatial.home.zones")[[
        "household_id", "commune_id"
    ]]

    df_households = pd.merge(df_households, df_homes)

    # Perform sampling per commune
    with context.parallel(dict(households = df_households, income = df_income)) as parallel:
        commune_ids = df_households["commune_id"].unique()
        random_seeds = random.integers(10000, size = len(commune_ids))

        for f, incomes in context.progress(parallel.imap(_sample_income, zip(commune_ids, random_seeds)), label = "Imputing income ...", total = len(commune_ids)):
            df_households.loc[f, "household_income"] = incomes * df_households.loc[f, "consumption_units"]

    # Cleanup
    df_households = df_households[["household_id", "household_income", "consumption_units"]]
    assert len(df_households) == len(df_households["household_id"].unique())
    return df_households
