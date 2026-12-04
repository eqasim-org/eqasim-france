"""
Attaches to each synthetic person the commute distances of their matched HTS
person, to work and to education.

The distances are those of the trips between home and work (or education) of
the HTS person, or are imputed from the distance distribution when the HTS
person has no such trip. Persons without HTS match have no distance.

Output: a dict of two DataFrames, each with one row per person and columns
`person_id`, `hts_person_id` and `commute_distance`:

- `work`: the commute distances to work;
- `education`: the commute distances to education.
"""

import pandas as pd

def configure(context):
    context.stage("synthesis.population.enriched")
    context.stage("data.hts.commute_distance")

def execute(context):
    df_matching = context.stage("synthesis.population.enriched")
    df_commute_distance = context.stage("data.hts.commute_distance")

    df_work = pd.merge(
        df_matching[["person_id", "hts_person_id"]],
        df_commute_distance["work"][["person_id", "commute_distance"]].rename(columns = dict(person_id = "hts_person_id")),
        how = "left"
    )

    df_education = pd.merge(
        df_matching[["person_id", "hts_person_id"]],
        df_commute_distance["education"][["person_id", "commute_distance"]].rename(columns = dict(person_id = "hts_person_id")),
        how = "left"
    )

    assert len(df_work) == len(df_matching)
    assert len(df_education) == len(df_matching)

    return dict(
        work = df_work, education = df_education
    )
