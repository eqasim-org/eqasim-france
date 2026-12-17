"""
Writes the work locations of the synthetic persons to a Parquet file.

Output files, written to `output_path` with the `output_prefix` prefix:

- `workplaces.parquet`: one row per person with a work location, with columns
  `person_id`, `commune_id` (municipality of the work place), `location_id` and
  `geometry`.
"""

def configure(context):
    context.stage("synthesis.population.spatial.primary.locations")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

def execute(context):
    output_path = context.config("output_path")
    output_prefix = context.config("output_prefix")
    
    df_locations = context.stage("synthesis.population.spatial.primary.locations")[0]
    df_locations.to_parquet("%s/%sworkplaces.parquet" % (output_path, output_prefix))
