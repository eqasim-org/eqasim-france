"""
Assembles the complete MATSim scenario with eqasim-java: prepared facilities,
population and network, configuration, and routed plans.

`RunPreparation` prepares the facilities, population and network, then
`RunGenerateConfig` and `RunAdaptConfig` create the configuration (activity
types `activity_purposes` plus `home`, `work`, `education` and `other`;
`with_motorcycles` adds `motorcycle` as a main mode). If Paris (department 75)
is in the scenario, the `isUrban` attribute is imputed on the population and the
network from the Paris boundary, and the capacity of the Paris links is
multiplied by 0.8. The plans are then routed with `RunPopulationRouting` or, if
`mode_choice` is enabled, go through the standalone mode choice, and
`RunScenarioValidator` checks the result.

Output: the file name of the MATSim configuration, `<output_prefix>config.xml`,
written in the stage cache directory. The same directory holds the scenario
files, all prefixed with `output_prefix`: `population.xml.gz`,
`households.xml.gz`, `facilities.xml.gz`, `network.xml.gz`, `vehicles.xml.gz`,
`transit_schedule.xml.gz` and `transit_vehicles.xml.gz`; with `mode_choice`, the
folder `mode_choice` holds the outputs of the standalone mode choice.
"""

import shutil
import os.path

import matsim.runtime.eqasim as eqasim

def configure(context):
    context.config("activity_purposes", ["leisure", "shop"])
    context.config("crs", "EPSG:2154")

    context.config("mode_choice", False)
    context.config("with_motorcycles", False)
    
    context.stage("matsim.scenario.population")
    context.stage("matsim.scenario.households")
    context.stage("matsim.scenario.vehicles")

    context.stage("matsim.scenario.facilities")
    context.stage("matsim.scenario.supply.processed")
    context.stage("matsim.scenario.supply.gtfs")

    eqasim.configure(context)
    context.stage("matsim.runtime.eqasim")

    context.stage("data.spatial.departments")
    context.stage("data.spatial.codes")

    context.config("sampling_rate")
    context.config("processes", volatile = True)
    context.config("random_seed")

    context.config("output_prefix", "ile_de_france_")

def execute(context):
    # Prepare input files
    facilities_path = "%s/%s" % (
        context.path("matsim.scenario.facilities"),
        context.stage("matsim.scenario.facilities")
    )

    population_path = "%s/%s" % (
        context.path("matsim.scenario.population"),
        context.stage("matsim.scenario.population")
    )

    network_path = "%s/%s" % (
        context.path("matsim.scenario.supply.processed"),
        context.stage("matsim.scenario.supply.processed")["network_path"]
    )

    eqasim.run(context, "org.eqasim.core.scenario.preparation.RunPreparation", [
        "--input-facilities-path", facilities_path,
        "--output-facilities-path", "%sfacilities.xml.gz" % context.config("output_prefix"),
        "--input-population-path", population_path,
        "--output-population-path", "prepared_population.xml.gz",
        "--input-network-path", network_path,
        "--output-network-path", "%snetwork.xml.gz" % context.config("output_prefix"),
        "--threads", context.config("processes")
    ])

    assert os.path.exists("%s/%sfacilities.xml.gz" % (context.path(), context.config("output_prefix")))
    assert os.path.exists("%s/prepared_population.xml.gz" % context.path())
    assert os.path.exists("%s/%snetwork.xml.gz" % (context.path(), context.config("output_prefix")))

    # Copy remaining input files
    households_path = "%s/%s" % (
        context.path("matsim.scenario.households"),
        context.stage("matsim.scenario.households")
    )
    shutil.copy(households_path, "%s/%shouseholds.xml.gz" % (context.cache_path, context.config("output_prefix")))

    transit_schedule_path = "%s/%s" % (
        context.path("matsim.scenario.supply.processed"),
        context.stage("matsim.scenario.supply.processed")["schedule_path"]
    )
    shutil.copy(transit_schedule_path, "%s/%stransit_schedule.xml.gz" % (context.cache_path, context.config("output_prefix")))

    transit_vehicles_path = "%s/%s" % (
        context.path("matsim.scenario.supply.gtfs"),
        context.stage("matsim.scenario.supply.gtfs")["vehicles_path"]
    )
    shutil.copy(transit_vehicles_path, "%s/%stransit_vehicles.xml.gz" % (context.cache_path, context.config("output_prefix")))

    vehicles_path = "%s/%s" % (
        context.path("matsim.scenario.vehicles"),
        context.stage("matsim.scenario.vehicles")
    )
    shutil.copy(vehicles_path, "%s/%svehicles.xml.gz" % (context.cache_path, context.config("output_prefix")))

    # Generate base configuration
    eqasim.run(context, "org.eqasim.core.scenario.config.RunGenerateConfig", [
        "--sample-size", context.config("sampling_rate"),
        "--threads", context.config("processes"),
        "--prefix", context.config("output_prefix"),
        "--random-seed", context.config("random_seed"),
        "--activity-types", ",".join(context.config("activity_purposes") + ["home", "work", "education", "other"]),
        "--output-path", "generic_config.xml"
    ])
    assert os.path.exists("%s/generic_config.xml" % context.path())

    # Adapt config for Île-de-France
    eqasim.run(context, "org.eqasim.ile_de_france.scenario.RunAdaptConfig", [
        "--input-path", "generic_config.xml",
        "--output-path", "%sconfig.xml" % context.config("output_prefix"),
        "--prefix", context.config("output_prefix"),
        "--config:global.coordinateSystem", context.config("crs"),
    ])
    assert os.path.exists("%s/%sconfig.xml" % (context.path(), context.config("output_prefix")))

    # Optionally, enable motorcycles
    if context.config("with_motorcycles"):
        eqasim.run(context, "org.eqasim.core.scenario.config.EditConfig", [
            "--input-path", "%sconfig.xml" % context.config("output_prefix"),
            "--output-path", "%sconfig.xml" % context.config("output_prefix"),
            "--config:qsim.mainMode", "car,motorcycle",
            "--config:qsim.linkDynamics", "SeepageQ",
            "--config:qsim.seepMode", "bike,motorcycle"
    ])

    # Add urban attributes to population and network
    # (but only if Paris is included in the scenario!)
    df_codes = context.stage("data.spatial.codes")

    if "75" in df_codes["departement_id"].unique().astype(str):
        df_shape = context.stage("data.spatial.departments")[["departement_id", "geometry"]].rename(
            columns = dict(departement_id = "id")
        )
        df_shape["id"] = df_shape["id"].astype(str)

        if "75" in df_shape["id"].unique():
            df_shape.to_file("%s/departments.shp" % context.path())

            eqasim.run(context, "org.eqasim.core.scenario.spatial.RunImputeSpatialAttribute", [
                "--input-population-path", "prepared_population.xml.gz",
                "--output-population-path", "prepared_population.xml.gz",
                "--input-network-path", "%snetwork.xml.gz" % context.config("output_prefix"),
                "--output-network-path", "%snetwork.xml.gz" % context.config("output_prefix"),
                "--shape-path", "departments.shp",
                "--shape-attribute", "id",
                "--shape-value", "75",
                "--attribute", "isUrban"
            ])

            eqasim.run(context, "org.eqasim.core.scenario.spatial.RunAdjustCapacity", [
                "--input-path", "%snetwork.xml.gz" % context.config("output_prefix"),
                "--output-path", "%snetwork.xml.gz" % context.config("output_prefix"),
                "--shape-path", "departments.shp",
                "--shape-attribute", "id",
                "--shape-value", "75",
                "--factor", str(0.8)
            ])

    
    # Optionally, perform mode choice
    if context.config("mode_choice"):
        eqasim.run(context, "org.eqasim.core.standalone_mode_choice.RunStandaloneModeChoice", [
            "--config-path", "%sconfig.xml" % context.config("output_prefix"),
            "--config:standaloneModeChoice.outputDirectory", "mode_choice",
            "--config:global.numberOfThreads", context.config("processes"),
            "--write-output-csv-trips", "true",
            "--skip-scenario-check", "true",
            "--config:plans.inputPlansFile", "prepared_population.xml.gz",
            "--eqasim-configurator-class", "org.eqasim.ile_de_france.IDFConfigurator",
            "--mode-choice-configurator-class", "org.eqasim.ile_de_france.IDFStandaloneModeChoiceConfigurator"
        ])

        assert os.path.exists("%s/mode_choice/output_plans.xml.gz" % context.path())

        # Newer standalone mode choice versions write compressed CSVs.
        trips_exists = (
            os.path.exists("%s/mode_choice/output_trips.csv" % context.path()) or
            os.path.exists("%s/mode_choice/output_trips.csv.gz" % context.path()) or
            os.path.exists("%s/mode_choice/output_trips.csv.zst" % context.path())
        )
        legs_exists = (
            os.path.exists("%s/mode_choice/output_legs.csv" % context.path()) or
            os.path.exists("%s/mode_choice/output_legs.csv.gz" % context.path()) or
            os.path.exists("%s/mode_choice/output_legs.csv.zst" % context.path())
        )
        pt_legs_exists = (
            os.path.exists("%s/mode_choice/output_pt_legs.csv" % context.path()) or
            os.path.exists("%s/mode_choice/output_pt_legs.csv.gz" % context.path()) or
            os.path.exists("%s/mode_choice/output_pt_legs.csv.zst" % context.path())
        )

        assert trips_exists
        assert legs_exists
        assert pt_legs_exists

        shutil.copy("%s/mode_choice/output_plans.xml.gz" % context.path(),
                    "%s/%spopulation.xml.gz" % (context.path(), context.config("output_prefix")))
    else:
        # Route population
        eqasim.run(context, "org.eqasim.core.scenario.routing.RunPopulationRouting", [
            "--config-path", "%sconfig.xml" % context.config("output_prefix"),
            "--output-path", "%spopulation.xml.gz" % context.config("output_prefix"),
            "--threads", context.config("processes"),
            "--config:plans.inputPlansFile", "prepared_population.xml.gz"
        ])

    assert os.path.exists("%s/%spopulation.xml.gz" % (context.path(), context.config("output_prefix")))

    # Validate scenario
    eqasim.run(context, "org.eqasim.core.scenario.validation.RunScenarioValidator", [
        "--config-path", "%sconfig.xml" % context.config("output_prefix")
    ])

    # Cleanup
    os.remove("%s/prepared_population.xml.gz" % context.path())

    return "%sconfig.xml" % context.config("output_prefix")
