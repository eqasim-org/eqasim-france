import polars as pl

import data.hts.nemobi.filtered as filtered


class Context:
    def __init__(self, cleaned):
        self.cleaned = cleaned

    def stage(self, name):
        assert name == "data.hts.nemobi.cleaned"
        return self.cleaned

    def config(self, name):
        assert name == "filter_hts"
        return False


def trip(trip_id, person_id, departure_time, arrival_time, preceding, following, first, last):
    return {
        "trip_id": trip_id,
        "person_id": person_id,
        "household_id": 1 if person_id < 3 else 2,
        "trip_weight": 1.0,
        "departure_time": departure_time,
        "arrival_time": arrival_time,
        "trip_duration": arrival_time - departure_time,
        "activity_duration": None if last else 600,
        "preceding_purpose": preceding,
        "following_purpose": following,
        "is_first_trip": first,
        "is_last_trip": last,
        "mode": "car",
        "origin_departement_id": "91",
        "destination_departement_id": "91",
        "euclidean_distance": 4000.0,
    }


def test_persons_with_a_trip_that_does_not_arrive_after_departure_are_dropped():
    households = pl.DataFrame(
        {
            "household_id": [1, 2],
            "household_weight": [1.0, 1.0],
            "household_size": [2, 1],
            "number_of_vehicles": [1, 1],
            "number_of_bikes": [0, 0],
            "departement_id": ["91", "91"],
            "consumption_units": [1.5, 1.0],
        }
    )
    persons = pl.DataFrame(
        {
            "person_id": [1, 2, 3],
            "household_id": [1, 1, 2],
            "person_weight": [1.0, 1.0, 1.0],
            "age": [40, 38, 50],
            "sex": ["male", "female", "male"],
            "employed": [True, True, True],
            "studies": [False, False, False],
            "has_license": [True, True, True],
            "has_pt_subscription": [False, False, False],
            "number_of_trips": [2, 2, 2],
            "departement_id": ["91", "91", "91"],
            "trip_weight": [1.0, 1.0, 1.0],
            "is_passenger": [False, False, False],
            "socioprofessional_class": [4, 4, 4],
            "is_surveyed": [True, True, True],
        }
    )
    trips = pl.DataFrame(
        [
            trip(1, 1, 28800, 30600, "home", "work", True, False),
            trip(2, 1, 61200, 63000, "work", "home", False, True),
            # Person 2 arrives at the minute it leaves.
            trip(3, 2, 70200, 70200, "home", "other", True, False),
            trip(4, 2, 70800, 71400, "other", "home", False, True),
            # Person 3 arrives before leaving; household 2 is left without persons.
            trip(5, 3, 36000, 35400, "home", "shop", True, False),
            trip(6, 3, 39600, 40200, "shop", "home", False, True),
        ]
    )

    df_households, df_persons, df_trips = filtered.execute(
        Context((households, persons, trips))
    )

    assert df_persons["person_id"].tolist() == [1]
    assert df_trips["trip_id"].tolist() == [1, 2]
    assert df_households["household_id"].tolist() == [1]
