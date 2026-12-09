"""
Computes the weighted marginal distributions of the filtered census, used as reference
for the synthetic population.

Marginals include the total, each person and household attribute of
`analysis.marginals` (age class, sex, employment, studies, socioprofessional class,
household size class, number of vehicles class), their pairwise crossings, and the
department and municipality alone or crossed with the person attributes (person level)
or the household attributes (household level).

Output: a dict with keys `person` and `household`. Each value is a dict that maps a
marginal (tuple of column names, empty for the total) to a DataFrame with one row per
combination of values, the marginal columns and `weight` (weighted number of persons
or households). The total marginal has columns `total` and `weight`.
"""

import analysis.statistics as stats
import analysis.marginals as marginals

def configure(context):
    context.stage("data.census.filtered")

def execute(context):
    person_marginals = marginals.combine(
        marginals.TOTAL_MARGINAL,

        marginals.CENSUS_PERSON_MARGINALS,
        marginals.CENSUS_HOUSEHOLD_MARGINALS,

        marginals.cross(marginals.CENSUS_PERSON_MARGINALS, marginals.CENSUS_PERSON_MARGINALS),
        marginals.cross(marginals.CENSUS_HOUSEHOLD_MARGINALS, marginals.CENSUS_HOUSEHOLD_MARGINALS),

        marginals.cross(marginals.CENSUS_PERSON_MARGINALS, marginals.CENSUS_HOUSEHOLD_MARGINALS),

        marginals.SPATIAL_MARGINALS,
        marginals.cross(marginals.SPATIAL_MARGINALS, marginals.CENSUS_PERSON_MARGINALS)
    )

    household_marginals = marginals.combine(
        marginals.TOTAL_MARGINAL,

        marginals.CENSUS_HOUSEHOLD_MARGINALS,

        marginals.cross(marginals.CENSUS_HOUSEHOLD_MARGINALS, marginals.CENSUS_HOUSEHOLD_MARGINALS),

        marginals.SPATIAL_MARGINALS,
        marginals.cross(marginals.SPATIAL_MARGINALS, marginals.CENSUS_HOUSEHOLD_MARGINALS)
    )

    df_persons = context.stage("data.census.filtered")
    marginals.prepare_classes(df_persons)

    df_households = df_persons.drop_duplicates("household_id").copy()

    return dict(
        person = stats.marginalize(df_persons, person_marginals),
        household = stats.marginalize(df_households, household_marginals)
    )
