"""
Creates a motorcycle fleet with one motorcycle of a single default type per
person (included in the vehicles only when `with_motorcycles` is set).

Output: a tuple with:

- the vehicle types, a DataFrame with a single row (`default_motorcycle`) and
  columns `type_id`, `nb_seats`, `length`, `width`, `pce`, `mode`,
  `hbefa_cat`, `hbefa_tech`, `hbefa_size`, `hbefa_emission` and `cnossos_cat`;
- the vehicles, a DataFrame with one row per person, with columns `owner_id`
  (person identifier), `mode` (`motorcycle`), `vehicle_id`
  (`<owner_id>:motorcycle`), `type_id`, `critair`, `technology`, `age` and
  `euro`.
"""

import re
import pandas as pd

def configure(context):
    context.stage("synthesis.population.enriched")

def execute(context):
    df_persons = context.stage("synthesis.population.enriched")
    
    default_motorcycle_type = {
        'type_id': 'default_motorcycle', 'nb_seats': 1, 'length': 2.0, 'width': 1.0, 'pce': 1.0, 'mode': "motorcycle",
        'hbefa_cat': "motorcycle", 'hbefa_tech': "average", 'hbefa_size': "average", 'hbefa_emission': "average",
        'cnossos_cat': "4a"  # 4a for motorcycles <=125cc in CNOSSOS-EU
    }
    df_motorcyle_types = pd.DataFrame.from_records([default_motorcycle_type])

    df_vehicles = df_persons[["person_id"]].copy()
    df_vehicles = df_vehicles.rename(columns = { "person_id": "owner_id" })
    
    df_vehicles["mode"] = "motorcycle"

    df_vehicles["vehicle_id"] = df_vehicles["owner_id"].astype(str) + ":motorcycle"
    df_vehicles["type_id"] = "default_motorcycle"
    df_vehicles["critair"] = "Crit'air 1"
    df_vehicles["technology"] = "Essence"
    df_vehicles["age"] = 0
    df_vehicles["euro"] = 4

    return df_motorcyle_types, df_vehicles