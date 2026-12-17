"""
Writes the candidate work locations to a GeoPackage file, for instance to look
up the `location_id` written by `synthesis.output` when `output_location_ids` is
set.

Output files, written to `output_path` with the `output_prefix` prefix:

- `work_locations.gpkg`: the work locations of `synthesis.locations.work`, one
  row per location, with columns `location_id`, `commune_id`, `employees`,
  `fake` and `geometry`. The file also has the index of the locations, inherited
  from `data.sirene.localized`, as columns `epsg` and `siret`.
"""

def configure(context):
    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

    context.stage("synthesis.locations.work")

def execute(context):
    # load data
    df_locations = context.stage("synthesis.locations.work")

    df_locations.to_file("%s/%swork_locations.gpkg" % (
        context.config("output_path"), context.config("output_prefix")
    ))
