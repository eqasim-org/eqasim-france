import synpp
import os
import pandas as pd
import numpy as np
import pytest
from . import testdata

def run_population(data_path, tmpdir, hts, update = {}, stages = []):
    cache_path = str(tmpdir.mkdir("cache"))
    output_path = str(tmpdir.mkdir("output"))

    config = dict(
        data_path = data_path, output_path = output_path,
        regions = [10, 11], sampling_rate = 1.0, hts = hts,
        random_seed = 1000, processes = 1,
        secondary_activities = dict(maximum_iterations = 10),
        maven_skip_tests = True
    )
    config.update(update)

    stages = [
        dict(descriptor = "synthesis.output"),
    ] + stages

    results = synpp.run(stages, config, working_directory = cache_path)

    assert os.path.isfile("%s/ile_de_france_activities.csv" % output_path)
    assert os.path.isfile("%s/ile_de_france_persons.csv" % output_path)
    assert os.path.isfile("%s/ile_de_france_households.csv" % output_path)
    assert os.path.isfile("%s/ile_de_france_activities.gpkg" % output_path)
    assert os.path.isfile("%s/ile_de_france_trips.gpkg" % output_path)
    assert os.path.isfile("%s/ile_de_france_meta.json" % output_path)

    expected_activities = 2961
    expected_persons = 441
    expected_households = 147
    expected_vehicles = expected_persons * 2
    expected_vehicle_types = 2

    if "with_motorcycles" in update and update["with_motorcycles"] is True:
        expected_vehicles = expected_persons * 3
        expected_vehicle_types += 1 # add default motorcycle type
        if "vehicles_method" in update and update["vehicles_method"] == "fleet_sample":
            expected_vehicle_types += 47 # add all motorcycle types

    if "vehicles_method" in update and update["vehicles_method"] == "fleet_sample":
        expected_vehicle_types += 16 # add all car types

    assert expected_activities == len(pd.read_csv("%s/ile_de_france_activities.csv" % output_path, usecols = ["household_id"], sep = ";"))
    assert expected_persons == len(pd.read_csv("%s/ile_de_france_persons.csv" % output_path, usecols = ["household_id"], sep = ";"))
    assert expected_households == len(pd.read_csv("%s/ile_de_france_households.csv" % output_path, usecols = ["household_id"], sep = ";"))
    assert expected_vehicles == len(pd.read_csv("%s/ile_de_france_vehicles.csv" % output_path, usecols = ["vehicle_id"], sep = ";"))
    assert expected_vehicle_types == len(pd.read_csv("%s/ile_de_france_vehicle_types.csv" % output_path, usecols = ["type_id"], sep = ";"))

    # results of the requested stages, in the same order (the first one is synthesis.output)
    return { "output_path": output_path, "results": results }

def test_population_with_entd(data_path, tmpdir):
    run_population(data_path, tmpdir, "entd")

def test_population_with_egt(data_path, tmpdir):
    run_population(data_path, tmpdir, "egt")

def test_population_with_mode_choice(data_path, tmpdir):
    run_population(data_path, tmpdir, "entd", { "mode_choice": True })

def test_population_with_fleet_sample(data_path, tmpdir):
    run_population(data_path, tmpdir, "entd", { 
        "vehicles_method": "fleet_sample",
        "vehicles_year": 2021
    })

def test_population_with_bhepop2_income(data_path, tmpdir):
    run_population(data_path, tmpdir, "egt", { 
        "income_assignation_method": "bhepop2"
    })

def test_population_with_urban_type(data_path, tmpdir):
    results = run_population(data_path, tmpdir, "entd", {
        "use_urban_type": True,
        "matching_attributes": [
            "urban_type", "*default*"
        ],
        "matching_minimum_observations": 5
    }, [
        dict(descriptor = "synthesis.population.enriched"),
        dict(descriptor = "synthesis.population.spatial.home.zones"),
        dict(descriptor = "data.spatial.urban_type")
    ])["results"]

    df_persons, df_homes, df_urban_type = results[1:]

    # Every person has an urban type
    assert "urban_type" in df_persons
    assert not df_persons["urban_type"].isna().any()

    # The urban type of a household is the one of its home municipality, which is drawn
    # in home.zones for households that the census does not locate by municipality
    df_expected = pd.merge(
        df_homes[["household_id", "commune_id"]].astype({ "commune_id": str }),
        df_urban_type[["commune_id", "urban_type"]].astype({ "commune_id": str }),
        on = "commune_id"
    ).rename(columns = { "urban_type": "expected_urban_type" })

    df_households = pd.merge(
        df_persons[["household_id", "commune_id", "urban_type"]].drop_duplicates("household_id"),
        df_expected[["household_id", "expected_urban_type"]],
        on = "household_id"
    )

    assert len(df_households) == df_persons["household_id"].nunique()
    assert (df_households["urban_type"].astype(str) == df_households["expected_urban_type"].astype(str)).all()

    # The test data must contain households whose municipality is unknown in the census
    # Otherwise the previous part does not check anything
    assert (df_households["commune_id"] == "undefined").any()

def test_population_with_urban_type_and_egt(data_path, tmpdir):
    run_population(data_path, tmpdir, "egt", { 
        "use_urban_type": True, 
        "matching_attributes": [
            "urban_type", "*default*"
        ],
        "matching_minimum_observations": 5
    })

def test_population_with_motorcycles(data_path, tmpdir):
    run_population(data_path, tmpdir, "entd", {
        "with_motorcycles": True,
        "vehicles_method": "fleet_sample",
        "vehicles_year": 2021
    })

def test_population_with_secondary_activity_force_model(data_path, tmpdir):
    run_population(data_path, tmpdir, "entd", { 
        "secondary_activities": dict(chain_solver = "force_model", maximum_iterations = 10)
    })

def test_population_with_location_information(data_path, tmpdir):
    output_path = run_population(data_path, tmpdir, "entd", { 
        "output_location_ids": True
    }, [
        dict(descriptor = "synthesis.locations.output.home"),
        dict(descriptor = "synthesis.locations.output.work"),
        dict(descriptor = "synthesis.locations.output.education"),
        dict(descriptor = "synthesis.locations.output.secondary"),
        dict(descriptor = "synthesis.locations.output.buildings")
    ])["output_path"]

    df = pd.read_csv("%s/ile_de_france_households.csv" % output_path, sep = ";", nrows = 1)
    assert "location_id" in df

    df = pd.read_csv("%s/ile_de_france_activities.csv" % output_path, sep = ";", nrows = 1)
    assert "location_id" in df

    os.path.isfile("{}/ile_de_france_home_locations.gpkg".format(output_path))
    os.path.isfile("{}/ile_de_france_work_locations.gpkg".format(output_path))
    os.path.isfile("{}/ile_de_france_education_locations.gpkg".format(output_path))
    os.path.isfile("{}/ile_de_france_secondary_locations.gpkg".format(output_path))
    os.path.isfile("{}/ile_de_france_buildings.gpkg".format(output_path))

def test_population_with_census_attributes(data_path, tmpdir):
    output_path = run_population(data_path, tmpdir, "entd", { 
        "census_attributes": [
            { "name": "household_type", "raw": "MODV", "scope": "household" },
            { "name": "rooms", "raw": "NBPI" },
        ]
    })["output_path"]

    df = pd.read_csv("%s/ile_de_france_persons.csv" % output_path, sep = ";", nrows = 2)
    assert "rooms" in df

    df = pd.read_csv("%s/ile_de_france_households.csv" % output_path, sep = ";", nrows = 2)
    assert "household_type" in df

def test_housing_type(data_path, tmpdir):
    output_path = run_population(data_path, tmpdir, "entd", { 
        "use_housing_type": True
    })["output_path"]

    df = pd.read_csv("%s/ile_de_france_households.csv" % output_path, sep = ";", nrows = 2)
    assert "housing_type" in df

def test_construction_period(data_path, tmpdir):
    output_path = run_population(data_path, tmpdir, "entd", { 
        "use_construction_period": True
    })["output_path"]

    df = pd.read_csv("%s/ile_de_france_households.csv" % output_path, sep = ";", nrows = 2)
    assert "construction_period" in df

def run_home_locations(data_path, cache_path, update = {}):
    config = dict(
        data_path = data_path, regions = [10, 11], sampling_rate = 1.0,
        random_seed = 1000, processes = 1
    )
    config.update(update)

    df_homes, df_households, df_locations = synpp.run([
        dict(descriptor = "synthesis.population.spatial.home.locations"),
        dict(descriptor = "synthesis.population.spatial.home.zones"),
        dict(descriptor = "synthesis.locations.home.locations"),
    ], config, working_directory = cache_path)

    housing = df_locations["housing"]
    df_locations = df_locations.assign(housing_type = "none")
    df_locations.loc[housing == 1, "housing_type"] = "single"
    df_locations.loc[housing == 2, "housing_type"] = "double"
    df_locations.loc[housing >= 3, "housing_type"] = "collective"

    # Attach the attributes of the selected location to each household
    df = pd.merge(df_households, df_homes[["household_id", "location_id"]], on = "household_id")
    assert len(df) == len(df_households)

    df = pd.merge(df, df_locations[["location_id", "construction_period", "housing_type"]].rename(columns = {
        "construction_period": "location_construction_period", "housing_type": "location_housing_type"
    }), on = "location_id")
    assert len(df) == len(df_households)

    for column in ("iris_id", "construction_period", "housing_type"):
        df[column] = df[column].astype(str)
        df_locations[column] = df_locations[column].astype(str)

    df["matches_period"] = df["construction_period"] == df["location_construction_period"]
    df["matches_housing_type"] = df["housing_type"] == df["location_housing_type"]

    # Find out for which households a matching location is available
    available = set(zip(df_locations["iris_id"], df_locations["construction_period"]))
    df["has_period"] = [
        key in available for key in zip(df["iris_id"], df["construction_period"])]

    available = set(zip(df_locations["iris_id"], df_locations["construction_period"], df_locations["housing_type"]))
    df["has_period_and_housing_type"] = [
        key in available for key in zip(df["iris_id"], df["construction_period"], df["housing_type"])]

    return df[df["construction_period"] != "unknown"]

def test_construction_period_matching(data_path, tmpdir):
    cache_path = str(tmpdir.mkdir("cache"))

    df_reference = run_home_locations(data_path, cache_path)
    assert np.count_nonzero(df_reference["has_period"]) > 20

    # Without housing type: if a location of the same construction period is
    # available in the zone, the household must obtain one of them
    df = run_home_locations(data_path, cache_path, { "use_construction_period": True })

    assert df.loc[df["has_period"], "matches_period"].all()
    assert df["matches_period"].mean() > df_reference["matches_period"].mean()

    # With housing type: same as above, but the selected location has the same
    # housing type as well if such a location is available in the zone
    df = run_home_locations(data_path, cache_path, {
        "use_construction_period": True, "use_housing_type": True
    })

    assert np.count_nonzero(df["has_period_and_housing_type"]) > 10

    assert df.loc[df["has_period"], "matches_period"].all()
    assert df.loc[df["has_period_and_housing_type"], "matches_housing_type"].all()
    assert df["matches_period"].mean() > df_reference["matches_period"].mean()

def test_construction_period_requires_buildings():
    import synthesis.population.spatial.home.locations as stage

    class Context:
        def config(self, option):
            return {
                "use_construction_period": True, "construction_period_tolerance": 1,
                "home_location_source": "tiles"
            }[option]

    # The tiles do not provide any information on the buildings
    with pytest.raises(RuntimeError, match = "construction period"):
        stage.validate(Context())

def test_home_zone_imputation_dwellings(data_path, tmpdir):
    run_population(data_path, tmpdir, "entd", {
        "home_zone_imputation": "dwellings"
    })

def run_home_zones(data_path, cache_path, update = {}):
    config = dict(
        data_path = data_path, regions = [10, 20], sampling_rate = 1.0,
        random_seed = 1000, processes = 1
    )
    config.update(update)

    df_zones, df_population = synpp.run([
        dict(descriptor = "synthesis.population.spatial.home.zones"),
        dict(descriptor = "synthesis.population.sampled")
    ], config, working_directory = cache_path)

    # Attach the initial information of the census to the imputed zones
    df_population = df_population.drop_duplicates("household_id")[[
        "household_id", "commune_id", "iris_id", "canton_id"
    ]].rename(columns = { "commune_id": "census_commune_id", "iris_id": "census_iris_id" })

    df = pd.merge(df_zones, df_population, on = "household_id")
    assert len(df) == len(df_zones)

    return df.astype({ column: str for column in df.columns if column != "household_id" })

def test_home_zone_imputation_matching(data_path, tmpdir):
    cache_path = str(tmpdir.mkdir("cache"))

    df_reference = run_home_zones(data_path, cache_path)
    df = run_home_zones(data_path, cache_path, { "home_zone_imputation": "dwellings" })

    # Zones that are known from the census are not modified
    f = df["census_commune_id"] != "undefined"
    assert (df.loc[f, "commune_id"] == df.loc[f, "census_commune_id"]).all()

    f = df["census_iris_id"] != "undefined"
    assert (df.loc[f, "iris_id"] == df.loc[f, "census_iris_id"]).all()

    # Households without municipality are located in a municipality without
    # IRIS, which is part of the canton of the household if it is known ...
    df_reference = df_reference[df_reference["census_commune_id"] == "undefined"]
    df = df[df["census_commune_id"] == "undefined"]

    assert len(df) > 20
    assert df["iris_id"].str.endswith("0000").all()
    assert (df["commune_id"].str[:2] == df["departement_id"]).all()

    f_canton = df["canton_id"] != "1CZZ"
    assert np.count_nonzero(f_canton) > 10 and np.count_nonzero(~f_canton) > 0

    assert (df.loc[f_canton, "commune_id"].apply(testdata.get_canton) == df.loc[f_canton, "canton_id"]).all()
    assert not (df_reference["commune_id"].apply(testdata.get_canton) == df_reference["canton_id"]).all()

    # ... and in which dwellings of the same type exist. In the test data, there
    # are only houses in the municipalities with an odd number, and only
    # appartments in the others. This is true for ordinary dwellings.
    df = df[df["construction_period"] != "unknown"]
    assert len(df) > 20

    f_house = df["housing_type"].isin(["single", "double"])
    f_odd = df["commune_id"].str[-1].astype(int) % 2 == 1

    assert np.count_nonzero(f_house) > 5 and np.count_nonzero(~f_house) > 5
    assert (f_house == f_odd).all()

    df_reference = df_reference[df_reference["construction_period"] != "unknown"]
    f_house = df_reference["housing_type"].isin(["single", "double"])
    f_odd = df_reference["commune_id"].str[-1].astype(int) % 2 == 1
    assert not (f_house == f_odd).all()

def test_home_zone_imputation_levels():
    import synthesis.population.spatial.home.zones as stage

    # Two municipalities with four small IRIS each. Old dwellings are only
    # located in the first IRIS of A and in the second IRIS of B.
    df_candidates = pd.DataFrame({
        "context": ["A"] * 4 + ["B"] * 4 + ["C"] * 2,
        "zone_id": ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4", "C1", "C2"],
        "population": [100.0] * 8 + [0.0, 0.0]
    })

    df_dwellings = pd.DataFrame({
        "zone_id": ["A1", "A2", "A3", "B1", "B2", "B3", "B3"],
        "construction_period": ["old", "new", "new", "new", "old", "new", "recent"],
        "housing_type": ["single"] * 7,
        "weight": [50.0, 50.0, 150.0, 20.0, 20.0, 20.0, 1.0],
        "observations": [20, 20, 60, 10, 10, 10, 1]
    })

    count = 1000

    df_target = pd.DataFrame({
        "context": ["A"] * count + ["B"] * count + ["C"] * 10 + ["D"] * 10,
        "construction_period": (["old"] * 400 + ["new"] * 400 + ["recent"] * 200) * 2 + ["old"] * 20,
        "housing_type": "single", "ordinary": True
    })
    df_target.loc[df_target.index % 10 == 9, "ordinary"] = False

    levels = [["housing_type", "construction_period"], ["housing_type"], []]

    df_result = stage._impute_zones(np.random.default_rng(0),
        df_target, df_candidates, df_dwellings, levels, 5)

    df = df_target.join(df_result)

    # Zones are only drawn among the candidates of the context
    f = df["context"] != "D"
    assert not df.loc[f, "zone_id"].isna().any()
    assert (df.loc[f, "zone_id"].str[0] == df.loc[f, "context"]).all()

    # The households are located where the dwellings of their period are
    f = df["ordinary"] & (df["construction_period"] == "old")
    assert (df.loc[f & (df["context"] == "A"), "zone_id"] == "A1").all()
    assert (df.loc[f & (df["context"] == "B"), "zone_id"] == "B2").all()
    assert (df.loc[f & df["context"].isin(["A", "B"]), "level"] == "housing_type+construction_period").all()

    f = df["ordinary"] & (df["construction_period"] == "new") & (df["context"] == "A")
    shares = df.loc[f, "zone_id"].value_counts(normalize = True)
    assert set(shares.index) == { "A2", "A3" }
    assert abs(shares["A3"] - 0.75) < 0.1

    # There are not enough recent dwellings, hence all dwellings of the type are used
    f = df["ordinary"] & (df["construction_period"] == "recent") & df["context"].isin(["A", "B"])
    assert (df.loc[f, "level"] == "housing_type").all()
    assert not (df.loc[f, "zone_id"].isin(["A4", "B4"])).any()

    shares = df.loc[f & (df["context"] == "A"), "zone_id"].value_counts(normalize = True)
    assert abs(shares["A3"] - 0.6) < 0.15

    # Outside of ordinary dwellings, and if no dwellings are known, the population is used
    f = ~df["ordinary"] | (df["context"] == "C")
    assert (df.loc[f & (df["context"] != "D"), "level"] == "population").all()
    assert "A4" in set(df.loc[~df["ordinary"], "zone_id"])
    assert set(df.loc[df["context"] == "C", "zone_id"]) == { "C1", "C2" }

    # Without candidates, nothing is imputed
    assert df.loc[df["context"] == "D", "zone_id"].isna().all()
    assert len(df_result) == len(df_target) - 10
