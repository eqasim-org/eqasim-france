"""
Samples candidate work and education places for the persons who need one, as
many per home municipality as such persons, from the commuting flows (OD
matrices).

A person needs a work (or education) location when employed (or studying) or
when having a trip to or from work (or education). For each home municipality,
the destination municipalities are drawn from the OD matrix, then the locations
within each destination in proportion to their weight (number of employees for
work places). Unless `education_location_source` is `bpe`, education places are
sampled separately for each `age_range`, among the matching education types
(`C1` for primary school, `C2` for middle school, `C3` for high school, `C4` to
`C6` for higher education). The candidates are assigned to the persons by
`synthesis.population.spatial.primary.locations`.

Output: a dict of three DataFrames:

- `work_candidates`: one row per required work location, with columns
  `origin_id` (home municipality), `destination_id` (municipality of the
  location) and `location_id`;
- `education_candidates`: the same for the education locations;
- `persons`: the persons who need a work or education location, with columns
  `person_id`, `household_id`, `age_range`, `commune_id` (home municipality),
  `requires_work_location` and `requires_education_location`.
"""

import pandas as pd
import numpy as np

def configure(context):
    context.stage("data.od.weighted")

    context.stage("synthesis.locations.education")
    context.stage("synthesis.locations.work")

    context.stage("synthesis.population.spatial.home.zones")
    context.stage("synthesis.population.enriched")
    context.stage("synthesis.population.trips")

    context.config("output_path")
    context.config("random_seed")
    context.config("education_location_source", "bpe")

EDUCATION_MAPPING = {
    "primary_school": ["C1"],
    "middle_school": ["C2"],
    "high_school": ["C3"],
    "higher_education": ["C4", "C5", "C6"]}

def sample_destination_municipalities(context, arguments):
    # Load data
    origin_id, count, random_seed = arguments
    df_od = context.data("df_od")

    # Prepare state
    random = np.random.default_rng(random_seed)
    df_od = df_od[df_od["origin_id"] == origin_id].copy()

    # Sample destinations
    weights = df_od["weight"].values.astype(np.float64) # conversion for multinomial
    weights = weights / np.sum(weights)

    df_od["count"] = random.multinomial(count, weights)
    df_od = df_od[df_od["count"] > 0]

    context.progress.update()
    return df_od[["origin_id", "destination_id", "count"]]

def sample_locations(context, arguments):
    # Load data
    destination_id, random_seed = arguments
    df_locations, df_flow = context.data("df_locations"), context.data("df_flow")

    # Prepare state
    random = np.random.default_rng(random_seed)
    df_locations = df_locations[df_locations["commune_id"] == destination_id]
    
    # Determine demand
    df_flow = df_flow[df_flow["destination_id"] == destination_id]
    count = df_flow["count"].sum()

    # Sample destinations
    weight = np.ones((len(df_locations),)) / len(df_locations)

    if "weight" in df_locations:
        weight = df_locations["weight"].values / df_locations["weight"].sum()
    
    location_counts = random.multinomial(count, weight)
    location_ids = df_locations["location_id"].values
    location_ids = np.repeat(location_ids, location_counts)

    # Shuffle, as otherwise it is likely that *all* copies 
    # of the first location id go to the first origin, and so on
    # note that directly shuffling location_ids gives warning in current pandas
    sorter = np.arange(len(location_ids))
    random.shuffle(sorter)
    location_ids = location_ids[sorter]

    # Construct a data set for all commutes to this zone
    origin_id = np.repeat(df_flow["origin_id"].values, df_flow["count"].values)

    df_result = pd.DataFrame.from_records(dict(
        origin_id = origin_id,
        location_id = location_ids
    ))
    df_result["destination_id"] = destination_id

    return df_result

def process(context, purpose, random, df_persons, df_od, df_locations,step_name):
    df_persons = df_persons[df_persons["requires_{}_location".format(purpose)]]

    # Sample commute flows based on population
    df_demand = df_persons.groupby("commune_id",observed=False).size().reset_index(name = "count")
    df_demand["random_seed"] = random.integers(0, int(1e6), len(df_demand))
    df_demand = df_demand[["commune_id", "count", "random_seed"]]
    df_demand = df_demand[df_demand["count"] > 0]

    df_flow = []

    with context.progress(label = "Sampling %s municipalities" % step_name, total = len(df_demand)) as progress:
        with context.parallel(dict(df_od = df_od)) as parallel:
            for df_partial in parallel.imap_unordered(sample_destination_municipalities, df_demand.itertuples(index = False, name = None)):
                df_flow.append(df_partial)

    df_flow = pd.concat(df_flow).sort_values(["origin_id", "destination_id"])

    # Sample destinations based on the obtained flows
    unique_ids = df_flow["destination_id"].unique()
    random_seeds = random.integers(0, int(1e6), len(unique_ids))

    df_result = []

    with context.progress(label = "Sampling %s destinations" % purpose, total = len(df_demand)) as progress:
        with context.parallel(dict(df_locations = df_locations, df_flow = df_flow)) as parallel:
            for df_partial in parallel.imap_unordered(sample_locations, zip(unique_ids, random_seeds)):
                df_result.append(df_partial)

    df_result = pd.concat(df_result).sort_values(["origin_id", "destination_id"])

    return df_result[["origin_id", "destination_id", "location_id"]]

def execute(context):
    # Prepare population data
    df_persons = context.stage("synthesis.population.enriched")[["person_id", "household_id", "age_range", 
        "employed", "studies"]].copy()
    df_trips = context.stage("synthesis.population.trips")

    df_persons["requires_work_location"] = df_persons["person_id"].isin(df_trips[
        (df_trips["following_purpose"] == "work") | (df_trips["preceding_purpose"] == "work")
    ]["person_id"]) | df_persons["employed"]
    
    df_persons["requires_education_location"] = df_persons["person_id"].isin(df_trips[
        (df_trips["following_purpose"] == "education") | (df_trips["preceding_purpose"] == "education")
    ]["person_id"]) | df_persons["studies"]

    df_homes = context.stage("synthesis.population.spatial.home.zones")
    df_persons = pd.merge(df_persons, df_homes, on = "household_id")

    # Prepare spatial data
    df_work_od, df_education_od = context.stage("data.od.weighted")

    # Sampling
    random = np.random.default_rng(context.config("random_seed"))

    df_locations = context.stage("synthesis.locations.work")
    df_locations["weight"] = df_locations["employees"]
    df_work = process(context, "work", random, df_persons,
        df_work_od, df_locations, "work"
    )

    df_locations = context.stage("synthesis.locations.education")
    if context.config("education_location_source") == 'bpe':
        df_education = process(context, "education", random, df_persons, df_education_od, df_locations,"education")
    else :
        df_education = []
        for prefix, education_type in EDUCATION_MAPPING.items():
            df_education.append(
                process(context, "education", random,
                    df_persons[df_persons["age_range"]==prefix],
                    df_education_od[df_education_od["age_range"]==prefix],df_locations[df_locations["education_type"].isin(education_type)],prefix)
            )
        df_education = pd.concat(df_education)

    return dict(
        work_candidates = df_work,
        education_candidates = df_education,
        persons = df_persons[df_persons["requires_work_location"] | df_persons["requires_education_location"]][[
            "person_id", "household_id", "age_range", "commune_id", "requires_work_location", "requires_education_location"
        ]]
    )
