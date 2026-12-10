import os
import pandas as pd
import zipfile

"""
This stage loads the canton-ou-ville (pseudo-canton) of each municipality from
the geographic reference table of INSEE (table d'appartenance géographique des
communes). The canton-ou-ville is the spatial information that is available for
all households in the population census (CANTVILLE).

The table must describe the same geography as the census data.
"""

def configure(context):
    context.stage("data.spatial.codes")

    context.config("data_path")
    context.config("cantons_path", "codes_2024/table-appartenance-geo-communes-2024.zip")

def execute(context):
    with zipfile.ZipFile("{}/{}".format(
        context.config("data_path"), context.config("cantons_path"))) as archive:
        assert len(archive.filelist) == 1

        with archive.open(archive.filelist[0]) as f:
            df = pd.read_excel(f, sheet_name = "COM", skiprows = 5,
                engine = "calamine", dtype = str)[["CODGEO", "CANOV"]]

    df = df.set_axis(["commune_id", "canton_id"], axis = "columns")

    # Filter requested municipalities
    df_codes = context.stage("data.spatial.codes")
    requested_communes = set(df_codes["commune_id"].unique())
    df = df[df["commune_id"].isin(requested_communes)]

    assert len(df["commune_id"].unique()) == len(df)

    return df

def validate(context):
    if not os.path.exists("%s/%s" % (context.config("data_path"), context.config("cantons_path"))):
        raise RuntimeError("Canton data is not available")

    return os.path.getsize("%s/%s" % (context.config("data_path"), context.config("cantons_path")))
