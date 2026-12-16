import numpy as np
import pandas as pd
import geopandas as gpd
import pickle
import polars as pl
import glob

def configure(context):
    context.stage("synthesis.population.spatial.primary.candidates")
    context.stage("synthesis.population.enriched")
    context.stage("synthesis.population.activities")
    context.stage("synthesis.population.spatial.no_home_office_locations")
    context.stage("synthesis.population.spatial.primary.candidates")
    context.stage("synthesis.population.spatial.home.locations")
    context.stage("synthesis.population.spatial.commute_distance")
    context.stage("synthesis.locations.work")
    context.config("home_office", None)
    context.config("extra_enriched_attributes", [])
    context.config("census_attributes", [])
    context.config("output_location_ids", False)
    context.config("use_housing_type", False)
    context.config("weekday", "workday")
    context.config("income_com_path", "filosofi_2021/indic-struct-distrib-revenu-2021-COMMUNES_XLSX.zip")
    context.config("income_com_xlsx", "FILO2021_DISP_COM.xlsx")


def get_persons_df(context):
    df_persons = context.stage("synthesis.population.enriched").rename(
        columns={"has_license": "has_driving_license"}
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
    return df_persons

def get_activities_df(context, df_persons=None):
    if df_persons is None:
        df_persons = get_persons_df(context)
    location_column = ["location_id"] if context.config("output_location_ids") else []
    df_activities = context.stage("synthesis.population.activities").rename(
        columns={"trip_index": "following_trip_index"}
    )

    df_activities = pd.merge(
        df_activities, df_persons[["person_id", "household_id"]], on="person_id")

    df_activities["preceding_trip_index"] = df_activities["following_trip_index"].shift(1)
    df_activities.loc[df_activities["is_first"], "preceding_trip_index"] = -1
    df_activities["preceding_trip_index"] = df_activities["preceding_trip_index"].astype(int)
    # Prepare spatial data sets
    df_locations = context.stage("synthesis.population.spatial.no_home_office_locations")[[
                                                                               "person_id", "iris_id", "commune_id",
                                                                               "departement_id", "region_id",
                                                                               "activity_index", "geometry"
                                                                           ] + location_column]

    df_activities = pd.merge(df_activities, df_locations[[
                                                             "person_id", "iris_id", "commune_id", "departement_id",
                                                             "region_id", "activity_index", "geometry"
                                                         ] + location_column], how="left",
                             on=["person_id", "activity_index"])

    # Prepare spatial activities
    df_spatial = gpd.GeoDataFrame(df_activities[[
                                                    "person_id", "household_id", "activity_index",
                                                    "iris_id", "commune_id", "departement_id", "region_id",
                                                    "preceding_trip_index", "following_trip_index",
                                                    "purpose", "start_time", "end_time",
                                                    "is_first", "is_last", "geometry"
                                                ] + location_column], crs=df_locations.crs)

    # Write activities
    df_activities = df_activities[[
                                      "person_id", "household_id", "activity_index",
                                      "iris_id", "commune_id", "departement_id", "region_id",
                                      "preceding_trip_index", "following_trip_index",
                                      "purpose", "start_time", "end_time",
                                      "is_first", "is_last"
                                  ] + location_column]
    return df_activities, df_spatial

def get_households_df(context, df_activities=None):
    if df_activities is None:
        df_activities = get_activities_df(context)[0]

    location_column = ["location_id"] if context.config("output_location_ids") else []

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
        columns={"household_income": "income"}
    ).drop_duplicates("household_id")[columns]

    df_households = pd.merge(df_households, df_activities[df_activities["purpose"] == "home"][["household_id",
                                                                                               "iris_id", "commune_id",
                                                                                               "departement_id",
                                                                                               "region_id"] + location_column].drop_duplicates(
        "household_id"), how="left")
    return df_households

def get_homes_gdf(context, df_spatial=None):
    if df_spatial is None:
        df_spatial = get_activities_df(context)[1]
    location_column = ["location_id"] if context.config("output_location_ids") else []
    df_spatial_homes = df_spatial[
        df_spatial["purpose"] == "home"
        ].drop_duplicates("household_id")[[
                                              "household_id", "iris_id", "commune_id", "departement_id", "region_id",
                                              "geometry"
                                          ] + location_column]
    return df_spatial_homes


def define_distance_ordering(df_persons, df_candidates, progress):
    indices = []

    f_available = np.ones((len(df_candidates),), dtype=bool)
    costs = np.ones((len(df_candidates),)) * np.inf

    commute_coordinates = np.vstack([
        df_candidates["geometry"].x.values,
        df_candidates["geometry"].y.values
    ]).T

    for home_coordinate, commute_distance in zip(df_persons["home_location"], df_persons["commute_distance"]):
        home_coordinate = np.array([home_coordinate.x, home_coordinate.y])
        distances = np.sqrt(np.sum((commute_coordinates[f_available] - home_coordinate) ** 2, axis=1))
        costs[f_available] = np.abs(distances - commute_distance)

        selected_index = np.argmin(costs)
        indices.append(selected_index)
        f_available[selected_index] = False
        costs[selected_index] = np.inf

        progress.update()

    assert len(set(indices)) == len(df_candidates)

    return indices

def process_municipality(context, origin_id):
    # Load data
    df_candidates, df_persons = context.data("df_candidates"), context.data("df_persons")

    # Find relevant records
    df_persons = df_persons[df_persons["commune_id"] == origin_id][[
        "person_id", "home_location", "commute_distance"
    ]].copy()
    df_candidates = df_candidates[df_candidates["origin_id"] == origin_id]

    # From previous step, this should be equal!
    assert len(df_persons) == len(df_candidates)

    indices = define_distance_ordering(df_persons, df_candidates, context.progress)
    df_candidates = df_candidates.iloc[indices]

    df_candidates["person_id"] = df_persons["person_id"].values
    df_candidates = df_candidates.rename(columns=dict(destination_id="commune_id"))

    return df_candidates[["person_id", "commune_id", "location_id", "geometry"]]

def process(context, purpose, df_persons, df_candidates):
    unique_ids = df_candidates["origin_id"].unique()

    df_result = []

    with context.progress(label="Distributing %s destinations" % purpose, total=len(df_persons)) as progress:
        with context.parallel(dict(df_persons=df_persons, df_candidates=df_candidates)) as parallel:
            for df_partial in parallel.imap_unordered(process_municipality, unique_ids):
                df_result.append(df_partial)

    return pd.concat(df_result).sort_index()

def get_base_work(context):


    data = context.stage("synthesis.population.spatial.primary.candidates")
    df_persons = data["persons"]

    # Separate data set
    df_work = df_persons[df_persons["requires_work_location"]]

    # Attach home locations
    df_home = context.stage("synthesis.population.spatial.home.locations")

    df_work = pd.merge(df_work, df_home[["household_id", "geometry"]].rename(columns={
        "geometry": "home_location"
    }), how="left", on="household_id")

    # Attach commute distances
    df_commute_distance = context.stage("synthesis.population.spatial.commute_distance")

    df_work = pd.merge(df_work, df_commute_distance["work"], how="left", on="person_id")

    # Attach geometry
    df_locations = context.stage("synthesis.locations.work")[["location_id", "geometry"]]
    df_work_candidates = data["work_candidates"]
    df_work_candidates = pd.merge(df_work_candidates, df_locations, how="left", on="location_id")
    df_work_candidates = gpd.GeoDataFrame(df_work_candidates)

    # Assign destinations
    df_work = process(context, "work", df_work, df_work_candidates)
    return df_work


def find_iris(path):
    candidates = sorted(list(glob.glob("{}/*.7z".format(path))))

    if len(candidates) == 0:
        raise RuntimeError("IRIS data is not available in {}".format(path))

    if len(candidates) > 1:
        raise RuntimeError("Multiple candidates for IRIS are available in {}".format(path))

    return candidates[0]

def get_municipalities(context):

    import tempfile
    from pathlib import Path

    import geopandas as gpd
    import py7zr

    input_path = find_iris("%s/%s" % (context.config("data_path"), "iris_2025"))

    with tempfile.TemporaryDirectory() as directory:
        with py7zr.SevenZipFile(input_path) as archive:
            archive.extractall(directory)

            df_municipalities = gpd.read_file(
                Path(directory) /
                "CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2025-01-01" /
                "CONTOURS-IRIS" /
                "1_DONNEES_LIVRAISON_2025-06-00117" /
                "CONTOURS-IRIS_3-0_GPKG_LAMB93_FXX-ED2025-01-01" /
                "iris.gpkg"
            )

    df_municipalities = df_municipalities.rename(columns={
        "nom_commune": "name", "code_insee": "municipality_id"
    })[["municipality_id", "name", "geometry"]]

    df_municipalities["municipality_id"] = df_municipalities["municipality_id"].astype(str)

    df_municipalities.loc[
        df_municipalities["municipality_id"].str.startswith("75"),
        "municipality_id"] = "75056"

    df_municipalities["municipality_id"] = df_municipalities["municipality_id"].astype("category")

    df_municipalities = df_municipalities.dissolve("municipality_id", {
        "name": "first"
    }).reset_index()


    return df_municipalities


def get_density(context):
    input_density_path = "/home/tkchouaki/repos/gitlabIrt/liaison/egp-cleaning/resources/density/fichier_diffusion_2026.xlsx"


    df_municipalities = get_municipalities(context)

    df_density = pd.read_excel(input_density_path, skiprows=4)[[
        "CODGEO", "DENS"
    ]].copy().rename(columns={
        "CODGEO": "municipality_id", "DENS": "density_class"
    })[["municipality_id", "density_class"]]
    df_municipalities = pd.merge(df_municipalities, df_density, on="municipality_id")

    return df_municipalities


def create_attributes(context):
    df_households = get_households_df(context)
    df_persons = get_persons_df(context)

    df_home = get_homes_gdf(context)
    df_work = get_base_work(context)

    df_density = get_density(context)
    df_attributes = df_persons[["household_id", "person_id", "age"]].copy()

    # gender_female
    df_attributes["gender_female"] = df_persons["sex"].eq("female")

    weekday = context.config("weekday")
    if weekday == "workday":
        weekday = "monday"

    # age_class_code
    age_bounds = [17, 24, 34, 49, 64, 74]
    df_attributes["age_class_code"] = pd.cut(df_persons["age"], [-1] + age_bounds + [np.inf], right=True, labels=False)
    df_attributes["age_class_code"] += 1  # seems to be 1-based ? TODO: not sure

    # education_level
    df_attributes["education_level"] = df_persons["DIPLO"].replace({
        "ZZ": "no_studies_or_no_diploma",
        "01": "no_studies_or_no_diploma",
        "02": "no_studies_or_no_diploma",
        "03": "no_studies_or_no_diploma",
        "11": "primary",
        "12": "secondary:no_bac",  # TODO: not sure
        "13": "secondary:no_bac",  # TODO: not sure
        "14": "secondary:bac",
        "15": "secondary:bac",
        "16": "higher:at_most_bac+2",
        "16": "higher:at_most_bac+2",
        "17": "higher:at_least_bac+3",
        "17": "higher:at_least_bac+3",
        "18": "higher:at_least_bac+3",
        "19": "higher:at_least_bac+3",
    }).astype("category")

    # professional_occupation
    df_attributes["professional_occupation"] = df_persons["professional_activity"].replace({
        "student": "student",
        "full_time_worker": "worker",
        "part_time_worker": "worker",
        "retired": "other",
        "homemaker": "other",
        "under14": "other",
        "unemployed": "other",
        "other": "other"
    }).astype("category")

    # pcs_group_code
    df_attributes["pcs_group_code"] = df_persons["socioprofessional_class"]

    # has_driving_license
    df_attributes["has_driving_license"] = df_persons["has_driving_license"].map(lambda x: "yes" if x else "no")

    # has_pt_subscription
    df_attributes["has_pt_subscription"] = df_persons["has_pt_subscription"]


    # car_availability
    df_attributes = pd.merge(df_attributes, df_households[["household_id", "car_availability"]],
                             on="household_id")


    df_home_density = gpd.sjoin(df_home[["household_id", "geometry"]], df_density[["geometry", "density_class"]],
                                predicate="within").rename(columns={
        "density_class": "home_zone_density_class"
    }).drop(columns=["index_right", "geometry"])

    df_work_density = gpd.sjoin(df_work[["person_id", "geometry"]], df_density[["geometry", "density_class"]],
                                predicate="within").rename(columns={
        "density_class": "work_zone_density_class"
    }).drop(columns=["index_right", "geometry"])

    # home_zone_density_class
    df_attributes = pd.merge(df_attributes, df_home_density,
                             on="household_id", how="left")

    # work_zone_density_class
    df_attributes = pd.merge(df_attributes, df_work_density,
                             on="person_id", how="left")

    # TODO: not sure, setting density to 0 if no workplace
    df_attributes["work_zone_density_class"] = df_attributes["work_zone_density_class"].fillna(0.0).astype(int)

    # home_work_zone_density TODO: not sure how formatted
    df_attributes["home_work_zone_density"] = df_attributes["home_zone_density_class"].astype(str)
    df_attributes["home_work_zone_density"] += "-"
    df_attributes["home_work_zone_density"] += df_attributes["work_zone_density_class"].astype(str)

    df_distance = df_persons[["household_id", "person_id"]]

    df_distance = pd.merge(df_distance, df_home[["household_id", "geometry"]].rename(columns={
        "geometry": "home_geometry"
    }), on="household_id")

    df_distance = pd.merge(df_distance, df_work[["person_id", "geometry"]].rename(columns={
        "geometry": "work_geometry"
    }), on="person_id")

    df_distance = gpd.GeoDataFrame(df_distance, geometry="home_geometry", crs=df_home.crs)

    home_locations = np.array([
        df_distance["home_geometry"].x,
        df_distance["home_geometry"].y,
    ]).T

    work_locations = np.array([
        df_distance["work_geometry"].x,
        df_distance["work_geometry"].y,
    ]).T

    df_distance["commute_distance"] = np.linalg.norm(home_locations - work_locations, axis=1)
    df_distance = df_distance[["person_id", "commute_distance"]]

    # TODO: not sure how encoded
    commute_distance_classes = [1000.0, 2000.0, 5000.0, 10000.0, 20000.0]
    df_distance["commute_distance_class"] = pd.cut(df_distance["commute_distance"],
                                                   [-np.inf] + commute_distance_classes + [np.inf], labels=False)

    def get_distance_class_label(distance_class_index):
        if distance_class_index == 0:
            return "0-" + str(int(commute_distance_classes[0] / 1000)) + " km"
        label = ""
        lower_bound = int(commute_distance_classes[distance_class_index - 1] / 1000)
        label += str(lower_bound)
        if distance_class_index < len(commute_distance_classes):
            upper_bound = str(int(commute_distance_classes[distance_class_index] / 1000))
            label += "-" + str(upper_bound)
        else:
            label += "+"
        label += " km"
        return label

    df_distance["commute_distance_class"] = df_distance["commute_distance_class"].apply(get_distance_class_label)

    df_attributes = pd.merge(df_attributes, df_distance[["person_id", "commute_distance_class"]],
                             on="person_id", how="left")

    # commute_euc_distance_km
    df_distance["commute_euc_distance_km"] = df_distance["commute_distance"] / 1000
    df_attributes = pd.merge(df_attributes, df_distance[["person_id", "commute_euc_distance_km"]],
                             on="person_id", how="left")

    # TODO: Explicitly consider a 0-only class for people that do not work
    df_attributes["commute_distance_class"] = df_attributes["commute_distance_class"].fillna("0-1 km")


    # weekday
    df_attributes["weekday"] = weekday

    # Number of adults in the households
    df_attributes["nb_hh_adults"] = df_attributes["household_id"].map(
        df_persons[df_persons["age"] >= 18]["household_id"].value_counts()).fillna(1)

    # Household size
    df_attributes["household_size"] = df_attributes["household_id"].map(
        df_persons["household_id"].value_counts()).fillna(1)

    # Number of cars
    df_households = df_households.set_index("household_id")
    df_attributes["nb_cars"] = df_attributes["household_id"].map(df_households["number_of_cars"])
    df_attributes["nb_motorcycles"] = df_attributes["household_id"].map(df_households["number_of_motorcycles"])
    df_attributes["nb_bicycles"] = df_attributes["household_id"].map(df_households["number_of_bikes"])
    df_households = df_households.reset_index()

    df_attributes["commune_id"] = df_attributes["household_id"].map(df_home.set_index("household_id")["commune_id"])

    lookup = build_commune_income(context)

    df_attributes["home_insee_income_median"] = df_attributes["commune_id"].map(lookup.set_index("home_insee")["home_insee_income_median"])

    df_attributes["home_insee_income_median"] = df_attributes["home_insee_income_median"].fillna(df_attributes["home_insee_income_median"].mean())

    return df_attributes


def build_commune_income(context):
    from pathlib import Path
    from zipfile import ZipFile
    from io import BytesIO

    # 1. Read the Filosofi Excel file
    # income_com_path = "/home/tkchouaki/repos/github/eqasim-org/eqasim-france/pipeline_data/filosofi_2021/indic-struct-distrib-revenu-2021-COMMUNES_XLSX.zip"
    income_com_path = "%s/%s" % (context.config("data_path"), context.config("income_com_path"))
    # income_com_xlsx = "FILO2021_DISP_COM.xlsx"
    income_com_xlsx = context.config("income_com_xlsx")

    income_path = Path(income_com_path)
    if income_path.suffix.lower() == ".zip":
        with ZipFile(income_path, "r") as archive:
            # Match the requested Excel filename inside the ZIP.
            matches = [name for name in archive.namelist() if Path(name).name == Path(income_com_xlsx).name]
            if not matches:
                raise FileNotFoundError(f"'{income_com_xlsx}' not found in '{income_com_path}'.")
            with archive.open(matches[0]) as f:
                source = BytesIO(f.read())
    else:
        # Also support an extracted Excel file or a directory.
        source = income_path / income_com_xlsx if income_path.is_dir() else income_path
        if not source.is_file():
            raise FileNotFoundError(f"Filosofi Excel file not found: '{source}'.")
    df_income = pl.read_excel(source, sheet_name="ENSEMBLE", engine="calamine",
                              read_options={"header_row": 5}, schema_overrides={"CODGEO": pl.String})

    # Remove accidental whitespace from column names.
    df_income.columns = [col.strip() for col in df_income.columns]
    missing_cols = {"CODGEO", "Q221"} - set(df_income.columns)
    if missing_cols:
        raise ValueError(f"Required columns not found in the ENSEMBLE sheet: "
                         f"{sorted(missing_cols)}. Available columns: {df_income.columns}")

    # 2. Prepare the municipality-to-income lookup
    df_income_lookup = (df_income
                        .select([pl.col("CODGEO").cast(pl.String).str.strip_chars().alias("home_insee"),
                                 pl.col("Q221").cast(pl.Float64, strict=False).alias("home_insee_income_median")])
                        .filter(pl.col("home_insee").is_not_null()).lazy())

    # Ensure that the lookup contains at most one row per municipality.
    duplicate_codes = df_income_lookup.group_by("home_insee").len().filter(pl.col("len") > 1).limit(5).collect()
    if duplicate_codes.height:
        raise ValueError(f"Duplicate municipality codes in Filosofi lookup:\n{duplicate_codes}."
                         "Please investigate them before joining.")

    return df_income_lookup.collect().to_pandas()

def apply_estimator(estimator, df_attributes):
    df_attributes["home_office_probability"] = estimator.predict_proba(df_attributes)[:,1]
    df_attributes["home_office"] = np.random.random(len(df_attributes)) < df_attributes["home_office_probability"]

def execute(context):
    model_path = context.config("home_office")
    data = context.stage("synthesis.population.spatial.primary.candidates")
    df_persons = data["persons"][["person_id", "requires_work_location"]]
    if model_path is not None:
        df_attributes = create_attributes(context)
        # model_path = "/home/tkchouaki/repos/github/SystemX-LVMT/EMG-analysis/notebooks/models/best_random_forest_model.pkl"
        with open(model_path, "rb") as f:
            estimator = pickle.load(f)
            apply_estimator(estimator, df_attributes)
            df_persons["home_office"] = df_persons["person_id"].map(df_attributes.set_index("person_id")["home_office"])
    else:
        df_persons["home_office"] = False
    return df_persons