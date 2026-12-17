"""
Writes the candidate secondary activity locations to a GeoPackage file, for
instance to look up the `location_id` written by `synthesis.output` when
`output_location_ids` is set.

Output files, written to `output_path` with the `output_prefix` prefix:

- `secondary_locations.gpkg`: the secondary locations of
  `synthesis.locations.secondary`, one row per BPE facility, with columns
  `enterprise_id`, `activity_type`, `commune_id`, `geometry`,
  `destination_id`, `offers_leisure`, `offers_shop`, `offers_task`,
  `offers_escort`, `offers_other` and `location_id`. The file also has the index
  of the locations, inherited from `data.bpe.cleaned`, as columns `EPSG` and
  `level_1`.
"""

def configure(context):
    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

    context.stage("synthesis.locations.secondary")

def execute(context):
    # load data
    df_locations = context.stage("synthesis.locations.secondary")

    df_locations.to_file("%s/%ssecondary_locations.gpkg" % (
        context.config("output_path"), context.config("output_prefix")
    ))
