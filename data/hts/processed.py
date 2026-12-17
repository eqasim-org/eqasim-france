"""
Prepares the selected HTS for the matching with the synthetic population: filters
the persons by day of the week and simplifies the trip purposes.

If the survey has a `weekday` column, only the persons surveyed on the days given
by the `weekday` option are kept (`workday` for Monday to Friday, `weekend`, `any`,
a day name or a list of day names), with their households and trips. For surveys
without this column, nothing is filtered and only the default `workday` is
accepted. Then, every purpose other than `home`, `work`, `education` and those
listed in `activity_purposes` is replaced by `other`.

Output: a tuple `(df_households, df_persons, df_trips)` of DataFrames with the same
columns as `data.hts.selected`; `preceding_purpose` and `following_purpose` are
categorical.
"""

def configure(context):
    context.stage("data.hts.selected")

    context.config("activity_purposes", ["leisure", "shop"])
    context.config("weekday", "workday")

def execute(context):
    df_households, df_persons, df_trips = context.stage("data.hts.selected")

    # weekday filtering
    weekday_filter = context.config("weekday")
    has_weekday = "weekday" in df_persons

    if not has_weekday and weekday_filter == "workday":
        pass # default case: not compatible, but user is on default setting

    elif not has_weekday and weekday_filter != "workday":
        raise RuntimeError("The weekday attribute has not been implemented yet for your selected survey. Cannot perform chain matching by weekday. Set weekday to the default 'workday'.")

    else:
        if weekday_filter == "any":
            weekday_filter = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        elif weekday_filter == "workday":
            weekday_filter = ("monday", "tuesday", "wednesday", "thursday", "friday")
        elif weekday_filter == "weekend":
            weekday_filter = ("saturday", "sunday")
        elif isinstance(weekday_filter, str):
            weekday_filter = [weekday_filter]

        for item in weekday_filter:
            if item not in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
                raise RuntimeError(f"Invalid element {item} in weekday filter")
        
        # select persons by weekday
        df_persons = df_persons[df_persons["weekday"].isin(weekday_filter)].copy()

        # adjust households and trips accordingly
        df_households = df_households[df_households["household_id"].isin(df_persons["household_id"])]
        df_trips = df_trips[df_trips["person_id"].isin(df_persons["person_id"])]

        if len(df_persons) == 0:
            raise RuntimeError("No persons left after filtering for weekdays")

    # Set purpose to `other` for HTS purposes which are not primary purposes or declared secondary
    # purposes.
    all_purposes = {"home", "work", "education"} | set(context.config("activity_purposes"))
    df_trips.loc[~df_trips["preceding_purpose"].isin(all_purposes), "preceding_purpose"] = "other"
    df_trips.loc[~df_trips["following_purpose"].isin(all_purposes), "following_purpose"] = "other"
    df_trips["following_purpose"] = df_trips["following_purpose"].astype("category")
    df_trips["preceding_purpose"] = df_trips["preceding_purpose"].astype("category")
    
    return df_households, df_persons, df_trips
