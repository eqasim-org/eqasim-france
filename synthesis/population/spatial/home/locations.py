import data.spatial.utils as spatial_utils
import numpy as np
import pandas as pd
import geopandas as gpd
import data.census.dwelling_attributes as dwelling_attributes

HOUSING_TYPES = ("single", "double", "collective")

# Describes how the home location of a household has been found when matching
# by construction period, in the order in which the candidates are examined
CONSTRUCTION_PERIOD_MATCHES = [
    "period_and_housing_type", # same period and same housing type
    "period", # same period
    "adjacent_period_and_housing_type", # neighboring period and same housing type
    "adjacent_period", # neighboring period
    "none", # no candidate, the earlier draw is kept
    "unknown" # the household has no construction period, the earlier draw is kept
]

def configure(context):
    context.stage("synthesis.population.spatial.home.zones")
    context.stage("synthesis.locations.home.locations")
    context.config("home_location_source", "addresses")
    
    context.config("random_seed")
    context.config("use_housing_type", False)

    context.config("use_construction_period", False)
    context.config("construction_period_tolerance", 1)

def validate(context):
    if context.config("use_construction_period"):
        if context.config("home_location_source") == "tiles":
            raise RuntimeError(
                "Matching home locations by construction period (use_construction_period) requires "
                "building information, which is not available with home_location_source = tiles")

        tolerance = context.config("construction_period_tolerance")

        if not isinstance(tolerance, int) or tolerance < 0:
            raise RuntimeError("Option construction_period_tolerance must be a non-negative integer")

def _get_housing_types(housing):
    # Translates the number of housing units of a location into the census housing type
    housing = np.asarray(housing, dtype = float)

    return np.select(
        [housing == 1, housing == 2, housing >= 3], HOUSING_TYPES, default = "none")

def _get_construction_period_candidates(period, housing_type, location_periods, location_types, tolerance):
    """
    Yields the location candidates for a household with the given construction
    period (and housing type, if not None), from the strictest to the loosest
    selection. Locations without construction period are never selected here.
    """
    for distance in range(tolerance + 1):
        f_period = (location_periods >= 0) & (np.abs(location_periods - period) == distance)
        prefix = "period" if distance == 0 else "adjacent_period"

        if housing_type is not None:
            yield "{}_and_housing_type".format(prefix), f_period & (location_types == housing_type)

        yield prefix, f_period

def _sample_locations(context, args):
    # Extract data sets
    df_locations = context.data("df_locations")
    df_homes = context.data("df_homes")

    # Extract task parameters
    iris_id, random_seed = args

    # Select home candidates and locations for the selected IRIS
    df_homes = df_homes[df_homes["iris_id"] == iris_id].copy()
    df_locations = df_locations[df_locations["iris_id"] == iris_id].copy()

    # Verify counts
    home_count = len(df_homes)
    location_count = len(df_locations)

    assert location_count > 0
    assert home_count > 0

    # Perform sampling
    random = np.random.default_rng(random_seed)

    cdf = np.cumsum(df_locations["weight"].values)
    cdf /= cdf[-1]

    indices = np.array([np.count_nonzero(cdf < u) 
        for u in random.random(size = home_count)])

    if context.config("use_housing_type"):
        # we already have a basic random assignment
        # now we override it if desired
        assert "housing" in df_locations, "Home locations do not contain housing information. Are you using home_location_source = addresses?"

        for housing_type in ("single", "double", "collective"):
            f_homes = df_homes["housing_type"].eq(housing_type)

            if housing_type == "single":
                f_locations = df_locations["housing"].eq(1)
            elif housing_type == "double":
                f_locations = df_locations["housing"].eq(2)
            else:
                f_locations = df_locations["housing"].ge(3)

            home_count = np.count_nonzero(f_homes)
            location_count = np.count_nonzero(f_locations)

            home_selector = np.where(f_homes)[0]
            location_selector = np.where(f_locations)[0]

            if home_count > 0 and location_count > 0:
                cdf = np.cumsum(df_locations.loc[f_locations, "weight"].values)
                cdf /= cdf[-1]

                indices[home_selector] = location_selector[np.array([np.count_nonzero(cdf < u) 
                    for u in random.random(size = home_count)])]

    if context.config("use_construction_period"):
        # we already have a random assignment (by housing type, if requested)
        # now we override it for the households which have a construction period
        assert "construction_period" in df_locations, "Home locations do not contain construction periods. Are you using home_location_source = tiles?"

        tolerance = context.config("construction_period_tolerance")
        weights = df_locations["weight"].values.astype(float)

        home_periods = dwelling_attributes.get_construction_period_indices(df_homes["construction_period"])
        location_periods = dwelling_attributes.get_construction_period_indices(df_locations["construction_period"])

        home_types, location_types = None, None
        if context.config("use_housing_type"):
            home_types = df_homes["housing_type"].astype(str).values
            location_types = _get_housing_types(df_locations["housing"])

        matches = np.array(["unknown"] * len(df_homes), dtype = object)

        for period in range(len(dwelling_attributes.CONSTRUCTION_PERIODS)):
            for housing_type in (HOUSING_TYPES if home_types is not None else (None,)):
                f_homes = home_periods == period

                if housing_type is not None:
                    f_homes &= home_types == housing_type

                home_count = np.count_nonzero(f_homes)
                if home_count == 0: continue

                matches[f_homes] = "none"

                for match, f_locations in _get_construction_period_candidates(
                    period, housing_type, location_periods, location_types, tolerance):

                    if np.sum(weights[f_locations]) > 0.0:
                        cdf = np.cumsum(weights[f_locations])
                        cdf /= cdf[-1]

                        indices[f_homes] = np.where(f_locations)[0][
                            np.searchsorted(cdf, random.random(size = home_count))]

                        matches[f_homes] = match
                        break

        df_homes["construction_period_match"] = matches

    # Apply selection
    df_homes["geometry"] = df_locations.iloc[indices]["geometry"].values
    df_homes["location_id"] = df_locations.iloc[indices]["location_id"].values
    
    # Update progress
    context.progress.update()

    return gpd.GeoDataFrame(df_homes, crs = df_locations.crs)

def execute(context):
    random = np.random.default_rng(context.config("random_seed"))

    df_homes = context.stage("synthesis.population.spatial.home.zones")
    df_locations = context.stage("synthesis.locations.home.locations")
                   
    # Sample locations for home
    unique_iris_ids = sorted(set(df_homes["iris_id"].unique()))

    with context.progress(label = "Sampling home locations ...", total = len(unique_iris_ids)):
        with context.parallel(dict(
            df_locations = df_locations, df_homes = df_homes
        )) as parallel:
            seeds = random.integers(10000, size = len(unique_iris_ids))
            df_homes = pd.concat(parallel.map(_sample_locations, zip(unique_iris_ids, seeds)))

    if context.config("use_construction_period"):
        # Report how the home locations have been found
        print("Matching of home locations by construction period:")
        counts = df_homes["construction_period_match"].value_counts()

        for match in CONSTRUCTION_PERIOD_MATCHES:
            if match.endswith("_and_housing_type") and not context.config("use_housing_type"): continue

            count = counts.get(match, 0)
            print("  {}: {} households ({:.2f}%)".format(match, count, 100 * count / len(df_homes)))

    out = ["household_id", "commune_id", "location_id", "geometry"]
        
    return df_homes[out]
