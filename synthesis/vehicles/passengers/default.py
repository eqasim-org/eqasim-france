"""
Creates one dummy vehicle per person for the car passenger mode, of a single
default type.

Output: a tuple with:

- the vehicle types, a DataFrame with a single row (`default_car_passenger`) and
  columns `type_id`, `nb_seats`, `length`, `width`, `pce`, `mode`,
  `hbefa_cat`, `hbefa_tech`, `hbefa_size`, `hbefa_emission` and `cnossos_cat`;
- the vehicles, a DataFrame with one row per person, with columns `owner_id`
  (person identifier), `mode` (`car_passenger`), `vehicle_id`
  (`<owner_id>:car_passenger`), `type_id`, `critair`, `technology`, `age` and
  `euro`.
"""

import re
import pandas as pd

def configure(context):
    context.stage("synthesis.population.enriched")

def execute(context):
    df_persons = context.stage("synthesis.population.enriched")

    df_vehicle_types = pd.DataFrame.from_records([{
        "type_id": "default_car_passenger", "nb_seats": 4, "length": 5.0, "width": 1.0, "pce": 1.0, "mode": "car_passenger",
        "hbefa_cat": "pass. car", "hbefa_tech": "average", "hbefa_size": "average", "hbefa_emission": "average",
        'cnossos_cat': "1"
    }])

    df_vehicles = df_persons[["person_id"]].copy()
    df_vehicles = df_vehicles.rename(columns = { "person_id": "owner_id" })
    
    df_vehicles["mode"] = "car_passenger"

    df_vehicles["vehicle_id"] = df_vehicles["owner_id"].astype(str) + ":car_passenger"
    df_vehicles["type_id"] = "default_car_passenger"
    df_vehicles["critair"] = "Crit'air 1"
    df_vehicles["technology"] = "Gazole"
    df_vehicles["age"] = 0
    df_vehicles["euro"] = 6

    return df_vehicle_types, df_vehicles