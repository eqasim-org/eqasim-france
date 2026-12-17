"""
Writes the synthetic population to the output folder: persons, households,
activities, trips and vehicles, as tables and as spatial files.

Each file is written in the formats listed in `output_formats`: `csv`
(semicolon-separated) and `parquet` for the tables, `gpkg` and `geoparquet` for
the spatial files. With `output_location_ids`, the activities, households and
homes files also have a `location_id` column, and the commutes files
`home_location_id` and `work_location_id`. The GeoPackage
metadata (change date, bounds) are normalized, so that the files are identical
between runs.

Output files, written to `output_path` with the `output_prefix` prefix:

- `persons.csv` / `persons.parquet`: one row per person, with columns
  `person_id`, `household_id`, `age`, `employed`, `studies`, `sex`,
  `socioprofessional_class`, `professional_activity`, `has_driving_license`,
  `has_pt_subscription`, `census_person_id`, `hts_person_id`, the
  `extra_enriched_attributes` and the person-level `census_attributes`;
- `households.csv` / `households.parquet`: one row per household, with columns
  `household_id`, `car_availability`, `bike_availability`, `use_motorcycle`,
  `number_of_cars`, `number_of_motorcycles`, `number_of_vehicles`,
  `number_of_bikes`, `income` (monthly household income),
  `census_household_id`, `housing_type` (with `use_housing_type`), the
  household-level `census_attributes`, and the zone of the home (`iris_id`,
  `commune_id`, `departement_id` and `region_id`);
- `activities.csv` / `activities.parquet`: one row per activity, with columns
  `person_id`, `household_id`, `activity_index`, `iris_id`, `commune_id`,
  `departement_id`, `region_id`, `preceding_trip_index` and
  `following_trip_index` (-1 when there is none), `purpose`, `start_time`,
  `end_time`, `is_first` and `is_last`;
- `trips.csv` / `trips.parquet`: one row per trip, with columns `person_id`,
  `trip_index`, `preceding_activity_index`, `following_activity_index`,
  `departure_time`, `arrival_time`, `preceding_purpose`, `following_purpose`,
  `is_first` and `is_last`; with `mode_choice`, the trips are merged with the
  trips of the MATSim mode choice, which adds `mode` among other columns;
- `vehicle_types.csv` / `vehicle_types.parquet` and `vehicles.csv` /
  `vehicles.parquet`: the vehicle types and the vehicles of
  `synthesis.vehicles.vehicles`;
- `activities.gpkg` / `activities.geoparquet`: the activities, with their
  location as point geometry;
- `homes.gpkg` / `homes.geoparquet`: one point per household, with columns
  `household_id`, `iris_id`, `commune_id`, `departement_id`, `region_id` and
  `geometry`;
- `commutes.gpkg` / `commutes.geoparquet`: one line from home to work per
  person with a home and a work activity, with column `person_id` (and
  `home_location_id` and `work_location_id` with `output_location_ids`);
- `trips.gpkg` / `trips.geoparquet`: the trips, with a line geometry from the
  preceding to the following activity location;
- `legs.csv` and `pt_legs.csv`, only with `mode_choice`: the legs and the public
  transport legs of the MATSim mode choice, copied (and decompressed if
  needed).
"""

import shutil
import geopandas as gpd
import pandas as pd
import shapely.geometry as geo
import os, datetime, json
import sqlite3
import math
import numpy as np
from analysis.synthesis.population import ANALYSIS_FOLDER
import zstandard

def configure(context):
    context.stage("synthesis.population.enriched")

    context.stage("synthesis.population.activities")
    context.stage("synthesis.population.trips")

    context.stage("synthesis.vehicles.vehicles")

    context.stage("synthesis.population.spatial.locations")

    context.stage("documentation.meta_output")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")
    context.config("output_formats", ["csv", "gpkg"])
    context.config("sampling_rate")
    context.config("output_location_ids", False)
    context.config("extra_enriched_attributes", [])
    context.config("census_attributes", [])
    context.config("use_housing_type", False)

    if context.config("mode_choice", False):
        context.stage("matsim.simulation.prepare")


def validate(context):
    output_path = context.config("output_path")

    if not os.path.isdir(output_path):
        raise RuntimeError("Output directory must exist: %s" % output_path)

def clean_gpkg(path):
    '''
    Make GPKG files time and OS independent.

    In GeoPackage metadata:
    - replace last_change date with a placeholder, and
    - round coordinates.

    This allow for comparison of output digests between runs and between OS.
    '''
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    for table_name, min_x, min_y, max_x, max_y in cur.execute(
        "SELECT table_name, min_x, min_y, max_x, max_y FROM gpkg_contents"
    ):
        cur.execute(
            "UPDATE gpkg_contents " +
            "SET last_change='2000-01-01T00:00:00Z', min_x=?, min_y=?, max_x=?, max_y=? " +
            "WHERE table_name=?",
            (math.floor(min_x), math.floor(min_y), math.ceil(max_x), math.ceil(max_y), table_name)
        )
    conn.commit()
    conn.close()

def execute(context):
    output_path = context.config("output_path")
    output_prefix = context.config("output_prefix")
    output_formats = context.config("output_formats")
    location_column = ["location_id"] if context.config("output_location_ids") else []

    # Prepare persons
    df_persons = context.stage("synthesis.population.enriched").rename(
        columns = { "has_license": "has_driving_license" }
    )

    columns = [
        "person_id", "household_id",
        "age", "employed", "studies", "sex", "socioprofessional_class",
        "professional_activity",
        "has_driving_license", "has_pt_subscription",
        "census_person_id", "hts_person_id"
    ] + context.config("extra_enriched_attributes")
    
    for attribute in context.config("census_attributes"):
        if attribute.get("scope", "person") == "person":
            columns.append(attribute["name"])
    
    df_persons = df_persons[columns]
    if "csv" in output_formats:
        df_persons.to_csv("%s/%spersons.csv" % (output_path, output_prefix), sep = ";", index = None, lineterminator = "\n")
    if "parquet" in output_formats:
        df_persons.to_parquet("%s/%spersons.parquet" % (output_path, output_prefix))

    # Prepare activities
    df_activities = context.stage("synthesis.population.activities").rename(
        columns = { "trip_index": "following_trip_index" }
    )

    df_activities = pd.merge(
        df_activities, df_persons[["person_id", "household_id"]], on = "person_id")

    df_activities["preceding_trip_index"] = df_activities["following_trip_index"].shift(1)
    df_activities.loc[df_activities["is_first"], "preceding_trip_index"] = -1
    df_activities["preceding_trip_index"] = df_activities["preceding_trip_index"].astype(int)
    # Prepare spatial data sets
    df_locations = context.stage("synthesis.population.spatial.locations")[[
        "person_id",  "iris_id", "commune_id","departement_id","region_id","activity_index", "geometry"
    ] + location_column]

    df_activities = pd.merge(df_activities, df_locations[[
        "person_id", "iris_id", "commune_id","departement_id","region_id","activity_index", "geometry"
    ] + location_column], how = "left", on = ["person_id", "activity_index"])

    # Prepare spatial activities
    df_spatial = gpd.GeoDataFrame(df_activities[[
            "person_id", "household_id", "activity_index",
            "iris_id", "commune_id","departement_id","region_id",
            "preceding_trip_index", "following_trip_index",
            "purpose", "start_time", "end_time",
            "is_first", "is_last", "geometry"
        ] + location_column], crs = df_locations.crs)
    df_spatial = df_spatial.astype({'purpose': 'str', "departement_id": 'str'})

    # Write activities
    df_activities = df_activities[[
        "person_id", "household_id", "activity_index",
        "iris_id", "commune_id","departement_id","region_id",
        "preceding_trip_index", "following_trip_index",
        "purpose", "start_time", "end_time",
        "is_first", "is_last"
    ] + location_column]

    if "csv" in output_formats:
        df_activities.to_csv("%s/%sactivities.csv" % (output_path, output_prefix), sep = ";", index = None, lineterminator = "\n")
    if "parquet" in output_formats:
        df_activities.to_parquet("%s/%sactivities.parquet" % (output_path, output_prefix))

    # Prepare households
    columns = [
        "household_id", "car_availability", "bike_availability", "use_motorcycle",
        "number_of_cars", "number_of_motorcycles",
        "number_of_vehicles", "number_of_bikes",
        "income", "census_household_id"
    ]

    if context.config("use_housing_type"):
        columns.append("housing_type")

    for attribute in context.config("census_attributes"):
        if attribute.get("scope", "person") == "household":
            columns.append(attribute["name"])

    df_households = context.stage("synthesis.population.enriched").rename(
        columns = { "household_income": "income" }
    ).drop_duplicates("household_id")[columns]

    df_households = pd.merge(df_households,df_activities[df_activities["purpose"] == "home"][["household_id",
        "iris_id", "commune_id","departement_id","region_id"] + location_column].drop_duplicates("household_id"),how="left")

    if "csv" in output_formats:
        df_households.to_csv("%s/%shouseholds.csv" % (output_path, output_prefix), sep = ";", index = None, lineterminator = "\n")
    if "parquet" in output_formats:
        df_households.to_parquet("%s/%shouseholds.parquet" % (output_path, output_prefix))

    # Prepare trips
    df_trips = context.stage("synthesis.population.trips").rename(
        columns = {
            "is_first_trip": "is_first",
            "is_last_trip": "is_last"
        }
    )

    df_trips["preceding_activity_index"] = df_trips["trip_index"]
    df_trips["following_activity_index"] = df_trips["trip_index"] + 1

    df_trips = df_trips[[
        "person_id", "trip_index",
        "preceding_activity_index", "following_activity_index",
        "departure_time", "arrival_time",
        "preceding_purpose", "following_purpose",
        "is_first", "is_last"
    ]]

    if context.config("mode_choice"):
        trips_path = "%s/mode_choice/output_trips.csv" % context.path("matsim.simulation.prepare")
        if not os.path.exists(trips_path):
            trips_path = "%s/mode_choice/output_trips.csv.zst" % context.path("matsim.simulation.prepare")

        df_mode_choice = pd.read_csv(
            trips_path,
            delimiter = ";")

        df_mode_choice = df_mode_choice.rename(columns={"person_trip_id": "trip_index"})
        columns_to_keep = ["person_id", "trip_index"]
        columns_to_keep.extend([c for c in df_trips.columns if c not in df_mode_choice.columns])
        df_trips = df_trips[columns_to_keep]
        df_trips = pd.merge(df_trips, df_mode_choice, on = [
            "person_id", "trip_index"], how="left", validate = "one_to_one")

        pt_legs_path = "%s/mode_choice/output_pt_legs.csv" % context.path("matsim.simulation.prepare")
        if not os.path.exists(pt_legs_path):
            pt_legs_path = "%s/mode_choice/output_pt_legs.csv.zst" % context.path("matsim.simulation.prepare")

        output_pt_legs_path = "%s/%spt_legs.csv" % (output_path, output_prefix)
        if pt_legs_path.endswith(".zst"):
            with zstandard.open(pt_legs_path, "rb") as f_in:
                with open(output_pt_legs_path, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
        else:
            shutil.copy(pt_legs_path, output_pt_legs_path)

        legs_path = "%s/mode_choice/output_legs.csv" % context.path("matsim.simulation.prepare")
        if not os.path.exists(legs_path):
            legs_path = "%s/mode_choice/output_legs.csv.zst" % context.path("matsim.simulation.prepare")

        output_legs_path = "%s/%slegs.csv" % (output_path, output_prefix)
        if legs_path.endswith(".zst"):
            with zstandard.open(legs_path, "rb") as f_in:
                with open(output_legs_path, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
        else:
            shutil.copy(legs_path, output_legs_path)

        assert not np.any(df_trips["mode"].isna())

    if "csv" in output_formats:
        df_trips.to_csv("%s/%strips.csv" % (output_path, output_prefix), sep = ";", index = None, lineterminator = "\n")
    if "parquet" in output_formats:
        df_trips.to_parquet("%s/%strips.parquet" % (output_path, output_prefix))

    # Prepare vehicles
    df_vehicle_types, df_vehicles = context.stage("synthesis.vehicles.vehicles")

    if "csv" in output_formats:
        df_vehicle_types.to_csv("%s/%svehicle_types.csv" % (output_path, output_prefix), sep = ";", index = None, lineterminator = "\n")
        df_vehicles.to_csv("%s/%svehicles.csv" % (output_path, output_prefix), sep = ";", index = None, lineterminator = "\n")
    if "parquet" in output_formats:
        df_vehicle_types.to_parquet("%s/%svehicle_types.parquet" % (output_path, output_prefix))
        df_vehicles.to_parquet("%s/%svehicles.parquet" % (output_path, output_prefix))


    if "gpkg" in output_formats:
        path = "%s/%sactivities.gpkg" % (output_path, output_prefix)
        df_spatial.to_file(path, driver = "GPKG")
        clean_gpkg(path)
    if "geoparquet" in output_formats:
        path = "%s/%sactivities.geoparquet" % (output_path, output_prefix)
        df_spatial.to_parquet(path)

    # Write spatial homes
    df_spatial_homes = df_spatial[
        df_spatial["purpose"] == "home"
    ].drop_duplicates("household_id")[[
        "household_id","iris_id", "commune_id", "departement_id", "region_id", "geometry"
    ] + location_column]
    if "gpkg" in output_formats:
        path = "%s/%shomes.gpkg" % (output_path, output_prefix)
        df_spatial_homes.to_file(path, driver = "GPKG")
        clean_gpkg(path)
    if "geoparquet" in output_formats:
        path = "%s/%shomes.geoparquet" % (output_path, output_prefix)
        df_spatial_homes.to_parquet(path)

    # Write spatial commutes
    df_spatial = pd.merge(
        df_spatial[df_spatial["purpose"] == "home"].drop_duplicates("person_id")[["person_id", "geometry"] + location_column].rename(columns = { "geometry": "home_geometry", "location_id": "home_location_id" }),
        df_spatial[df_spatial["purpose"] == "work"].drop_duplicates("person_id")[["person_id", "geometry"] + location_column].rename(columns = { "geometry": "work_geometry", "location_id": "work_location_id" })
    )

    df_spatial["geometry"] = gpd.GeoSeries([
        geo.LineString(od)
        for od in zip(df_spatial["home_geometry"], df_spatial["work_geometry"])
    ], crs = df_locations.crs)

    df_spatial = df_spatial.drop(columns = ["home_geometry", "work_geometry"])
    if "gpkg" in output_formats:
        path = "%s/%scommutes.gpkg" % (output_path, output_prefix)
        df_spatial.to_file(path, driver = "GPKG")
        clean_gpkg(path)
    if "geoparquet" in output_formats:
        path = "%s/%scommutes.geoparquet" % (output_path, output_prefix)
        df_spatial.to_parquet(path)

    # Write spatial trips
    df_spatial = pd.merge(df_trips, df_locations[[
        "person_id", "activity_index", "geometry"
    ]].rename(columns = {
        "activity_index": "preceding_activity_index",
        "geometry": "preceding_geometry"
    }), how = "left", on = ["person_id", "preceding_activity_index"])

    df_spatial = pd.merge(df_spatial, df_locations[[
        "person_id", "activity_index", "geometry"
    ]].rename(columns = {
        "activity_index": "following_activity_index",
        "geometry": "following_geometry"
    }), how = "left", on = ["person_id", "following_activity_index"])

    df_spatial["geometry"] = [
        geo.LineString(od)
        for od in zip(df_spatial["preceding_geometry"], df_spatial["following_geometry"])
    ]

    df_spatial = df_spatial.drop(columns = ["preceding_geometry", "following_geometry"])

    df_spatial = gpd.GeoDataFrame(df_spatial, crs = df_locations.crs)
    df_spatial["following_purpose"] = df_spatial["following_purpose"].astype(str)
    df_spatial["preceding_purpose"] = df_spatial["preceding_purpose"].astype(str)

    if "mode" in df_spatial:
        df_spatial["mode"] = df_spatial["mode"].astype(str)

    if "gpkg" in output_formats:
        path = "%s/%strips.gpkg" % (output_path, output_prefix)
        df_spatial.to_file(path, driver = "GPKG")
        clean_gpkg(path)
    if "geoparquet" in output_formats:
        path = "%s/%strips.geoparquet" % (output_path, output_prefix)
        df_spatial.to_parquet(path)
