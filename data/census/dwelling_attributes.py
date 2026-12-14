import numpy as np
import pandas as pd

"""
Shared definitions of dwelling attributes. They make sure that the same
categories are used when the attributes come from different data sets (census
of individuals, census of dwellings, building registry).
"""

UNKNOWN = "unknown"

# Attributes that describe a household and its dwelling in both census files
MATCHING_ATTRIBUTES = [
    "housing_type", "construction_period",
    "household_size_class", "rooms_class", "number_of_cars_class"
]

# Construction period of the building, following the classes of the census
# variable ACHLR. The order of the list is chronological.
CONSTRUCTION_PERIODS = [
    "pre1919", "1919_1945", "1946_1970", "1971_1990",
    "1991_2005", "2006_2019", "2020_plus"
]

UNKNOWN_CONSTRUCTION_PERIOD = UNKNOWN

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

# Census (dwellings file): ACHL, "Période d'achèvement de la construction de la
# maison ou de l'immeuble", which details the years from 2006 on. ZZZ means
# that the dwelling is not an ordinary dwelling.
ACHL_CONSTRUCTION_PERIODS = {
    "A11": "pre1919",    # Avant 1919
    "A12": "1919_1945",  # De 1919 à 1945
    "B11": "1946_1970",  # De 1946 à 1970
    "B12": "1971_1990",  # De 1971 à 1990
    "C100": "1991_2005", # De 1991 à 2005
    "C106": "2006_2019", "C107": "2006_2019", "C108": "2006_2019", "C109": "2006_2019",
    "C110": "2006_2019", "C111": "2006_2019", "C112": "2006_2019", "C113": "2006_2019",
    "C114": "2006_2019", "C115": "2006_2019", "C116": "2006_2019", "C117": "2006_2019",
    "C118": "2006_2019", "C119": "2006_2019", # En 2006, ..., en 2019
    "C2020": "2020_plus", "C2021": "2020_plus", "C2022": "2020_plus",
    "C2023": "2020_plus", "C2024": "2020_plus", # En 2020, ..., en 2024 (partiel)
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

def construction_period_from_achl(achl):
    """
    Maps the variable ACHL of the census of dwellings to the construction
    period. Any value that is not documented (including ZZZ) is mapped to
    "unknown".
    """
    periods = pd.Series(achl).astype(str).map(ACHL_CONSTRUCTION_PERIODS)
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

# Housing type, following the census variable TYPC (type of construction):
# buildings with one dwelling that are isolated (1) or attached (2), and all
# other cases, which are mainly buildings with multiple dwellings.
HOUSING_TYPES = ["collective", "single", "double"]

def housing_type_from_typc(typc):
    """
    Maps the census variable TYPC to the housing type.
    """
    codes = pd.to_numeric(pd.Series(typc), errors = "coerce").fillna(0).astype(int).values
    codes = np.where((codes == 1) | (codes == 2), codes, 0)

    return pd.Categorical.from_codes(codes, HOUSING_TYPES)

# Classes for the number of persons of the household and the number of rooms
COUNT_CLASSES = ["1", "2", "3", "4", "5+"]

# Classes for the number of cars of the household, the census does not
# distinguish above three cars
CAR_CLASSES = ["0", "1", "2", "3+"]

def _get_count_class(values, classes):
    # The first class represents the lowest count, the last class is open-ended
    values = pd.to_numeric(pd.Series(values), errors = "coerce").values.astype(float)

    minimum = int(classes[0])
    maximum = minimum + len(classes) - 1

    f_valid = ~np.isnan(values) & (values >= minimum)
    indices = np.clip(np.where(f_valid, values, minimum), minimum, maximum).astype(int) - minimum

    result = np.array(classes, dtype = object)[indices]
    result[~f_valid] = UNKNOWN

    return pd.Categorical(result, categories = classes + [UNKNOWN])

def household_size_class_from_inper(inper):
    """
    Maps the census variable INPER (number of persons of the household) to a
    household size class. Persons or dwellings without household (Y, Z) are
    mapped to "unknown".
    """
    return _get_count_class(inper, COUNT_CLASSES)

def rooms_class_from_nbpi(nbpi):
    """
    Maps the census variable NBPI (number of rooms of the dwelling) to a class.
    Persons outside of ordinary dwellings (ZZ) are mapped to "unknown".
    """
    return _get_count_class(nbpi, COUNT_CLASSES)

def number_of_cars_class_from_voit(voit):
    """
    Maps the census variable VOIT (number of cars of the household) to a class.
    Persons or dwellings without household (X, Z) are mapped to "unknown".
    """
    return _get_count_class(voit, CAR_CLASSES)
