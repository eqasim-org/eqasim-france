"""
Copies the generated MATSim scenario, and optionally the detailed network and
the eqasim-java jar, to the output folder.

The scenario files are taken from the cache directory of
`matsim.simulation.prepare`. Unless `run_matsim` is disabled, the short test
simulation of `matsim.simulation.run` must succeed first.

Output files, written to `output_path` with the `output_prefix` prefix:
- `config.xml`: the MATSim configuration;
- `population.xml.gz`, `households.xml.gz`, `facilities.xml.gz` and
  `vehicles.xml.gz`: the synthetic demand and its vehicles;
- `network.xml.gz`, `transit_schedule.xml.gz` and `transit_vehicles.xml.gz`: the
  multimodal network and the public transport supply;
- `detailed_network.csv`, only if `export_detailed_network` is enabled: the
  detailed link geometries written by `matsim.scenario.supply.osm`;
- `run.jar`, only if `write_jar` is enabled: the eqasim-java jar built by
  `matsim.runtime.eqasim`.

`execute` returns nothing.
"""

import shutil

def configure(context):
    if context.config("run_matsim", True):
        # allow disabling performing one run of the simulation
        context.stage("matsim.simulation.run")
    
    context.stage("matsim.simulation.prepare")
    context.stage("matsim.runtime.eqasim")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")
    context.config("write_jar", True)
    need_osm = context.config("export_detailed_network", False)
    if need_osm:
        context.stage("matsim.scenario.supply.osm")
    

    context.stage("documentation.meta_output")

def execute(context):
    config_path = "%s/%s" % (
        context.path("matsim.simulation.prepare"),
        context.stage("matsim.simulation.prepare")
    )

    file_names = [
        "%shouseholds.xml.gz" % context.config("output_prefix"),
        "%spopulation.xml.gz" % context.config("output_prefix"),
        "%svehicles.xml.gz" % context.config("output_prefix"),
        "%sfacilities.xml.gz" % context.config("output_prefix"),
        "%snetwork.xml.gz" % context.config("output_prefix"),
        "%stransit_schedule.xml.gz" % context.config("output_prefix"),
        "%stransit_vehicles.xml.gz" % context.config("output_prefix"),
        "%sconfig.xml" % context.config("output_prefix")
    ]

    for name in file_names:
        shutil.copy(
            "%s/%s" % (context.path("matsim.simulation.prepare"), name),
            "%s/%s" % (context.config("output_path"), name)
        )

    if context.config("export_detailed_network"):
        shutil.copy(
            "%s/%s" % (context.path("matsim.scenario.supply.osm"), "detailed_network.csv"),
            "%s/%s" % (context.config("output_path"), "%sdetailed_network.csv" % context.config("output_prefix"))
        )
    
    if context.config("write_jar"):
        shutil.copy(
            "%s/%s" % (context.path("matsim.runtime.eqasim"), context.stage("matsim.runtime.eqasim")),
            "%s/%srun.jar" % (context.config("output_path"), context.config("output_prefix"))
        )
