"""
Assigns locations to the secondary activities (activities other than home,
work and education) of the synthetic persons.

For each chain of secondary activities, between known locations (home, work,
education) or not, distances are drawn from the HTS distributions for the mode
and travel time of each trip. The distance distributions are first adjusted by
mode for calibration (longer distances for `pt` and `car_passenger`, shorter
for `walk`). The chain is then placed in space with a gravity model, or with
the force model when `secondary_activities.chain_solver` is `force_model`, and
each point is moved to the nearest secondary location of its purpose (any
location for `other`, a location of a type drawn from
`escort_locations_activities` with `escort_locations_weights` for `escort`).
This is repeated, at most 20 times (fewer if
`secondary_activities.maximum_iterations` is lower), until the distances match
the sampled ones within a tolerance depending on the mode, and the best
solution is kept.

Output: a tuple with:

- a GeoDataFrame of secondary activity locations, one row per activity, with
  columns `person_id`, `activity_index`, `location_id` and `geometry`;
- a DataFrame with one row per chain, with columns `valid` (true when the
  tolerance is met), `size` (number of activities), `assignment_iterations`,
  `relaxation_iterations` and `person_id`.
"""

import numpy as np
import pandas as pd
import multiprocessing as mp
import shapely.geometry as geo
import geopandas as gpd

from synthesis.population.spatial.secondary.problems import find_assignment_problems

def configure(context):
    context.stage("synthesis.population.trips")

    context.stage("synthesis.population.sampled")
    context.stage("synthesis.population.spatial.home.locations")
    context.stage("synthesis.population.spatial.primary.locations")

    context.stage("synthesis.population.spatial.secondary.distance_distributions")
    context.stage("synthesis.locations.secondary")

    context.config("random_seed")
    context.config("processes", volatile = True)

    context.config("secondary_activities.maximum_iterations", np.inf)

    chain_solver = context.config("secondary_activities.chain_solver", "default")
    assert chain_solver in ("default", "force_model")

    if chain_solver == "force_model":
        context.stage("synthesis.population.spatial.secondary.force_model.force_field")

    # Locations for escort activities are drawn from the activity types below, with the given
    # probabilities. For example, there is a 70% probability that a escort activity is drawn from
    # "education" locations.
    # The probabilities were derived from observed escort activities in an aggregation of travel
    # surveys.
    context.config("escort_locations_activities", ["education", "leisure", "task", "transport", "shop"])
    context.config("escort_locations_weights", [0.71, 0.16, 0.07, 0.05, 0.01])

def validate(context):
    activities = context.config("escort_locations_activities")
    weights = context.config("escort_locations_weights")
    assert len(activities) == len(weights), (
        "`escort_locations_activities` and `escort_locations_weights` must have the same length"
    )

def prepare_locations(context):
    # Load persons and their primary locations
    df_home = context.stage("synthesis.population.spatial.home.locations")
    df_work, df_education = context.stage("synthesis.population.spatial.primary.locations")
    crs = df_home.crs

    df_home = df_home.rename(columns = { "geometry": "home" })
    df_work = df_work.rename(columns = { "geometry": "work" })
    df_education = df_education.rename(columns = { "geometry": "education" })

    df_locations = context.stage("synthesis.population.sampled")[["person_id", "household_id"]]
    df_locations = pd.merge(df_locations, df_home[["household_id", "home"]], how = "left", on = "household_id")
    df_locations = pd.merge(df_locations, df_work[["person_id", "work"]], how = "left", on = "person_id")
    df_locations = pd.merge(df_locations, df_education[["person_id", "education"]], how = "left", on = "person_id")

    return df_locations[["person_id", "home", "work", "education"]].sort_values(by = "person_id"), crs

def prepare_destinations(context):
    df_locations = context.stage("synthesis.locations.secondary")

    data = {}

    for activity, group in df_locations.groupby("activity_type"):
        data[activity] = dict(
            identifiers = group["location_id"].values,
            locations = np.column_stack((group.geometry.x, group.geometry.y))
        )

    # Add "other" as a special purpose with all possible locations.
    data["other"] = dict(
        identifiers = df_locations["location_id"].values,
        locations = np.column_stack((df_locations.geometry.x, df_locations.geometry.y))
    )

    return data

def resample_cdf(cdf, factor):
    if factor >= 0.0:
        cdf = cdf * (1.0 + factor * np.arange(1, len(cdf) + 1) / len(cdf))
    else:
        cdf = cdf * (1.0 + abs(factor) - abs(factor) * np.arange(1, len(cdf) + 1) / len(cdf))

    cdf /= cdf[-1]
    return cdf

def resample_distributions(distributions, factors):
    for mode, mode_distributions in distributions.items():
        for distribution in mode_distributions["distributions"]:
            distribution["cdf"] = resample_cdf(distribution["cdf"], factors[mode])

from synthesis.population.spatial.secondary.rda import AssignmentSolver, DiscretizationErrorObjective, GravityChainSolver, AngularTailSolver, GeneralRelaxationSolver
from synthesis.population.spatial.secondary.components import CustomDistanceSampler, CustomDiscretizationSolver, CandidateIndex, CustomFreeChainSolver
from synthesis.population.spatial.secondary.force_model.solver import ForceFieldChainSolver

def execute(context):
    # Load trips and primary locations
    df_trips = context.stage("synthesis.population.trips").sort_values(by = ["person_id", "trip_index"])
    df_trips["travel_time"] = df_trips["arrival_time"] - df_trips["departure_time"]
    df_primary, crs = prepare_locations(context)

    # in case it exists, replace motorcycle mode by car for this location algorithm where we don't need the distinction
    df_trips.loc[df_trips["mode"] == "motorcycle", "mode"] = "car"

    # Prepare data
    distance_distributions = context.stage("synthesis.population.spatial.secondary.distance_distributions")
    destinations = prepare_destinations(context)

    # Optional data for force model
    force_field_data = None
    if context.config("secondary_activities.chain_solver") == "force_model":
        force_field_data = context.stage("synthesis.population.spatial.secondary.force_model.force_field")

    # Resampling for calibration
    resample_distributions(distance_distributions, dict(
        car = 0.0, car_passenger = 0.1, pt = 0.5, bike = 0.0, walk = -0.5
    ))

    # Segment into subsamples
    processes = context.config("processes")

    unique_person_ids = df_trips["person_id"].unique()
    number_of_persons = len(unique_person_ids)
    unique_person_ids = np.array_split(unique_person_ids, processes)

    random = np.random.default_rng(context.config("random_seed"))
    random_seeds = random.integers(10000, size = processes)

    # Create batch problems for parallelization
    batches = []

    for index in range(processes):
        batches.append((
            df_trips[df_trips["person_id"].isin(unique_person_ids[index])],
            df_primary[df_primary["person_id"].isin(unique_person_ids[index])],
            random_seeds[index], crs
        ))

    # Run algorithm in parallel
    with context.progress(label = "Assigning secondary locations to persons", total = number_of_persons):
        with context.parallel(processes = processes, data = dict(
            distance_distributions = distance_distributions,
            destinations = destinations,
            force_field_data = force_field_data
        )) as parallel:
            df_locations, df_convergence = [], []

            for df_locations_item, df_convergence_item in parallel.imap_unordered(process, batches):
                df_locations.append(df_locations_item)
                df_convergence.append(df_convergence_item)

    df_locations = pd.concat(df_locations).sort_values(by = ["person_id", "activity_index"])
    df_convergence = pd.concat(df_convergence)

    print("Success rate:", df_convergence["valid"].mean())

    return df_locations, df_convergence

def process(context, arguments):
  df_trips, df_primary, random_seed, crs = arguments

  # Set up RNG
  random = np.random.default_rng(random_seed)
  maximum_iterations = context.config("secondary_activities.maximum_iterations")

  # Set up discretization solver
  destinations = context.data("destinations")
  candidate_index = CandidateIndex(destinations)
  discretization_solver = CustomDiscretizationSolver(
      candidate_index,
      random,
      escort_activities=context.config("escort_locations_activities"),
      escort_weights=context.config("escort_locations_weights")
  )

  # Set up distance sampler
  distance_distributions = context.data("distance_distributions")
  distance_sampler = CustomDistanceSampler(
        maximum_iterations = min(1000, maximum_iterations),
        random = random,
        distributions = distance_distributions)

  # Set up relaxation solver; currently, we do not consider tail problems.
  chain_solver_option = context.config("secondary_activities.chain_solver")
  if chain_solver_option == "default":
    chain_solver = GravityChainSolver(
      random = random, eps = 10.0, lateral_deviation = 10.0, alpha = 0.1,
      maximum_iterations = min(1000, maximum_iterations))
  elif chain_solver_option == "force_model":
    grid_parameters, force_field_data = context.data("force_field_data")
    chain_solver = ForceFieldChainSolver(grid_parameters, force_field_data,
      random = random, maximum_iterations = min(1000, maximum_iterations))

  tail_solver = AngularTailSolver(random = random)
  free_solver = CustomFreeChainSolver(random, candidate_index)

  relaxation_solver = GeneralRelaxationSolver(chain_solver, tail_solver, free_solver)

  # Set up assignment solver
  thresholds = dict(
    car = 200.0, car_passenger = 200.0, pt = 200.0,
    bike = 100.0, walk = 100.0
  )

  assignment_objective = DiscretizationErrorObjective(thresholds = thresholds)
  assignment_solver = AssignmentSolver(
      distance_sampler = distance_sampler,
      relaxation_solver = relaxation_solver,
      discretization_solver = discretization_solver,
      objective = assignment_objective,
      maximum_iterations = min(20, maximum_iterations)
      )

  df_locations = []
  df_convergence = []

  last_person_id = None

  for problem in find_assignment_problems(df_trips, df_primary):
      result = assignment_solver.solve(problem)

      starting_activity_index = problem["activity_index"]

      for index, (identifier, location) in enumerate(zip(result["discretization"]["identifiers"], result["discretization"]["locations"])):
          df_locations.append((
              problem["person_id"], starting_activity_index + index, identifier, geo.Point(location)
          ))

      df_convergence.append((
          result["valid"], problem["size"], result["iterations"], result["relaxation"]["iterations"], problem["person_id"]
      ))

      if problem["person_id"] != last_person_id:
          last_person_id = problem["person_id"]
          context.progress.update()

  df_locations = pd.DataFrame.from_records(df_locations, columns = ["person_id", "activity_index", "location_id", "geometry"])
  df_locations = gpd.GeoDataFrame(df_locations, crs = crs)
  assert not df_locations["geometry"].isna().any()

  df_convergence = pd.DataFrame.from_records(df_convergence, columns = ["valid", "size", "assignment_iterations", "relaxation_iterations", "person_id"])
  return df_locations, df_convergence
