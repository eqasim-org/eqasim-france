"""
Computes the marginal distributions of several synthetic populations generated with
different random seeds, to compare them with the census and HTS references.

Marginals are those of `ANALYSIS_PERSON_MARGINALS` and `ANALYSIS_HOUSEHOLD_MARGINALS`
in `analysis.marginals`: each person and household attribute and their pairwise
crossings. Persons and households are counted without weights, i.e. counts are not
scaled by the sampling rate.

Output: a dict with keys `person` and `household`. Each value is a dict that maps a
marginal (tuple of column names) to a DataFrame with one row per combination of values,
the marginal columns and statistics of the count over the `acquisition_sample_size`
populations: `mean`, `median`, `min`, `max`, `q5`, `q10`, `q90` and `q95`.
"""

import analysis.bootstrapping as bs
import analysis.statistics as stats
import analysis.marginals as marginals

def configure(context):
    acquisition_sample_size = context.config("acquisition_sample_size")
    bs.configure(context, "synthesis.population.enriched", acquisition_sample_size)

def execute(context):
    acquisition_sample_size = context.config("acquisition_sample_size")

    person_marginals = []
    household_marginals = []

    for df in bs.get_stages(context, "synthesis.population.enriched", acquisition_sample_size):
        marginals.prepare_classes(df)

        person_marginals.append(stats.marginalize(df, marginals.ANALYSIS_PERSON_MARGINALS, weight_column = None))
        household_marginals.append(stats.marginalize(df.drop_duplicates("household_id"), marginals.ANALYSIS_HOUSEHOLD_MARGINALS, weight_column = None))

    person_marginals = stats.combine_marginals(person_marginals)
    household_marginals = stats.combine_marginals(household_marginals)

    person_marginals = stats.apply_per_marginal(person_marginals, stats.analyze_sample_and_flatten)
    household_marginals = stats.apply_per_marginal(household_marginals, stats.analyze_sample_and_flatten)

    return dict(person = person_marginals, household = household_marginals)
