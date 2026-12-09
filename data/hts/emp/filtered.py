"""
Filters out the EMP persons who live outside of the study area, and keeps the
columns used by the rest of the pipeline.

If `filter_hts` is set, only the persons living in the requested départements are
kept; the households and trips are then reduced to the remaining persons. The trips
are not filtered by origin and destination, which are unknown in the EMP. The
result is checked with `data.hts.hts.check`.

Output: a tuple `(df_households, df_persons, df_trips)` of DataFrames with the
standard HTS columns defined in `data.hts.hts`, plus `urban_type` and
`income_class` for households and `routed_distance` (in meters) for trips. The
persons not surveyed for trips are still included, with `number_of_trips = -1`.
"""

import data.hts.hts as hts
import numpy as np

def configure(context):
    context.stage("data.hts.emp.cleaned")
    context.stage("data.spatial.codes")

    context.config("filter_hts",True)
def execute(context):
    filter_emp = context.config("filter_hts") 
    df_codes = context.stage("data.spatial.codes")

    df_households, df_persons, df_trips = context.stage("data.hts.emp.cleaned")

    if filter_emp : 
        # Filter for non-residents
        requested_departments = df_codes["departement_id"].unique()
        f = df_persons["departement_id"].astype(str).isin(requested_departments) # pandas bug!
        df_persons = df_persons[f]

        # Filter for people going outside of the area (because they have NaN distances)
        remove_ids = set()

        remove_ids |= set(df_persons[
            ~df_persons["departement_id"].isin(requested_departments)
        ])

        df_persons = df_persons[~df_persons["person_id"].isin(remove_ids)]

        # Only keep trips and households that still have a person
        df_trips = df_trips[df_trips["person_id"].isin(df_persons["person_id"].unique())]
        df_households = df_households[df_households["household_id"].isin(df_persons["household_id"])]

    # Finish up
    df_households = df_households[hts.HOUSEHOLD_COLUMNS + ["urban_type", "income_class"]]
    df_persons = df_persons[hts.PERSON_COLUMNS]
    df_trips = df_trips[hts.TRIP_COLUMNS + ["routed_distance"]]

    hts.check(df_households, df_persons, df_trips)

    return df_households, df_persons, df_trips
