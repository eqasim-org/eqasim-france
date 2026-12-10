import numpy as np
import pandas as pd
import data.census.dwelling_attributes as dwelling_attributes

"""
This stage samples home zones for all synthesized households. From the census
data we have several special cases that we need to cover:
- For people that live in municipalities without IRIS, only their departement is known
- For people that live in IRIS with less than 200 inhabitants, only their municipality is known

Based on these criteria, we can attach a random commune from the departement (which is not
covered by IRIS) to the first case, and we can attach a random IRIS within a commune that
has less than 200 inhabitants to the second case.

By default (home_zone_imputation = population), the zones are drawn according to their
population. Alternatively (home_zone_imputation = dwellings), they are drawn according to
the main residences of the census dwellings, which are located by IRIS and municipality,
and which have the same attributes as the dwelling of the household. In that case, the
communes are furthermore drawn from the canton-ou-ville of the household rather than from
the whole departement. This is a statistical matching between two anonymized data sets
that do not share any identifier, individual households and dwellings are not linked.
"""

DEFAULT_IMPUTATION_LEVELS = [
    ["housing_type", "construction_period", "household_size_class", "rooms_class"],
    ["housing_type", "construction_period", "household_size_class"],
    ["housing_type", "construction_period"],
    ["housing_type"],
    [] # all main residences
]

def configure(context):
    context.stage("synthesis.population.sampled")

    context.stage("data.spatial.municipalities")
    context.stage("data.spatial.iris")
    context.stage("data.spatial.population")

    context.config("random_seed")

    if context.config("home_zone_imputation", "population") == "dwellings":
        context.stage("data.census.dwellings")
        context.stage("data.spatial.cantons")

        context.config("home_zone_imputation_levels", DEFAULT_IMPUTATION_LEVELS)
        context.config("home_zone_imputation_minimum_observations", 10)

def validate(context):
    if not context.config("home_zone_imputation") in ("population", "dwellings"):
        raise RuntimeError("Option home_zone_imputation must be one of: population, dwellings")

    if context.config("home_zone_imputation") == "dwellings":
        for level in context.config("home_zone_imputation_levels"):
            for attribute in level:
                if not attribute in dwelling_attributes.MATCHING_ATTRIBUTES:
                    raise RuntimeError("Unknown attribute in home_zone_imputation_levels: {} (available: {})".format(
                        attribute, ", ".join(dwelling_attributes.MATCHING_ATTRIBUTES)))

        if context.config("home_zone_imputation_minimum_observations") < 1:
            raise RuntimeError("Option home_zone_imputation_minimum_observations must be at least one")

def _draw_zones(random, df_target, df_cells, columns):
    """
    Draws a zone for the households in df_target (indexed by household). The
    zones and their weights are given in df_cells for each combination of the
    given columns. All households with the same combination are treated at
    once. Households for which no zone is available are not returned.
    """
    if len(df_target) == 0 or len(df_cells) == 0:
        return pd.Series([], index = df_target.index[:0], dtype = object)

    # Enumerate the combinations for which zones are available
    df_groups = df_cells[columns].drop_duplicates().sort_values(by = columns)
    df_groups["group"] = np.arange(len(df_groups))

    df_cells = pd.merge(df_cells, df_groups, on = columns).sort_values(by = ["group", "zone_id"])
    cell_groups = df_cells["group"].values
    cell_zones = df_cells["zone_id"].values
    cell_weights = df_cells["weight"].values.astype(float)

    df_target = df_target[columns].rename_axis("household_id").reset_index()
    df_target = pd.merge(df_target, df_groups, on = columns).sort_values(by = ["group", "household_id"])

    groups, offsets, counts = np.unique(df_target["group"].values, return_index = True, return_counts = True)
    starts = np.searchsorted(cell_groups, groups, side = "left")
    ends = np.searchsorted(cell_groups, groups, side = "right")

    selection = np.empty((len(df_target),), dtype = object)

    for offset, count, start, end in zip(offsets, counts, starts, ends):
        weights = cell_weights[start:end]
        weights = weights / np.sum(weights)

        indices = np.repeat(np.arange(start, end), random.multinomial(count, weights))
        random.shuffle(indices)

        selection[offset:offset + count] = cell_zones[indices]

    return pd.Series(selection, index = df_target["household_id"].values, dtype = object)

def _impute_zones(random, df_target, df_candidates, df_dwellings, levels, minimum_observations):
    """
    Draws a zone for each household in df_target (indexed by household), which
    contains the attributes of the households, their zone "context" and whether
    they live in an ordinary dwelling.

    The candidate zones of each context are given in df_candidates (context,
    zone_id, population). The main residences per zone and combination of
    attributes are given in df_dwellings (zone_id, attributes, weight,
    observations).

    The zones are drawn proportionally to the main residences that have the
    same attributes as the household. The levels define which attributes are
    considered: the first level for which enough main residences are observed
    among the candidates is used. If none is available, and for households
    outside of ordinary dwellings, the zones are drawn by population.

    Returns the zone and the imputation level for each household for which
    candidates exist.
    """
    df_dwellings = pd.merge(df_candidates[["context", "zone_id"]], df_dwellings, on = "zone_id")

    df_remaining = df_target[df_target["ordinary"]]
    df_result = []

    for attributes in levels:
        columns = ["context"] + attributes

        # Main residences per zone that correspond to the attributes
        df_cells = df_dwellings.groupby(columns + ["zone_id"])[["weight", "observations"]].sum().reset_index()
        df_cells = df_cells[df_cells["weight"] > 0.0]

        # Only consider combinations that are sufficiently observed among the candidates
        observations = df_cells.groupby(columns)["observations"].transform("sum")
        df_cells = df_cells[observations >= minimum_observations]

        zones = _draw_zones(random, df_remaining, df_cells, columns)
        df_remaining = df_remaining.drop(zones.index)

        df_result.append(pd.DataFrame({
            "zone_id": zones, "level": "+".join(attributes) if len(attributes) > 0 else "dwellings"
        }))

    # Fall back to the population of the candidates
    df_remaining = pd.concat([df_remaining, df_target[~df_target["ordinary"]]]).sort_index()

    df_cells = df_candidates[["context", "zone_id"]].copy()
    df_cells["weight"] = df_candidates["population"].astype(float)

    f_empty = df_cells.groupby("context")["weight"].transform("sum") == 0.0
    df_cells.loc[f_empty, "weight"] = 1.0

    zones = _draw_zones(random, df_remaining, df_cells, ["context"])
    df_result.append(pd.DataFrame({ "zone_id": zones, "level": "population" }))

    return pd.concat(df_result)

def _report_imputation(label, df_target, df_result, df_candidates, df_dwellings, levels):
    print("Imputation of {} for {} households:".format(label, len(df_target)))

    names = ["+".join(attributes) if len(attributes) > 0 else "dwellings" for attributes in levels]
    counts = df_result["level"].value_counts()

    for name in names + ["population"]:
        count = counts.get(name, 0)
        print("  {}: {} ({:.2f}%)".format(name, count, 100 * count / max(len(df_target), 1)))

    count = len(df_target) - len(df_result)
    print("  no candidates: {} ({:.2f}%)".format(count, 100 * count / max(len(df_target), 1)))

    # Compare the households in ordinary dwellings with the main residences per zone
    df_comparison = pd.DataFrame({ "zone_id": df_candidates["zone_id"].unique() }).set_index("zone_id")
    df_comparison["households"] = df_result.loc[df_target.loc[df_result.index, "ordinary"], "zone_id"].value_counts()
    df_comparison["dwellings"] = df_dwellings.groupby("zone_id")["weight"].sum()
    df_comparison = df_comparison.fillna(0.0)

    if df_comparison["households"].sum() > 0 and df_comparison["dwellings"].sum() > 0:
        # Scale the main residences to make them independent of the sampling rate
        df_comparison["dwellings"] *= df_comparison["households"].sum() / df_comparison["dwellings"].sum()
        deviation = np.abs(df_comparison["households"] - df_comparison["dwellings"])

        print("  Households compared to main residences in {} zones:".format(len(df_comparison)))
        print("    mean absolute deviation: {:.2f} households per zone (mean: {:.2f})".format(
            deviation.mean(), df_comparison["households"].mean()))
        print("    households in excess: {:.2f}%".format(
            100 * 0.5 * deviation.sum() / df_comparison["households"].sum()))

def _assign_zones(df_households, column, zones):
    df_households[column] = df_households[column].cat.add_categories(
        sorted(set(zones.unique()) - set(df_households[column].cat.categories)))

    df_households.loc[zones.index, column] = zones.values

def _impute_from_dwellings(context, random, df_households, df_attributes):
    """
    Imputes the missing communes and IRIS in df_households based on the census
    dwellings. Households for which no candidates exist are left undefined.
    """
    attributes = dwelling_attributes.MATCHING_ATTRIBUTES

    levels = context.config("home_zone_imputation_levels")
    minimum_observations = context.config("home_zone_imputation_minimum_observations")

    f_missing_commune = df_households["commune_id"] == "undefined"
    f_missing_iris = ~f_missing_commune & (df_households["iris_id"] == "undefined")

    df_target = df_attributes[attributes].astype(str)
    df_target["ordinary"] = df_target["construction_period"] != dwelling_attributes.UNKNOWN
    df_target["canton_id"] = df_attributes["canton_id"].astype(str)
    df_target["departement_id"] = df_households["departement_id"].astype(str)
    df_target["commune_id"] = df_households["commune_id"].astype(str)

    df_dwellings = context.stage("data.census.dwellings")
    df_dwellings = df_dwellings.astype({ column: str for column in ["iris_id", "commune_id"] + attributes })

    df_population = context.stage("data.spatial.population")[["commune_id", "iris_id", "population"]]
    df_population = df_population.astype({ "commune_id": str, "iris_id": str })

    # Missing communes: Candidates are the municipalities without IRIS ...
    df_candidates = context.stage("data.spatial.municipalities")[["commune_id", "departement_id", "has_iris"]]
    df_candidates = pd.DataFrame(df_candidates[~df_candidates["has_iris"]]).astype({ "commune_id": str, "departement_id": str })

    df_candidates = pd.merge(df_candidates, df_population.groupby("commune_id")["population"].sum().reset_index(), on = "commune_id")
    df_candidates = pd.merge(df_candidates, context.stage("data.spatial.cantons"), on = "commune_id", how = "left")

    # ... of the canton of the household, or of the departement if the canton is not known
    df_candidates = pd.concat([
        df_candidates.dropna(subset = ["canton_id"]).assign(context = lambda df: "canton:" + df["canton_id"]),
        df_candidates.assign(context = lambda df: "departement:" + df["departement_id"]),
    ]).rename(columns = { "commune_id": "zone_id" })[["context", "zone_id", "population"]]

    df_target["context"] = "canton:" + df_target["canton_id"]
    f_departement = ~df_target["context"].isin(df_candidates["context"].unique())
    df_target.loc[f_departement, "context"] = "departement:" + df_target["departement_id"]

    df_selection = df_target[f_missing_commune]
    df_candidates = df_candidates[df_candidates["context"].isin(df_selection["context"].unique())]

    df_cells = df_dwellings.rename(columns = { "commune_id": "zone_id" })
    df_cells = df_cells[df_cells["zone_id"].isin(df_candidates["zone_id"].unique())]
    df_cells = df_cells.groupby(["zone_id"] + attributes)[["weight", "observations"]].sum().reset_index()

    df_result = _impute_zones(random, df_selection, df_candidates, df_cells, levels, minimum_observations)
    _report_imputation("communes", df_selection, df_result, df_candidates, df_cells, levels)

    print("  {} households by canton, {} by departement".format(
        np.count_nonzero(df_selection["context"].str.startswith("canton:")),
        np.count_nonzero(df_selection["context"].str.startswith("departement:"))))

    # Those municipalities have one zone
    _assign_zones(df_households, "commune_id", df_result["zone_id"])
    _assign_zones(df_households, "iris_id", df_result["zone_id"] + "0000")

    # Missing IRIS: Candidates are the IRIS with less than 200 inhabitants in the municipality
    df_candidates = df_population[df_population["population"] <= 200].rename(columns = {
        "commune_id": "context", "iris_id": "zone_id" })[["context", "zone_id", "population"]]

    df_selection = df_target[f_missing_iris].assign(context = lambda df: df["commune_id"])
    df_candidates = df_candidates[df_candidates["context"].isin(df_selection["context"].unique())]

    df_cells = df_dwellings.rename(columns = { "iris_id": "zone_id" })
    df_cells = df_cells[df_cells["zone_id"].isin(df_candidates["zone_id"].unique())]
    df_cells = df_cells.groupby(["zone_id"] + attributes)[["weight", "observations"]].sum().reset_index()

    df_result = _impute_zones(random, df_selection, df_candidates, df_cells, levels, minimum_observations)
    _report_imputation("IRIS", df_selection, df_result, df_candidates, df_cells, levels)

    _assign_zones(df_households, "iris_id", df_result["zone_id"])

def execute(context):
    random = np.random.default_rng(context.config("random_seed"))

    df_population = context.stage("synthesis.population.sampled").drop_duplicates("household_id")

    df_households = df_population[[
        "household_id", "commune_id", "iris_id", "departement_id", "housing_type", "construction_period"
    ]].copy().set_index("household_id")

    if context.config("home_zone_imputation") == "dwellings":
        # Impute the zones based on the census dwellings. What cannot be
        # imputed is treated as usual below.
        _impute_from_dwellings(context, random, df_households, df_population.set_index("household_id")[
            ["canton_id"] + dwelling_attributes.MATCHING_ATTRIBUTES])

    del df_population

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

    return df_households.reset_index()[["household_id", "departement_id", "commune_id", "iris_id", "housing_type", "construction_period"]]
