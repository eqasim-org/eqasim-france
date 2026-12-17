"""
Computes, for each mode, the distributions of the HTS trip distances by travel
time class, used to locate the secondary activities.

Trips between two primary activities (home, work, education) are excluded. For
each mode, the travel times are split into classes of about 200 trips, and the
weighted distribution of the distances (Euclidean, or else routed) is computed
for each class.

Output: a dict with one entry per mode, each a dict with:

- `bounds`: array of the upper bounds of the travel time classes (the last one
  is infinite);
- `distributions`: list with one dict per class, with the sorted distance
  `values`, their `weights` (HTS person weights) and their cumulative
  distribution `cdf`.
"""

import numpy as np
import pandas as pd

def configure(context):
    context.stage("data.hts.processed", alias = "hts")

def calculate_bounds(values, bin_size):
    values = np.sort(values)

    bounds = []
    current_count = 0
    previous_bound = None

    for value in values:
        if value == previous_bound:
            continue

        if current_count < bin_size:
            current_count += 1
        else:
            current_count = 0
            bounds.append(value)
            previous_bound = value

    if len(bounds) > 0:
        bounds[-1] = np.inf
    else:
        bounds.append(np.inf)
        
    return bounds

def execute(context):
    # Prepare data
    df_households, df_persons, df_trips = context.stage("hts")

    df_trips = pd.merge(df_trips, df_persons[["person_id", "person_weight"]].rename(columns = { "person_weight": "weight" }))
    df_trips["travel_time"] = df_trips["arrival_time"] - df_trips["departure_time"]

    distance_column = "euclidean_distance" if "euclidean_distance" in df_trips else "routed_distance"
    df = df_trips[["mode", "travel_time", distance_column, "weight", "preceding_purpose", "following_purpose"]].rename(columns = { distance_column: "distance" })

    # Filtering
    primary_activities = ["home", "work", "education"]
    df = df[~(
        df["preceding_purpose"].isin(primary_activities) &
        df["following_purpose"].isin(primary_activities)
    )]

    # Calculate distributions
    modes = df["mode"].unique()

    bin_size = 200
    distributions = {}

    for mode in modes:
        # First calculate bounds by unique values
        f_mode = df["mode"] == mode
        bounds = calculate_bounds(df[f_mode]["travel_time"].values, bin_size)

        distributions[mode] = dict(bounds = np.array(bounds), distributions = [])

        # Second, calculate distribution per band
        for lower_bound, upper_bound in zip([-np.inf] + bounds[:-1], bounds):
            f_bound = (df["travel_time"] > lower_bound) & (df["travel_time"] <= upper_bound)

            # Set up distribution
            values = df[f_mode & f_bound]["distance"].values
            weights = df[f_mode & f_bound]["weight"].values

            sorter = np.argsort(values)
            values = values[sorter]
            weights = weights[sorter]

            cdf = np.cumsum(weights)
            cdf /= cdf[-1]

            # Write distribution
            distributions[mode]["distributions"].append(dict(cdf = cdf, values = values, weights = weights))

    return distributions
