import numpy as np
import pandas as pd

"""
This stage samples home zones for all synthesized households. From the census
data we have several special cases that we need to cover:
- For people that live in municipalities without IRIS, only their departement is known
- For people that live in IRIS with less than 200 inhabitants, only their municipality is known

Based on these criteria, we can attach a random commune from the departement (which is not
covered by IRIS) to the first case, and we can attach a random IRIS within a commune that
has less than 200 inhabitants to the second case.

If requested, the urban type is imputed here, once every household has a municipality.
"""

def configure(context):
    context.stage("synthesis.population.sampled")

    context.stage("data.spatial.municipalities")
    context.stage("data.spatial.iris")
    context.stage("data.spatial.population")

    context.config("random_seed")

    if context.config("use_urban_type", False):
        context.stage("data.spatial.urban_type")

def execute(context):
    random = np.random.default_rng(context.config("random_seed"))

    df_households = context.stage("synthesis.population.sampled").drop_duplicates("household_id")[[
        "household_id", "commune_id", "iris_id", "departement_id", "housing_type"
    ]].copy().set_index("household_id")

    f_has_commune = df_households["commune_id"] != "undefined"
    f_has_iris = df_households["iris_id"] != "undefined"

    # Fix missing communes (we select from those without IRIS)
    df_municipalities = context.stage("data.spatial.municipalities").set_index("commune_id")
    df_municipalities["population"] = context.stage("data.spatial.population").groupby("commune_id")["population"].sum()

    df_households["commune_id"] = df_households["commune_id"].cat.add_categories(
        sorted(set(df_municipalities.index.unique()) - set(df_households["commune_id"].cat.categories)))

    # for compatibility when setting replacement values further below
    df_municipalities.index = df_municipalities.index.add_categories(["undefined"])

    departements = df_households[~f_has_commune]["departement_id"].unique()

    for departement_id in context.progress(departements, label = "Fixing missing communes ..."):
        df_candidates = df_municipalities[
            ~df_municipalities["has_iris"] &
            (df_municipalities["departement_id"].astype(str) == departement_id)]

        df_target = df_households[
            ~f_has_commune &
            (df_households["departement_id"] == departement_id)].copy()

        weights = df_candidates["population"].values.astype(float)
        weights /= np.sum(weights)

        candidates = np.copy(df_candidates.index.values)
        indices = np.repeat(np.arange(weights.shape[0]), random.multinomial(len(df_target), weights))
    
        random.shuffle(indices)
        df_households.loc[df_target.index, "commune_id"] = candidates[indices]

    # Fix missing IRIS (we select from those with <200 inhabitants)
    df_iris = context.stage("data.spatial.iris").set_index("iris_id")
    df_iris["population"] = context.stage("data.spatial.population").set_index("iris_id")["population"]

    df_households["iris_id"] = df_households["iris_id"].cat.add_categories(
        sorted(set(df_iris.index.unique()) - set(df_households["iris_id"].cat.categories)))

    # for compatibility when setting replacement values further below
    df_iris.index = df_iris.index.add_categories(["undefined"])

    communes = df_households[~f_has_iris & f_has_commune]["commune_id"].unique()

    for commune_id in context.progress(communes, label = "Fixing missing IRIS ..."):
        df_candidates = df_iris[
            (df_iris["population"] <= 200) &
            (df_iris["commune_id"].astype(str) == commune_id)]

        df_target = df_households[
            f_has_commune & ~f_has_iris &
            (df_households["commune_id"] == commune_id)].copy()

        weights = df_candidates["population"].values.astype(float)
        if (weights == 0.0).all(): weights += 1.0
        weights /= np.sum(weights)

        candidates = np.copy(df_candidates.index.values)
        indices = np.repeat(np.arange(weights.shape[0]), random.multinomial(len(df_target), weights))

        random.shuffle(indices)
        df_households.loc[df_target.index, "iris_id"] = candidates[indices]

    # Check that everybody has a commune now
    assert np.count_nonzero(df_households["commune_id"] == "undefined") == 0

    # Now there are some people left who don't have an IRIS, because the commune
    # is not covered in IRIS. Hence, we drive the commune-based IRIS for them.
    f = df_households["iris_id"] == "undefined"
    df_households.loc[f, "iris_id"] = df_households.loc[f, "commune_id"].astype(str) + "0000"

    # Finally, make sure that we have no invalid codes
    invalid_communes = set(df_households["commune_id"].unique()) - set(df_municipalities.index.unique())
    invalid_iris = set(df_households["iris_id"].unique()) - set(df_iris.index.unique())

    assert len(invalid_communes) == 0
    assert len(invalid_iris) == 0
    assert np.count_nonzero(df_households["iris_id"] == "undefined") == 0

    df_households = df_households.reset_index()
    columns = ["household_id", "departement_id", "commune_id", "iris_id", "housing_type"]

    # Impute urban type from the (possibly sampled) municipality
    if context.config("use_urban_type"):
        df_urban_type = context.stage("data.spatial.urban_type")[["commune_id", "urban_type"]].copy()

        # Same categorical dtype on both sides so that commune_id keeps its categories after the merge
        df_urban_type["commune_id"] = df_urban_type["commune_id"].astype(df_households["commune_id"].dtype)

        df_households = pd.merge(df_households, df_urban_type, on = "commune_id", how = "left")
        assert not np.any(df_households["urban_type"].isna())

        columns.append("urban_type")

    return df_households[columns]
