"""
Writes the candidate home locations to a GeoPackage file, for instance to look
up the `location_id` written by `synthesis.output` when `output_location_ids` is
set.

Output files, written to `output_path` with the `output_prefix` prefix:

- `home_locations.gpkg`: the home locations of
  `synthesis.locations.home.locations`, one row per location, with columns
  `location_id`, `iris_id`, `commune_id`, `weight`, `fake`, `geometry` and
  either `building_id` and `housing` (BD TOPO) or `tile_id` (tiles), depending
  on `home_location_source`.
"""

def configure(context):
    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

    context.stage("synthesis.locations.home.locations")

def execute(context):
    # load data
    df_locations = context.stage("synthesis.locations.home.locations")

    df_locations.to_file("%s/%shome_locations.gpkg" % (
        context.config("output_path"), context.config("output_prefix")
    ))
