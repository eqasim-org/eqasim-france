"""
Keeps only the EMC2 Gironde persons who answered the trip questionnaire and gives
them the weights defined for these persons.

The persons without trip information (`number_of_trips = -1`) are removed, and
the `person_weight` of the remaining persons is replaced by `trip_weight` (the
survey weight `COEQ` of the persons who answered the trip questionnaire).

Output: a tuple `(df_households, df_persons, df_trips)` of DataFrames with the
columns of `data.hts.emc2_33.filtered`.
"""


def configure(context):
    context.stage("data.hts.emc2_33.filtered")

def execute(context):
    df_households, df_persons, df_trips = context.stage("data.hts.emc2_33.filtered")

    # 1) Filter persons for which we don't have trip information
    df_persons = df_persons[df_persons["number_of_trips"] >= 0].copy()

    # 2) Override weights with the correct weights for the people which have trip information
    df_persons["person_weight"] = df_persons["trip_weight"]

    return df_households, df_persons, df_trips
