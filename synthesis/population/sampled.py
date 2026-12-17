"""
Generates the synthetic households and persons by replicating the census
households according to their INSEE weights, then sampling them with
`sampling_rate`.

Each household is replicated as many times as its weight, rounded up or down at
random (stochastic rounding), and each replica is kept with probability
`sampling_rate`. When `projection_year` is set, the weights projected for this
year are used.

Output: a DataFrame with one row per synthetic person, with the census columns
(without `weight`), new `person_id` and `household_id` identifiers, and
`census_person_id` and `census_household_id` (identifiers of the census records
they are copied from).
"""

import numpy as np
import pandas as pd
import itertools

def configure(context):
    if context.config("projection_year", None) is None:
        context.stage("data.census.filtered", alias = "source")
    else:
        context.stage("synthesis.population.projection.reweighted", alias = "source")

    context.config("random_seed")
    context.config("sampling_rate")

def execute(context):
    df_census = context.stage("source").sort_values(by = ["household_id", "person_id"]).copy()

    sampling_rate = context.config("sampling_rate")
    random = np.random.default_rng(context.config("random_seed"))

    # Perform stochastic rounding for the population (and scale weights)
    df_rounding = df_census[["household_id", "weight", "household_size"]].drop_duplicates("household_id")
    df_rounding["multiplicator"] = np.floor(df_rounding["weight"])
    df_rounding["multiplicator"] += random.random(len(df_rounding)) <= (df_rounding["weight"] - df_rounding["multiplicator"])
    df_rounding["multiplicator"] = df_rounding["multiplicator"].astype(int)

    # Multiply households (use same multiplicator for all household members)
    household_multiplicators = df_rounding["multiplicator"].values
    household_sizes = df_rounding["household_size"].values

    # create index to replicate all households members by their household weight
    # the order ([0, 1, 0, 1, 2, 2, ...]) is important here as they will be reassigned to new housholds later with that assumption
    expandor = np.split(np.arange(len(df_census)), np.cumsum(household_sizes))
    expandor = np.asarray([x for x in expandor if x.size > 0], dtype="object")
    expandor = np.repeat(expandor, household_multiplicators, axis=0)
    expandor = list(itertools.chain(*expandor))

    df_census = df_census.iloc[expandor]

    # Create new household and person IDs
    df_census["census_person_id"] = df_census["person_id"]
    df_census["census_household_id"] = df_census["household_id"]

    df_census["person_id"] = np.arange(len(df_census))

    household_sizes = np.repeat(household_sizes, household_multiplicators)
    household_count = np.sum(household_multiplicators)
    df_census.loc[:, "household_id"] = np.repeat(np.arange(household_count), household_sizes)

    # Select sample from 100% population
    selector = random.random(household_count) < sampling_rate
    selector = np.repeat(selector, household_sizes)
    df_census = df_census[selector]

    del df_census["weight"]
    return df_census
