"""
Writes the candidate education locations to a GeoPackage file, for instance to
look up the `location_id` written by `synthesis.output` when
`output_location_ids` is set.

Output files, written to `output_path` with the `output_prefix` prefix:

- `education_locations.gpkg`: the education locations of
  `synthesis.locations.education`, one row per location, with columns
  `location_id`, `education_type`, `commune_id`, `weight`, `fake` and
  `geometry`. The file also has the index of the locations as column `index`.
"""

def configure(context):
    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

    context.stage("synthesis.locations.education")

def execute(context):
    # load data
    df_locations = context.stage("synthesis.locations.education")

    df_locations.to_file("%s/%seducation_locations.gpkg" % (
        context.config("output_path"), context.config("output_prefix")
    ))
