"""
Selects the household travel survey (HTS) given by the `hts` option and provides it
to the rest of the pipeline under a common name.

Each survey has its own chain of stages (raw, cleaned, filtered and, for most
surveys, reweighted). This stage forwards the final stage of the chosen chain: the
filtered stage for `mobisurvstd` and `egt`, the reweighted stage for `entd`,
`emp`, `edgt_lyon`, `edgt_44` and `emc2`.

Output: a tuple `(df_households, df_persons, df_trips)` of DataFrames with the
standard HTS columns defined in `data.hts.hts`, plus survey-specific columns:

- households, one row per household: `household_id`, `household_weight`,
  `household_size`, `number_of_vehicles`, `number_of_bikes`, `departement_id`,
  `consumption_units` and, for some surveys, `income_class` or `urban_type`;
- persons, one row per person: `person_id`, `household_id`, `person_weight`, `age`,
  `sex`, `employed`, `studies`, `has_license`, `has_pt_subscription`,
  `number_of_trips`, `departement_id`, `trip_weight`, `is_passenger`,
  `socioprofessional_class` and, for some surveys, `weekday` and, for the EGT with
  `use_urban_type`, `urban_type`;
- trips, one row per trip: `person_id`, `trip_id`, `trip_weight`,
  `departure_time`, `arrival_time`, `trip_duration`, `activity_duration` (in
  seconds), `preceding_purpose`, `following_purpose`, `is_first_trip`,
  `is_last_trip`, `mode`, `origin_departement_id`, `destination_departement_id`,
  `euclidean_distance` and, for some surveys, `routed_distance` (in meters).
"""

def configure(context):
    hts = context.config("hts")

    # "mobisurvstd" is a legacy alias for "nemobi"
    if hts in ("nemobi", "mobisurvstd"):
        context.stage("data.hts.nemobi.filtered", alias = "hts")
    elif hts == "egt":
        context.stage("data.hts.egt.filtered", alias = "hts")
    elif hts == "entd":
        context.stage("data.hts.entd.reweighted", alias = "hts")
    elif hts == "edgt_lyon":
        context.stage("data.hts.edgt_lyon.reweighted", alias = "hts")
    elif hts == "edgt_44":
        context.stage("data.hts.edgt_44.reweighted", alias = "hts")
    elif hts == "emp":
        context.stage("data.hts.emp.reweighted", alias = "hts")
    elif hts == "emc2":
        context.stage("data.hts.emc2_33.reweighted", alias = "hts")
    else:
        raise RuntimeError("Unknown HTS: %s" % hts)

def execute(context):
    df_households, df_persons, df_trips = context.stage("hts")
    return df_households, df_persons, df_trips
