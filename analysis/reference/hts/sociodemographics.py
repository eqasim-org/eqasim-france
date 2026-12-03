"""
Computes the weighted marginal distributions of the HTS persons and households, used
as reference for the synthetic population.

Household attributes are joined to the persons. Marginals include the total, each
person and household attribute of `analysis.marginals` (age class, sex, employment,
studies, driving license, public transport subscription, household size class, number
of vehicles and of bicycles classes), their pairwise crossings, and the department
alone or crossed with the person attributes (person level) or the household attributes
(household level).

Output: a dict with keys `person` and `household`. Each value is a dict that maps a
marginal (tuple of column names, empty for the total) to a DataFrame with one row per
combination of values, the marginal columns and `weight` (weighted number of persons
or households). The total marginal has columns `total` and `weight`.
"""

import analysis.statistics as stats
import analysis.marginals as marginals
import pandas as pd

def configure(context):
    context.stage("data.hts.processed", alias = "hts")

def execute(context):
    df_households, df_persons, _ = context.stage("hts")

    person_columns = set(df_persons.columns)
    household_columns = set(df_households.columns)
    household_columns -= person_columns
    household_columns.add("household_id")

    df = pd.merge(df_persons, df_households[household_columns], on = "household_id")
    assert len(df_persons) == len(df)
    df_persons = df

    spatial_marginals = [("departement_id",)]

    person_marginals = marginals.combine(
        marginals.TOTAL_MARGINAL,

        marginals.HTS_PERSON_MARGINALS,
        marginals.HTS_HOUSEHOLD_MARGINALS,

        marginals.cross(marginals.HTS_PERSON_MARGINALS, marginals.HTS_PERSON_MARGINALS),
        marginals.cross(marginals.HTS_HOUSEHOLD_MARGINALS, marginals.HTS_HOUSEHOLD_MARGINALS),

        marginals.cross(marginals.HTS_PERSON_MARGINALS, marginals.HTS_HOUSEHOLD_MARGINALS),

        spatial_marginals,
        marginals.cross(spatial_marginals, marginals.HTS_PERSON_MARGINALS)
    )

    household_marginals = marginals.combine(
        marginals.TOTAL_MARGINAL,

        marginals.HTS_HOUSEHOLD_MARGINALS,
        marginals.cross(marginals.HTS_HOUSEHOLD_MARGINALS, marginals.HTS_HOUSEHOLD_MARGINALS),

        spatial_marginals,
        marginals.cross(spatial_marginals, marginals.HTS_HOUSEHOLD_MARGINALS)
    )

    marginals.prepare_classes(df_persons)
    df_households = df_persons.drop_duplicates("household_id").copy()

    df_persons = df_persons.rename(columns = { "person_weight": "weight" })
    df_households = df_households.rename(columns = { "household_weight": "weight" })

    return dict(
        person = stats.marginalize(df_persons, person_marginals),
        household = stats.marginalize(df_households, household_marginals)
    )
