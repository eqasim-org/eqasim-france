"""
Fuses the sampled census population with the matched household travel survey
(HTS) data and the household income, to obtain the final person table.

Each person gets the attributes of their matched HTS person and household
(`has_license`, `has_pt_subscription`, `is_passenger`, `number_of_bikes` and
the `extra_enriched_attributes`) and the income of their household. With
`use_urban_type`, each person also gets the urban type of the home municipality of
their household. The car availability compares the cars of the household with
the driving licenses of its members, the bike availability compares its bikes
with its size, and the education `age_range` is derived from the age. For
persons without HTS match, the HTS identifiers are set to -1 and
`has_pt_subscription` and `is_passenger` to false.

Output: a DataFrame with one row per person, with the columns of
`synthesis.population.sampled` plus `hts_person_id`, `hts_household_id`,
`has_license`, `has_pt_subscription`, `is_passenger`, the
`extra_enriched_attributes`, `number_of_bikes`, `household_income`,
`car_availability` and `bike_availability` (`all`, `some` or `none`),
`age_range` (`primary_school`, `middle_school`, `high_school` or
`higher_education`), and, with `use_urban_type`, `urban_type`.
"""

import pandas as pd

def configure(context):
    context.config("with_motorcycles", False)

    context.stage("synthesis.population.matched")
    context.stage("synthesis.population.sampled")
    context.stage("synthesis.population.income.selected")
    context.config("extra_enriched_attributes", [])

    context.stage("data.hts.processed", alias = "hts")

    if context.config("use_urban_type", False):
        context.stage("synthesis.population.spatial.home.urban_type")

ATTRIBUTE_FALLBACK = {
    "hts_household_id": { "type": int, "fill": -1 },
    "hts_person_id": { "type": int, "fill": -1 },
    "has_pt_subscription": { "type": bool, "fill": False },
    "is_passenger": { "type": bool, "fill": False }
}

def execute(context):
    # Select population columns
    df_population = context.stage("synthesis.population.sampled")

    # Attach matching information
    df_matching = context.stage("synthesis.population.matched")
    df_population = pd.merge(df_population, df_matching, on="person_id", how="left")

    initial_size = len(df_population)
    initial_person_ids = len(df_population["person_id"].unique())
    initial_household_ids = len(df_population["household_id"].unique())

    # Attach urban type, if requested
    if context.config("use_urban_type"):
        df_urban_type = context.stage("synthesis.population.spatial.home.urban_type")
        df_population = pd.merge(df_population, df_urban_type, on="household_id", how="left")

    # Attach person and household attributes from HTS
    df_hts_households, df_hts_persons, _ = context.stage("hts")
    df_hts_persons = df_hts_persons.rename(columns = { "person_id": "hts_person_id", "household_id": "hts_household_id" })
    df_hts_households = df_hts_households.rename(columns = { "household_id": "hts_household_id" })

    columns = ["hts_person_id", "hts_household_id", "has_license", "has_pt_subscription", "is_passenger"]
    extra_cols = context.config("extra_enriched_attributes")
    assert isinstance(extra_cols, list), "`extra_enriched_attributes` parameter must be a list"
    columns += extra_cols
    df_population = pd.merge(df_population, df_hts_persons[columns], on="hts_person_id", how="left")

    df_population = pd.merge(df_population, df_hts_households[[
        "hts_household_id", "number_of_bikes"
    ]], on="hts_household_id", how="left")
    df_population["number_of_bikes"] = df_population["number_of_bikes"].fillna(0)

    # Attach income
    df_income = context.stage("synthesis.population.income.selected")
    df_population = pd.merge(df_population, df_income[[
        "household_id", "household_income"
    ]], on="household_id", how="left")

    # Add car availability
    df_number_of_cars = df_population[["household_id", "number_of_cars"]].drop_duplicates("household_id")
    df_number_of_licenses = df_population[["household_id", "has_license"]].groupby("household_id").sum().reset_index().rename(columns = { "has_license": "number_of_licenses" })
    df_car_availability = pd.merge(df_number_of_cars, df_number_of_licenses)

    df_car_availability["car_availability"] = None
    df_car_availability.loc[df_car_availability["number_of_cars"] >= df_car_availability["number_of_licenses"], "car_availability"] = "all"
    df_car_availability.loc[df_car_availability["number_of_cars"] < df_car_availability["number_of_licenses"], "car_availability"] = "some"
    df_car_availability.loc[df_car_availability["number_of_cars"] == 0, "car_availability"] = "none"
    df_car_availability["car_availability"] = df_car_availability["car_availability"].astype("category")

    df_population = pd.merge(df_population, df_car_availability[["household_id", "car_availability"]])

    # Handle motorcycle use if needed (remove use_motorcycle)
    if not context.config("with_motorcycles"):
        df_population.drop(columns=["use_motorcycle"])

    # Add bike availability
    # This is done at the household level and then merged with the persons so that not-matched
    # persons have the same bike availability as their household members.
    df_bike_availability = df_population[["household_id", "number_of_bikes", "household_size"]].drop_duplicates("household_id").dropna()

    df_bike_availability["bike_availability"] = "all"
    df_bike_availability.loc[df_bike_availability["number_of_bikes"] < df_bike_availability["household_size"], "bike_availability"] = "some"
    df_bike_availability.loc[df_bike_availability["number_of_bikes"] == 0, "bike_availability"] = "none"
    df_bike_availability["bike_availability"] = df_bike_availability["bike_availability"].astype("category")

    df_population = pd.merge(df_population, df_bike_availability[["household_id", "bike_availability"]])

    # Add age range for education
    df_population["age_range"] = "higher_education"
    df_population.loc[df_population["age"]<=10,"age_range"] = "primary_school"
    df_population.loc[df_population["age"].between(11,14),"age_range"] = "middle_school"
    df_population.loc[df_population["age"].between(15,17),"age_range"] = "high_school"
    df_population["age_range"] = df_population["age_range"].astype("category")

    # Check consistency
    final_size = len(df_population)
    final_person_ids = len(df_population["person_id"].unique())
    final_household_ids = len(df_population["household_id"].unique())

    assert initial_size == final_size
    assert initial_person_ids == final_person_ids
    assert initial_household_ids == final_household_ids

    # Fallback cleaning
    for attribute, item in ATTRIBUTE_FALLBACK.items():
        df_population[attribute] = df_population[attribute].fillna(item["fill"]).astype(item["type"])

    return df_population
