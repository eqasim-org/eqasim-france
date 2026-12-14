import os
import polars as pl
import data.census.dwelling_attributes as dwelling_attributes

"""
This stage loads the dwellings of the French population census (fichier détail
"Logements ordinaires").

In contrast to the individuals, the dwellings are located by IRIS, including
those with less than 200 inhabitants, and by municipality if the municipality
is not covered by IRIS. The stage provides the weighted number of main
residences per zone and combination of dwelling attributes. The attributes
follow the same definitions as in the cleaned census of individuals.
"""

ATTRIBUTES = dwelling_attributes.MATCHING_ATTRIBUTES

COLUMNS = [
    "COMMUNE", "ARM", "IRIS", "CATL", "IPONDL",
    "TYPC", "ACHL", "INPER", "NBPI", "VOIT"
]

def configure(context):
    context.stage("data.spatial.codes")

    context.config("data_path")
    context.config("census_dwellings_path", "rp_2022/RP2022_logemt.parquet")

def execute(context):
    df_codes = context.stage("data.spatial.codes")
    requested_departements = [str(d) for d in df_codes["departement_id"].unique()]

    with context.progress(label = "Reading census dwellings ...") as progress:
        # The departement is given by the first two characters of the
        # municipality, or by three characters for the overseas departements
        departement = pl.when(pl.col("COMMUNE").str.starts_with("97")).then(
            pl.col("COMMUNE").str.slice(0, 3)).otherwise(pl.col("COMMUNE").str.slice(0, 2))

        df = pl.scan_parquet(
            "{}/{}".format(context.config("data_path"), context.config("census_dwellings_path"))
        ).select(COLUMNS).with_columns(
            pl.exclude("IPONDL").cast(pl.String), pl.col("IPONDL").cast(pl.Float64)
        ).filter(
            departement.is_in(requested_departements)
        ).filter(
            pl.col("CATL") == "1" # only main residences, which represent the households
        ).collect().to_pandas()

        progress.update(len(df))

    # Spatial information. Paris, Lyon and Marseille are described by their arrondissements.
    f_arrondissement = df["ARM"] != "ZZZZZ"
    df["commune_id"] = df["COMMUNE"].where(~f_arrondissement, df["ARM"])

    # Municipalities which are not covered by IRIS have one zone
    f_iris = df["IRIS"] != "ZZZZZZZZZ"
    df["iris_id"] = df["IRIS"].where(f_iris, df["commune_id"] + "0000")

    excess_iris = set(df["iris_id"].unique()) - set(df_codes["iris_id"].unique())
    if len(excess_iris) > 0:
        raise RuntimeError("Found additional IRIS in the census dwellings: %s" % excess_iris)

    # Weight
    df["weight"] = df["IPONDL"]

    # Dwelling and household attributes
    df["housing_type"] = dwelling_attributes.housing_type_from_typc(df["TYPC"])
    df["construction_period"] = dwelling_attributes.construction_period_from_achl(df["ACHL"])
    df["household_size_class"] = dwelling_attributes.household_size_class_from_inper(df["INPER"])
    df["rooms_class"] = dwelling_attributes.rooms_class_from_nbpi(df["NBPI"])
    df["number_of_cars_class"] = dwelling_attributes.number_of_cars_class_from_voit(df["VOIT"])

    for attribute in ATTRIBUTES:
        unknown_share = df.loc[df[attribute] == dwelling_attributes.UNKNOWN, "weight"].sum() / df["weight"].sum()
        print("Main residences with unknown {}: {:.2f}%".format(attribute, 100 * unknown_share))

    # Aggregate by zone and attributes
    df["observations"] = 1

    df = df.groupby(["iris_id", "commune_id"] + ATTRIBUTES, observed = True)[[
        "weight", "observations"]].sum().reset_index()

    df["iris_id"] = df["iris_id"].astype("category")
    df["commune_id"] = df["commune_id"].astype("category")

    return df[["iris_id", "commune_id"] + ATTRIBUTES + ["weight", "observations"]]

def validate(context):
    if not os.path.exists("{}/{}".format(context.config("data_path"), context.config("census_dwellings_path"))):
        raise RuntimeError("RP 2022 dwellings data is not available")

    return os.path.getsize("{}/{}".format(context.config("data_path"), context.config("census_dwellings_path")))
