"""
Provides the attractors of the force model used to locate the secondary
activities: in this simplest case, every secondary location of type `shop`,
`leisure` or `other`, with a weight of 1.

Output: a GeoDataFrame with one row per attractor, with columns
`activity_type`, `geometry` and `weight`.
"""

def configure(context):
    context.stage("synthesis.locations.secondary")

def execute(context):
    # load all secondary activity locations
    df_attractors = context.stage("synthesis.locations.secondary")[["activity_type", "geometry"]].copy()
    df_attractors = df_attractors[df_attractors["activity_type"].isin(["shop", "leisure", "other"])]

    # assign a weight of one to every secondary activity location
    df_attractors["weight"] = 1.0

    return df_attractors
