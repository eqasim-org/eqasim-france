"""
Writes the BD TOPO buildings used for the home locations to a GeoPackage file.

Output files, written to `output_path` with the `output_prefix` prefix:

- `buildings.gpkg`: one row per building with at least one housing unit, with
  columns `building_id`, `housing` (number of housing units) and `geometry`
  (building shape).
"""

def configure(context):
    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

    context.stage("data.bdtopo.raw")

def execute(context):
    df_buildings = context.stage("data.bdtopo.raw")

    df_buildings.to_file("%s/%sbuildings.gpkg" % (
        context.config("output_path"), context.config("output_prefix")
    ))
