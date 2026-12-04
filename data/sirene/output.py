"""
Exports the localized SIRENE establishments to a file, as they are often needed in
loosely related projects.

Output files, written to `output_path` with the `output_prefix` prefix:

- `sirene.gpkg`: the establishments of `data.sirene.localized`, as a GeoPackage.

The stage returns nothing.
"""

def configure(context):
    context.stage("data.sirene.localized")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

def execute(context):
    df_sirene = context.stage("data.sirene.localized")
    df_sirene["commune_id"] = df_sirene["commune_id"].astype(str)

    df_sirene.to_file("%s/%ssirene.gpkg" % (
        context.config("output_path"), context.config("output_prefix")), driver = "GPKG")
    
