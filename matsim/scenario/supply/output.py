"""
Exports the multimodal network and the public transport supply as GIS files, to
inspect them.

The eqasim-java tools `ExportNetworkToGeopackage`,
`ExportTransitStopsToShapefile` and `ExportTransitLinesToShapefile` are run on
the network and the mapped schedule of `matsim.scenario.supply.processed`, in
the CRS `crs`.

Output files, written to `output_path` with the `output_prefix` prefix:
- `network.gpkg`: the network;
- `transit_stops.shp`: the transit stops;
- `transit_lines.shp`: the transit lines.

`execute` returns nothing.
"""

from synpp import ConfigurationContext, ExecuteContext

import matsim.runtime.eqasim as eqasim

def configure(context: ConfigurationContext):
    eqasim.configure(context)
    context.stage("matsim.runtime.eqasim")

    context.stage("matsim.scenario.supply.processed")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")
    context.config("crs", "EPSG:2154")


def execute(context: ExecuteContext):
    # Prepare input paths
    network_path = "%s/%s" % (
        context.path("matsim.scenario.supply.processed"),
        context.stage("matsim.scenario.supply.processed")["network_path"]
    )

    schedule_path = "%s/%s" % (
        context.path("matsim.scenario.supply.processed"),
        context.stage("matsim.scenario.supply.processed")["schedule_path"]
    )

    crs = context.config("crs")

    eqasim.run(context, "org.eqasim.core.tools.ExportNetworkToGeopackage", [
        "--network-path", network_path,
        "--output-path", "%s/%snetwork.gpkg" % (
            context.config("output_path"),
            context.config("output_prefix")
        ),
        "--crs", crs,
    ])

    eqasim.run(context, "org.eqasim.core.tools.ExportTransitStopsToShapefile", [
        "--schedule-path", schedule_path,
        "--output-path", "%s/%stransit_stops.shp" % (
            context.config("output_path"),
            context.config("output_prefix")
        ),
        "--crs", crs,
    ])

    eqasim.run(context, "org.eqasim.core.tools.ExportTransitLinesToShapefile", [
        "--schedule-path", schedule_path,
        "--network-path", network_path,
        "--output-path", "%s/%stransit_lines.shp" % (
            context.config("output_path"),
            context.config("output_prefix")
        ),
        "--crs", crs,
    ])

