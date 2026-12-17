"""
Writes the home locations of the synthetic households to a Parquet file.

Output files, written to `output_path` with the `output_prefix` prefix:

- `homes.parquet`: one row per household, with columns `household_id`,
  `commune_id`, `location_id` and `geometry`.
"""

def configure(context):
    context.stage("synthesis.population.spatial.home.locations")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

def execute(context):
    output_path = context.config("output_path")
    output_prefix = context.config("output_prefix")
    
    df_locations = context.stage("synthesis.population.spatial.home.locations")
    df_locations.to_parquet("%s/%shomes.parquet" % (output_path, output_prefix))
