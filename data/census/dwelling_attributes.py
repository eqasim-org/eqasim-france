import numpy as np
import pandas as pd

"""
Shared definitions of dwelling attributes. They make sure that the same
categories are used when the attributes come from different data sets (census,
building registry).
"""

# Construction period of the building, following the classes of the census
# variable ACHLR. The order of the list is chronological.
CONSTRUCTION_PERIODS = [
    "pre1919", "1919_1945", "1946_1970", "1971_1990",
    "1991_2005", "2006_2019", "2020_plus"
]

UNKNOWN_CONSTRUCTION_PERIOD = "unknown"

CONSTRUCTION_PERIOD_CATEGORIES = CONSTRUCTION_PERIODS + [UNKNOWN_CONSTRUCTION_PERIOD]

# Census (individuals file): ACHLR, "Période regroupée d'achèvement de la
# construction de la maison ou de l'immeuble". Z means that the person does not
# live in an ordinary dwelling.
ACHLR_CONSTRUCTION_PERIODS = {
    "1": "pre1919",    # Avant 1919
    "2": "1919_1945",  # De 1919 à 1945
    "3": "1946_1970",  # De 1946 à 1970
    "4": "1971_1990",  # De 1971 à 1990
    "5": "1991_2005",  # De 1991 à 2005
    "6": "2006_2019",  # De 2006 à 2019
    "7": "2020_plus",  # Depuis 2020 (partiel)
}

# Last year of every construction period but the last one
CONSTRUCTION_PERIOD_LAST_YEARS = [1918, 1945, 1970, 1990, 2005, 2019]

def _to_categorical(values):
    return pd.Categorical(values, categories = CONSTRUCTION_PERIOD_CATEGORIES)

def construction_period_from_achlr(achlr):
    """
    Maps the census variable ACHLR to the construction period. Any value that
    is not documented (including Z) is mapped to "unknown".
    """
    periods = pd.Series(achlr).astype(str).map(ACHLR_CONSTRUCTION_PERIODS)
    return _to_categorical(periods.fillna(UNKNOWN_CONSTRUCTION_PERIOD).values)

def construction_period_from_year(years):
    """
    Maps a construction year to the construction period. Missing values are
    mapped to "unknown".
    """
    years = pd.to_numeric(pd.Series(years), errors = "coerce").values.astype(float)

    indices = np.searchsorted(CONSTRUCTION_PERIOD_LAST_YEARS, years, side = "left")
    periods = np.array(CONSTRUCTION_PERIODS, dtype = object)[indices]
    periods[np.isnan(years)] = UNKNOWN_CONSTRUCTION_PERIOD

    return _to_categorical(periods)

def get_construction_period_indices(periods):
    """
    Returns the chronological index of each construction period, and -1 if the
    period is unknown.
    """
    indices = { period: index for index, period in enumerate(CONSTRUCTION_PERIODS) }
    return pd.Series(periods).astype(str).map(indices).fillna(-1).astype(int).values
